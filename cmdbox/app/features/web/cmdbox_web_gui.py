from cmdbox import version
from cmdbox.app import common, feature
from cmdbox.app.web import Web
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from typing import Dict, Any
import logging


class Gui(feature.WebFeature):
    def __init__(self, appcls, ver, language:str):
        super().__init__(appcls=appcls, ver=ver, language=language)
        self.version_info = [dict(tabid='versions_cmdbox', title=version.__title__,
                                  thisapp=True if version.__appid__ == ver.__appid__ else False,
                                  icon=f'assets/cmdbox/icon.png', url='versions_cmdbox')]

    def route(self, web:Web, app:FastAPI) -> None:
        """
        webモードのルーティングを設定します

        Args:
            web (Web): Webオブジェクト
            app (FastAPI): FastAPIオブジェクト
        """
        ondemand_load = web.logger.level == logging.DEBUG
        self.gui_html = web.doc_root / 'assets' / 'cmdbox' / 'gui.html'
        if not ondemand_load:
            if not self.gui_html.is_file():
                raise FileNotFoundError(f'gui_html is not found. ({self.gui_html})')
            with open(self.gui_html, 'r', encoding='utf-8') as f:
                self.gui_html_data = f.read()

        @app.get('/', response_class=HTMLResponse, responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def index(req:Request, res:Response):
            signin = web.signin.check_signin(req, res)
            if signin is not None:
                return signin
            if 'signin' not in req.session:
                return RedirectResponse(url='/signin/')
            if 'group_sps' in req.session['signin'] and req.session['signin']['group_sps']:
                return RedirectResponse(url=f'/{req.session["signin"]["group_sps"][0]}')
            return RedirectResponse(url='/gui')

        @app.get('/gui', response_class=HTMLResponse, responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        @app.post('/gui', response_class=HTMLResponse, responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def gui(req:Request, res:Response):
            signin = web.signin.check_signin(req, res)
            if signin is not None:
                return signin
            em, headers = self.etag(web, req, str(self.gui_html.stat().st_mtime_ns))
            if em:
                return Response(status_code=304, headers=headers)
            if ondemand_load:
                if not self.gui_html.is_file():
                    raise HTTPException(status_code=404, detail=f'gui_html is not found. ({self.gui_html})')
                with open(self.gui_html, 'r', encoding='utf-8') as f:
                    web.options.audit_exec(req, res, web)
                    return HTMLResponse(f.read(), headers=headers)
            else:
                web.options.audit_exec(req, res, web)
                return HTMLResponse(self.gui_html_data, headers=headers)

        @app.get('/signin/gui/appid', response_class=PlainTextResponse, responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        @app.get('/gui/appid', response_class=PlainTextResponse, responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def appid(req:Request, res:Response):
            hash_value = int(common.hash_password(self.ver.__appid__, 'md5')[:16], 16)
            em, headers = self.etag(web, req, str(hash_value), force_cache=True)
            if em:
                return Response(status_code=304, headers=headers)
            return Response(content=self.ver.__appid__, headers=headers)

        @app.get('/signin/gui/title', response_class=PlainTextResponse, responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        @app.get('/gui/title', response_class=PlainTextResponse, responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def title(req:Request, res:Response):
            hash_value = int(common.hash_password(self.ver.__title__, 'md5')[:16], 16)
            em, headers = self.etag(web, req, str(hash_value), force_cache=True)
            if em:
                return Response(status_code=304, headers=headers)
            return Response(content=self.ver.__title__, headers=headers)

        @app.get('/gui/version_info', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def version_info(req:Request, res:Response):
            hash_value = int(common.hash_password(common.to_str(self.version_info), 'md5')[:16], 16)
            em, headers = self.etag(web, req, str(hash_value), force_cache=True)
            if em:
                return Response(status_code=304, headers=headers)
            res.headers.update(headers)
            return self.version_info

        @app.get('/gui/user_info', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def user_info(req:Request, res:Response):
            if 'signin' not in req.session:
                raise HTTPException(status_code=401, detail=self.DEFAULT_401_MESSAGE)
            if 'name' not in req.session['signin']:
                raise HTTPException(status_code=401, detail=self.DEFAULT_401_MESSAGE)
            name = req.session['signin']['name']
            try:
                users = web.user_list(name)
                # oauth2やsamlの場合、user_listに登録されていない可能性があるため、セッションのユーザー情報を返す
                if users is None or len(users) == 0 or users[0]['hash'] == 'oauth2' or users[0]['hash'] == 'saml':
                    ret = req.session['signin'].copy() 
                    del ret['password']
                    return ret
                    #return dict(warn='User information is not found.')
                return users[0]
            except Exception as e:
                return dict(error=f'{e}')

        @app.get('/gui/filemenu', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def filemenu(req:Request, res:Response):
            return web.filemenu

        @app.get('/gui/toolmenu', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def toolmenu(req:Request, res:Response):
            if 'signin' not in req.session:
                raise HTTPException(status_code=401, detail=self.DEFAULT_401_MESSAGE)
            ret = dict()
            for k, v in web.toolmenu.items():
                path_jadge = web.signin._check_path(req, res, v['href'], req.session['signin'],
                                                    web.signin.signin_file_data, web.logger)
                if path_jadge is not None:
                    continue
                ret[k] = v
            return ret

        @app.get('/gui/viewmenu', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def viewmenu(req:Request, res:Response):
            return web.viewmenu

        @app.get('/gui/aboutmenu', responses=feature.WebFeature.DEFAULT_RESPONCE_STATES)
        async def aboutmenu(req:Request, res:Response):
            return web.aboutmenu

    def callback_console_modal_log_func(self, web:Web, output:Dict[str, Any]):
        """
        コンソールモーダルにログを出力する

        Args:
            web (Web): Webオブジェクト
            output (Dict[str, Any]): 出力
        """
        if web.logger.level == logging.DEBUG:
            output_str = common.to_str(output, slise=100)
            web.logger.debug(f"web.callback_console_modal_log_func: output={output_str}")
        web.cb_queue.put(('js_console_modal_log_func', None, output))

    def callback_return_cmd_exec_func(self, web:Web, title:str, output:Dict[str, Any]):
        """
        コマンド実行結果を返す

        Args:
            web (Web): Webオブジェクト
            title (str): タイトル
            output (Dict[str, Any]): 出力
        """
        if web.logger.level == logging.DEBUG:
            output_str = common.to_str(output, slise=100)
            web.logger.debug(f"web.callback_return_cmd_exec_func: output={output_str}")
        web.cb_queue.put(('js_return_cmd_exec_func', title, output))

    def callback_return_pipe_exec_func(self, web:Web, title:str, output:Dict[str, Any]):
        """
        パイプライン実行結果を返す

        Args:
            web (Web): Webオブジェクト
            title (str): タイトル
            output (Dict[str, Any]): 出力
        """
        if web.logger.level == logging.DEBUG:
            output_str = common.to_str(output, slise=100)
            web.logger.debug(f"web.callback_return_pipe_exec_func: title={title}, output={output_str}")
        web.cb_queue.put(('js_return_pipe_exec_func', title, output))

    def callback_return_stream_log_func(self, web:Web, output:Dict[str, Any]):
        """
        ストリームログを返す

        Args:
            web (Web): Webオブジェクト
            output (Dict[str, Any]): 出力
        """
        if web.logger.level == logging.DEBUG:
            output_str = common.to_str(output, slise=100)
            web.logger.debug(f"web.callback_return_stream_log_func: output={output_str}")
        web.cb_queue.put(('js_return_stream_log_func', None, output))

    def mk_curl_fileup(self, web:Web, cmd_opt:Dict[str, Any]) -> str:
        """
        curlコマンド文字列を作成する

        Args:
            web (Web): Webオブジェクト
            cmd_opt (dict): コマンドのオプション
        
        Returns:
            str: curlコマンド文字列
        """
        if 'mode' not in cmd_opt or 'cmd' not in cmd_opt:
            return ""
        curl_fileup = set()
        for ref in web.options.get_cmd_choices(cmd_opt['mode'], cmd_opt['cmd'], True,
                                               cmd_opt, skip_choice_fn=True):
            if 'fileio' not in ref or ref['fileio'] != 'in':
                continue
            if ref['opt'] in cmd_opt and cmd_opt[ref['opt']] != '':
                curl_fileup.add(f'-F "{ref["opt"]}=@&lt;{ref["opt"]}&gt;"')
        if 'stdin' in cmd_opt and cmd_opt['stdin']:
            curl_fileup.add(f'-F "input_file=@&lt;input_file&gt;"')
        return " ".join(curl_fileup)

    def toolmenu(self, web:Web) -> Dict[str, Any]:
        """
        ツールメニューの情報を返します

        Args:
            web (Web): Webオブジェクト
        
        Returns:
            Dict[str, Any]: ツールメニュー情報
        
        Sample::

            {
                'filer': {
                    'html': 'Filer',
                    'href': 'filer',
                    'target': '_blank',
                    'css_class': 'dropdown-item',
                    'onclick': 'alert("filer")'
                }
            }
        """
        return dict(command=dict(html='Command', href='gui', target='_blank', css_class='dropdown-item'))
