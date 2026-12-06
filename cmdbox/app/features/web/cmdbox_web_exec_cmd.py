from cmdbox.app import app, client, common, feature, options, server
from cmdbox.app.auth import signin
from cmdbox.app.commons import convert
from cmdbox.app.features.cli import cmdbox_audit_search, cmdbox_audit_write
from cmdbox.app.features.web import cmdbox_web_load_cmd
from cmdbox.app.web import Web
from datetime import datetime
from fastapi import FastAPI, Depends, Request, Response, HTTPException
from fastapi.responses import PlainTextResponse, StreamingResponse
from starlette.datastructures import UploadFile
from typing import Dict, Any, List, Tuple
import asyncio
import concurrent.futures
import html
import io
import json
import logging
import queue
import re
import threading
import time
import traceback
import sys


# CmdboxAppはプロセス内シングルトンで、main()内でlogging・言語設定を更新する。
# sys.stdout/sys.stdin差し替えもプロセス全体に効くため、コマンド実行は必ず直列化する。
# 待ち行列は専用executorに持たせ、既定スレッドプールの枯渇を防ぐ。
_CMD_EXECUTOR = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix="cmdbox_cmd")


class ExecCmd(cmdbox_web_load_cmd.LoadCmd):
    def route(self, web:Web, app:FastAPI) -> None:
        """
        webモードのルーティングを設定します

        Args:
            web (Web): Webオブジェクト
            app (FastAPI): FastAPIオブジェクト
        """
        @app.post('/exec_cmd', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        @app.get('/exec_cmd/{title}', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        @app.post('/exec_cmd/{title}', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def exec_cmd(req:Request, res:Response, title:str=None, scope=Depends(signin.create_request_scope)):
            try:
                opt = await self._preprocess(web, app, req, res, title)
                if options.Options.getInstance().get_cmd_attr(opt['mode'], opt['cmd'], "nouse_webmode"):
                    return dict(warn=f'Command "{title}" failed. This command is not available in web mode.')
                return await self.exec_cmd(req, res, web, title, opt, True)
            except HTTPException as e:
                web.logger.warning(f"{e}: {e.detail}", exc_info=True)
                if not title:
                    return dict(warn=f'Command execution failed. {e.detail}')
                return dict(warn=f'Command "{title}" failed. {e.detail}')
            except:
                msg = f'Command execution failed. {traceback.format_exc()}'
                web.logger.warning(msg, exc_info=True)
                if not title:
                    return dict(warn=f'Command execution failed. {traceback.format_exc()}')
                return dict(warn=f'Command "{title}" failed. {traceback.format_exc()}')

        @app.get('/exec_sse_cmd', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        @app.get('/exec_sse_cmd/{title}', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def exec_sse_cmd(req:Request, res:Response, title:str=None, scope=Depends(signin.create_request_scope)):
            try:
                opt = await self._preprocess(web, app, req, res, title)
                if options.Options.getInstance().get_cmd_attr(opt['mode'], opt['cmd'], "nouse_webmode"):
                    return dict(warn=f'Command "{title}" failed. This command is not available in web mode.')
                async def sse_event_generator(req:Request, res:Response, title:str=None, opt:Dict[str, Any]=None):
                    resqueue = queue.Queue()
                    th = threading.Thread(target=lambda: asyncio.run(self.exec_cmd(req, res, web, title, opt, True, None, resqueue)), daemon=True)
                    th.start()
                    try:
                        while True:
                            output = resqueue.get(timeout=600)
                            if output is None:
                                break
                            res_val = common.to_str(output)
                            yield f"data: {res_val}\n\n"
                    except queue.Empty:
                        yield f"data: {common.to_str(dict(warn='Command execution timed out.'))}\n\n"
                return StreamingResponse(sse_event_generator(req, res, title, opt), media_type='text/event-stream')
            except HTTPException as e:
                web.logger.warning(f"HTTPException: {e.detail}", exc_info=True)
                return dict(warn=f'Command execution failed. {e.detail}')
            except:
                web.logger.warning(f"Exception: {traceback.format_exc()}", exc_info=True)
                return dict(warn=f'Command "{title}" failed. {traceback.format_exc()}')

    async def _preprocess(self, web:Web, app:FastAPI, req:Request, res:Response, title:str) -> Dict[str, Any]:
        """
        コマンド実行前の前処理を行います。リクエストからオプションを抽出し、コマンドのオプション定義とマージします。
        
        Args:
            web (Web): Webオブジェクト
            app (FastAPI): FastAPIオブジェクト
            req (Request): リクエスト
            res (Response): レスポンス
            title (str): コマンドタイトル
        
        Returns:
            dict: コマンドオプション
        """
        signin = web.signin.check_signin(req, res)
        if signin is not None:
            raise HTTPException(status_code=401, detail=self.DEFAULT_401_MESSAGE)
        opt = None
        content_type = req.headers.get('content-type')
        def _marge_opt(opt:Dict[str, Any], param:Dict[str, Any]) -> Dict[str, Any]:
            opt.update(param)
            return opt
        opt_def = self.load_cmd(web, title)
        if content_type is None:
            opt = _marge_opt(opt_def, req.query_params)
        elif content_type.startswith('multipart/form-data'):
            opt = _marge_opt(opt_def, req.query_params)
            form = await req.form()
            #files = {key: value for key, value in form.multi_items() if isinstance(value, UploadFile)}
            for key, fv in form.multi_items():
                if not isinstance(fv, UploadFile): continue
                opt[key] = fv.file
                if key == 'input_file': opt['stdin'] = False
        elif content_type.startswith('application/json'):
            if not await req.body():
                raise HTTPException(status_code=400, detail='Request body is empty.')
            try:
                opt = await req.json()
            except Exception as e:
                raise HTTPException(status_code=400, detail=f'Invalid JSON: {e}')
            opt = _marge_opt(opt_def, opt)
        elif content_type.startswith('application/octet-stream'):
            opt = _marge_opt(opt_def, req.query_params)
            opt['_stdin_body'] = await req.body()
        else:
            opt = _marge_opt(opt_def, req.query_params)
        if 'mode' not in opt or 'cmd' not in opt:
            raise HTTPException(status_code=404, detail='mode or cmd is not found.')
        # capture_stdoutは使用できなくする
        opt['capture_stdout'] = False #opt['capture_stdout'] if 'capture_stdout' in opt else False
        return opt

    def chk_client_only(self, web:Web, opt):
        """
        クライアントのみのサービスかどうかをチェックする

        Args:
            web (Web): Webオブジェクト
            opt (dict): オプション

        Returns:
            tuple: (クライアントのみ場合はTrue, メッセージ)
        """
        if not web.client_only:
            return False, None
        use_redis = web.options.get_cmd_attr(opt['mode'], opt['cmd'], "use_redis")
        if use_redis == self.USE_REDIS_FALSE:
            return False, None
        output = dict(warn=f'Commands that require a connection to the cmdbox server are not available.'
                        +f' (mode={opt["mode"]}, cmd={opt["cmd"]}) '
                        +f'The cause is that the client_only option is specified when starting web mode.')
        if use_redis == self.USE_REDIS_TRUE:
            return True, output
        for c in web.options.get_cmd_attr(opt['mode'], opt['cmd'], "choice"):
            if c['opt'] == 'client_data' and 'client_data' in opt and opt['client_data'] is None:
                return True, output
        return False, None

    async def exec_cmd(self, req:Request, res:Response, web:Web, title:str, opt:Dict[str, Any],
                       nothread:bool=False, appcls=None, resqueue:queue.Queue=None) -> List[Dict[str, Any]]:
        """
        コマンドを実行する

        Args:
            req (Request): リクエスト
            res (Response): レスポンス
            web (Web): Webオブジェクト
            title (str): タイトル
            opt (dict): オプション
            nothread (bool, optional): スレッドを使わないかどうか. Defaults to False.
            resqueue (queue.Queue, optional): 結果を格納するキュー. Defaults to None.
        Returns:
            list: コマンド実行結果
        """
        tags = []
        if 'tag' in opt and isinstance(opt['tag'], list):
            tags = [t for t in opt['tag'] if t is not None and t != '']
        if 'mode' in opt and 'cmd' in opt:
            tags += [f"{opt['mode']}_{opt['cmd']}"]
        audit_write_opt = web.options.audit_exec(req, res, web, tags=tags, title=title, body=opt)
        appcls = self.appcls if appcls is None else appcls
        appcls = app.CmdBoxApp if appcls is None else appcls
        web.container['cmdbox_app'] = ap = appcls.getInstance(appcls=appcls, ver=self.ver)
        opt['allow_groups'] = None # allow_groupsはパラメータから取得しない（アクセスコントロールで使用するため）
        if 'mode' in opt and 'cmd' in opt:
            # webモードで特定のオプションを自動的にセットする
            opt['host'] = web.redis_host
            opt['port'] = web.redis_port
            opt['password'] = web.redis_password
            opt['svname'] = web.svname
            if not web.signin.check_cmd(req, res, opt['mode'], opt['cmd'], opt):
                return dict(warn=f'Execute command denyed. mode={opt["mode"]}, cmd={opt["cmd"]}, title={title}')
            _options = options.Options.getInstance()
            schema = _options.get_cmd_choices(opt['mode'], opt['cmd'], False, opt, skip_choice_fn=True)
            try:
                opt_path = web.cmds_path / f"cmd-{title}.json"
                feat = _options.get_cmd_feature(opt['mode'], opt['cmd'])
                loaded = common.loadopt(opt_path, False)
                for o in opt.keys():
                    if 'fwpath' in o and opt[o]: continue # fwpathはアクセスコントロールで使用するため、コマンドファイルから読み込まない
                    if 'rjpath' in o and opt[o]: continue # rjpathはアクセスコントロールで使用するため、コマンドファイルから読み込まない
                    found = False
                    for s in schema:
                        if 'opt' not in s or s['opt'] != o: continue
                        if 'web' not in s or s['web'] not in ['mask', 'fixed']: continue
                        found = True
                    if not found or o not in loaded: continue
                    opt[o] = loaded[o]
                    if isinstance(feat, cmdbox_audit_write.AuditWrite) and hasattr(_options, 'audit_write_args') and o in _options.audit_write_args:
                        opt[o] = _options.audit_write_args[o]
                    elif isinstance(feat, cmdbox_audit_search.AuditSearch) and hasattr(_options, 'audit_search_args') and o in _options.audit_search_args:
                        opt[o] = _options.audit_search_args[o]
            except:
                pass
        # webモードで特定のオプションを自動的にセットする
        opt['host'] = web.redis_host
        opt['port'] = web.redis_port
        opt['password'] = web.redis_password
        opt['svname'] = web.svname
        if 'timeout' not in opt: opt['timeout'] = audit_write_opt['timeout']
        if 'retry_count' not in opt: opt['retry_count'] = audit_write_opt['retry_count']
        if 'retry_interval' not in opt: opt['retry_interval'] = audit_write_opt['retry_interval']
        opt['pg_enabled'] = audit_write_opt['pg_enabled']
        opt['pg_host'] = audit_write_opt['pg_host']
        opt['pg_port'] = audit_write_opt['pg_port']
        opt['pg_user'] = audit_write_opt['pg_user']
        opt['pg_password'] = audit_write_opt['pg_password']
        opt['pg_dbname'] = audit_write_opt['pg_dbname']
        opt['retention_period_days'] = audit_write_opt['retention_period_days']
        if not 'clmsg_id' in opt:  # optに含まれる場合は処理しない
            if req.session is not None and 'signin' in req.session and req.session['signin'] is not None:
                if 'clmsg_id' in req.session['signin'] and req.session['signin']['clmsg_id'] is not None:
                    opt['clmsg_id'] = req.session['signin']['clmsg_id']
        opt['data'] = web.data
        opt['client_data'] = web.data
        opt['signin_file'] = web.signin.signin_file
        opt['cache_clear'] = opt['cache_clear'] if 'cache_clear' in opt else web.cache_clear
        opt['cache_timeout'] = web.cache_timeout
        opt['meta'] = opt['meta'] if 'meta' in opt else {}
        if req.session is not None and 'signin' in req.session and req.session['signin'] is not None:
            if 'groups' in req.session['signin'] and req.session['signin']['groups'] is not None:
                signin_groups = req.session['signin']['groups']
                opt['groups'] = signin_groups
                opt['signin_groups'] = signin_groups # サインインユーザーのグループを設定
                # allow_groupsが設定されているとき、signin_groupsが含まれているかを確認する
                if opt.get('allow_groups', None):
                    allow_groups = opt['allow_groups']
                    if type(allow_groups) is str: allow_groups = [allow_groups]
                    allow_groups = [group for group in allow_groups if group and group.strip()] # 空文字列を除外
                    if allow_groups and not any(group in signin_groups for group in allow_groups):
                        return [dict(warn=f'You attempted to run an unauthorized command-let. ( your groups: {signin_groups} )')]
                    opt['allow_groups'] = allow_groups
            if 'name' in req.session['signin'] and req.session['signin']['name'] is not None:
                signin_user = req.session['signin']['name']
                opt['meta'].update(dict(last_access_user=signin_user)) # ファイル操作のmeta情報として最後にアクセスしたユーザーを記録
                opt['clmsg_user'] = signin_user # 監査ログ用のユーザー名を強制上書き
                opt['signin_user'] = signin_user # サインインユーザーを設定
        opt['meta'].update(dict(last_access_date=datetime.now().isoformat()))
        opt = self.coercion_param(req.session, opt.copy())
        opt['debug'] = web.debug
        ap.sv = None
        ap.cl = None
        ap.web = None
        async def _exec_cmd(cmdbox_app:app.CmdBoxApp, title, opt, req:Request, res:Response,
                            nothread=False, resqueue:queue.Queue=None) -> Any:
            try:
                signin.set_request_scope(dict(req=req, res=res, websocket=None, web=web))
                _stdin_body = None
                if '_stdin_body' in opt:
                    _stdin_body = opt['_stdin_body']
                    del opt['_stdin_body']
                logsize = 1024
                pt = re.compile(r'(pass|key|signin_file|data|host|port)')
                web.logger.info(f"exec_cmd: {opt.get('mode', None)}_{opt.get('cmd', None)}, opt=" \
                                + str({k:v if pt.search(k) is None else '***' for k,v in opt.items()})[:logsize])
                ret, output = self.chk_client_only(web, opt)
                if ret:
                    self.put_queue(resqueue, output)
                    if nothread: return output
                    self.callback_return_pipe_exec_func(web, title, output)
                    return output

                output_raw = 'output_raw' in opt and opt['output_raw']
                opt['output_raw'] = False
                opt_list, file_dict = web.options.mk_opt_list(opt)
                opt['output_raw'] = True
                if "--data" not in opt_list and opt.get('data', None) is not None:
                    # コマンドオプションで"data"オプションが指定されていない場合がある。
                    # "--data"オプションが指定されていない場合、opt['data']の内容を追加する。
                    # このオプションはログファイルの出力先で使用されるため補完する。
                    opt_list.extend(["--data", str(opt['data'])])
                old_stdout = sys.stdout
                old_stdin = sys.stdin
                if 'capture_stdout' in opt and opt['capture_stdout'] and 'stdin' in opt and opt['stdin'] and _stdin_body is None:
                    output = dict(warn=f'The "stdin" and "capture_stdout" options cannot be enabled at the same time. This is because it may cause a memory squeeze.')
                    self.put_queue(resqueue, output)
                    if nothread: return output
                    self.callback_return_pipe_exec_func(web, title, output)
                    return output
                # capture_stdoutは使用不可のため、常にFalseに設定
                should_capture_stdout = False # 'capture_stdout' in opt and opt['capture_stdout']
                ret_main = {}
                console = common.create_console(file=old_stdout)

                try:
                    capture_maxsize = opt['capture_maxsize'] if 'capture_maxsize' in opt else self.DEFAULT_CAPTURE_MAXSIZE
                    def to_json(o):
                        res_json = json.loads(o)
                        if 'output_image' in res_json and 'output_image_shape' in res_json:
                            img_npy = convert.b64str2npy(res_json["output_image"], res_json["output_image_shape"])
                            img_bytes = convert.npy2imgfile(img_npy, image_type='png')
                            res_json["output_image"] = convert.bytes2b64str(img_bytes)
                            res_json['output_image_name'] = f"{res_json['output_image_name'].strip()}.png"
                        return res_json
                    def run_main_serialized(scope) -> Tuple[int, Any, Any, str]:
                        signin.set_request_scope(scope)
                        # stdio差し替えとmain実行を同一スレッドで完結させる。
                        stdin_bkup = sys.stdin
                        stdout_bkup = sys.stdout
                        # capture_stdoutは使用不可のため、capturedは常にNoneに設定
                        captured = None # io.StringIO() if should_capture_stdout else None
                        try:
                            if _stdin_body is not None:
                                sys.stdin = io.BytesIO(_stdin_body)
                            if captured is not None:
                                sys.stdout = captured
                            st, rm, ob = cmdbox_app.main(
                                args_list=[common.chopdq(o) for o in opt_list],
                                file_dict=file_dict,
                                webcall=True,
                                resqueue=resqueue,
                            )
                            cap = '' if captured is None else captured.getvalue().strip()
                            return st, rm, ob, cap
                        finally:
                            sys.stdin = stdin_bkup
                            sys.stdout = stdout_bkup

                    loop = asyncio.get_running_loop()
                    stime = time.monotonic()
                    status, ret_main, obj, captured_output = await loop.run_in_executor(_CMD_EXECUTOR, run_main_serialized,
                                                                                        signin.get_request_scope())
                    web.logger.disabled = False # ログ出力を有効にする
                    if isinstance(obj, server.Server):
                        cmdbox_app.sv = obj
                    elif isinstance(obj, client.Client):
                        cmdbox_app.cl = obj
                    elif isinstance(obj, Web):
                        cmdbox_app.web = obj
                    web.logger.info(f'exec_cmd ({(time.monotonic()-stime):.3f}s): {status}, {ret_main}'[:logsize])
                    # capture_stdoutは使用不可のため、captured_outputは常にNoneになる
                    if should_capture_stdout:
                        output = captured_output.getvalue().strip()
                        output_size = len(output)
                        if output_size > capture_maxsize:
                            o = output.split('\n')
                            if len(o) > 0:
                                osize = len(o[0])
                                oidx = int(capture_maxsize / osize)
                                if oidx > 0:
                                    output = '\n'.join(o[-oidx:])
                                else:
                                    output = [dict(warn=f'The captured stdout was discarded because its size was larger than {capture_maxsize} bytes.')]
                            else:
                                output = [dict(warn=f'The captured stdout was discarded because its size was larger than {capture_maxsize} bytes.')]
                    else:
                        output = ret_main
                    if web.logger.level == logging.DEBUG:
                        old_stdout.write(f'EXEC OUTPUT => {output}'[:logsize]+'\n') # コマンド実行時のアウトプットはカラーリングしない
                except Exception as e:
                    msg = f'exec_cmd error. {traceback.format_exc()}'
                    common.console_log(console, message=f'EXEC  - {msg}'[:logsize], highlight=(len(msg)<logsize-10))
                    web.logger.warning(msg)
                    output = [dict(warn=f'<pre>{html.escape(traceback.format_exc())}</pre>')]
                finally:
                    web.logger.disabled = False # ログ出力を有効にする
                if should_capture_stdout:
                    self.callback_console_modal_log_func(web, output)
                try:
                    try:
                        ret = [to_json(o) for o in output.split('\n') if o.strip() != '']
                    except:
                        try:
                            ret = to_json(output)
                        except:
                            ret = ret_main
                    self.put_queue(resqueue, ret)
                    if nothread:
                        if isinstance(ret, str):
                            return PlainTextResponse(ret, media_type='text/plain')
                        elif isinstance(ret, bytes):
                            return StreamingResponse(io.BytesIO(ret), media_type='application/octet-stream')
                        elif output_raw:
                            if isinstance(ret, list):
                                if len(ret) > 0:
                                    ret = ret[0]
                                else:
                                    return dict(warn='No output.')
                            if not isinstance(ret, dict):
                                return ret
                            success = ret.get('success', {})
                            filename = success.get('name', None)
                            if filename is None:
                                if title is not None:
                                    filename = f"output_{title.replace(' ', '_').strip()}"
                                else:
                                    filename = "output"
                            mimetype = success.get('mime_type', None)
                            content_b64 = success.get('data', None)
                            # content_b64がNoneの場合はsuccess全体を出力する
                            if content_b64 is None: content_b64 = success
                            if type(content_b64) in [dict, list]:
                                # content_b64が辞書型又はリスト型の場合はJSON文字列に変換する
                                content_b64 = common.to_str(content_b64)
                                mimetype = 'application/json'
                                filename = f"{filename}.json"
                            try:
                                # content_b64をbase64デコードしてbytesに変換する。
                                # content_b64がbase64エンコードされていない場合はそのままcontent_b64をcontentとして扱う。
                                content = io.BytesIO(convert.b64str2bytes(content_b64))
                            except:
                                content = io.StringIO(content_b64)
                            headers = {}
                            if filename:
                                headers['Content-Disposition'] = f'attachment; filename="{convert.urlencode(filename)}"'
                            return StreamingResponse(content,
                                                     media_type=(mimetype if mimetype else 'application/octet-stream'),
                                                     headers=headers)
                        return ret
                    self.callback_return_cmd_exec_func(web, title, ret)
                except:
                    web.logger.warning(f'exec_cmd error.', exc_info=True)
                    self.put_queue(resqueue, output)
                    if nothread:
                        return output
                    self.callback_return_cmd_exec_func(web, title, output)
            finally:
                self.put_queue(resqueue, None)
        if nothread:
            return await _exec_cmd(ap, title, opt, req, res, True, resqueue=resqueue)
        asyncio.create_task(_exec_cmd(ap, title, opt, req, res, True, resqueue=resqueue))
        await asyncio.sleep(0)
        return [dict(warn='start_cmd')]
    
    def coercion_param(self, user_session:Dict[str, Any], opt:Dict[str, Any]) -> Dict[str, Any]:
        """
        コマンドオプションを強制的に値を設定する拡張ポイントです。

        Args:
            user_session (Dict[str, Any]): ユーザーセッション
            opt (Dict[str, Any]): 実行時のコマンドオプション

        Returns:
            Dict[str, Any]: 強制的に値を設定したコマンドオプション
        """
        return opt

    def put_queue(self, q:queue.Queue, data):
        """
        キューにデータを格納する

        Args:
            q (queue.Queue): キュー
            data: 格納するデータ
        """
        try:
            if q is not None:
                q.put(data, block=False)
        except queue.Full:
            pass