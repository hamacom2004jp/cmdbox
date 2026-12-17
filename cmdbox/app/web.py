from cmdbox.app import common, options
from cmdbox.app.auth import role
from cmdbox.app.commons import module, redis_client
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Response
from pathlib import Path
from redis.asyncio import Redis
from starsessions import SessionAutoloadMiddleware, SessionMiddleware
from starsessions.stores.redis import RedisStore
from typing import Any, Callable, Dict, List, Union
from uvicorn.config import Config
import copy
import ctypes
import datetime
import gevent
import json
import jwt
import logging
import multiprocessing
import os
import platform
import requests
import queue
import signal
import time
import threading
import traceback
import uvicorn
import webbrowser

# Windowsでは、asyncioのproactor transportがリモートピアが強制的にソケットを閉じた場合に
# ConnectionResetErrorを発生させることがあります。このトレースバックは無害ですが騒がしいです。
# 内部の_call_connection_lostをラップしてConnectionResetErrorを無視することで、
# サーバーがクライアントの切断時に例外トレースを出力しないようにします。
if platform.system() == "Windows":
    try:
        from asyncio import proactor_events
        _orig__call_connection_lost = proactor_events._ProactorBasePipeTransport._call_connection_lost
        def _call_connection_lost_safe(self, *args, **kwargs):
            try:
                return _orig__call_connection_lost(self, *args, **kwargs)
            except ConnectionResetError:
                # シャットダウン中に発生した良性な接続リセットを無視する
                return None
        proactor_events._ProactorBasePipeTransport._call_connection_lost = _call_connection_lost_safe
    except Exception:
        # monkeypatchingに問題が発生した場合は、デフォルトの動作に戻す
        pass
    
    # Windows上でのAsyncIO非同期Redisクライアントの問題対応
    # ProactorでUNIXソケットが使用できないため、SelectorEventLoopを強制
    try:
        import asyncio
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    except Exception:
        pass


class MergeRedisStore(RedisStore):
    """同一セッションの並行リクエストを3-wayマージするRedisストア。"""

    _SESSION_BASELINE = '__cmdbox_session_baseline__'

    async def read(self, session_id:str, lifetime:int) -> bytes:
        value = await super().read(session_id, lifetime)
        if not value:
            return value
        try:
            data = json.loads(value)
        except (json.JSONDecodeError, UnicodeDecodeError, TypeError):
            return value
        data[self._SESSION_BASELINE] = copy.deepcopy(data)
        return json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode('utf-8')

    async def write(self, session_id:str, data:bytes, lifetime:int, ttl:int) -> str:
        try:
            current = json.loads(data)
            baseline = current.pop(self._SESSION_BASELINE, None)
        except (json.JSONDecodeError, UnicodeDecodeError, TypeError):
            return await super().write(session_id, data, lifetime, ttl)
        if not isinstance(baseline, dict):
            return await super().write(session_id, data, lifetime, ttl)

        latest = json.loads(await super().read(session_id, lifetime) or b'{}')
        if not isinstance(latest, dict):
            latest = dict()
        baseline.pop(self._SESSION_BASELINE, None)
        merged = self._merge_session_value(baseline, current, latest)
        merged['__metadata__'] = current.get('__metadata__', latest.get('__metadata__', dict()))
        encoded = json.dumps(merged, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        return await super().write(session_id, encoded, lifetime, ttl)

    def _merge_session_value(self, baseline:Any, current:Any, latest:Any) -> Any:
        """リクエスト開始時から変更された値だけを最新セッションへ適用する。"""
        if isinstance(baseline, dict) and isinstance(current, dict):
            result = copy.deepcopy(latest) if isinstance(latest, dict) else dict()
            for key in set(baseline) | set(current):
                if key not in baseline:
                    if key in current:
                        result[key] = copy.deepcopy(current[key])
                elif key not in current:
                    if key in latest and latest[key] == baseline[key]:
                        del result[key]
                else:
                    if current[key] != baseline[key]:
                        result[key] = self._merge_session_value(baseline[key], current[key],
                                                        result.get(key, baseline[key]))
            return result
        return copy.deepcopy(current) if current != baseline else copy.deepcopy(latest)

class Web:
    @classmethod
    def getInstance(cls, *args, **kwargs) -> 'Web':
        """
        Webクラスのインスタンスを取得する
        Args:
            *args: 可変長引数
            **kwargs: キーワード引数

        Returns:
            Web: Webクラスのインスタンス
        """
        if not hasattr(cls, '_instance'):
            cls._instance = cls(*args, **kwargs)
        return cls._instance

    def __init__(self, logger:logging.Logger, data:Path, tenant_id:str=None,
                 appcls=None, ver=None, language:str=None,
                 redis_host:str="localhost", redis_port:int=6379, redis_password:str=None, svname:str='server',
                 retry_count:int=3, retry_interval:int=5, timeout:int=60,
                 client_only:bool=False, doc_root:Path=None, gui_html:str=None,
                 filer_html:str=None, result_html:str=None, users_html:str=None, agent_html:str=None,
                 audit_html:str=None, assets:List[str]=None, limiter_html:str=None, status_html:str=None,
                 signin_html:str=None, notice_html:str=None, signin_file:str=None, gui_mode:bool=False,
                 cache_clear:bool=False, cache_timeout:int=60,
                 web_features_packages:List[str]=None, web_features_prefix:List[str]=[]):
        """
        cmdboxクライアント側のwebapiサービス

        Args:
            logger (logging): ロガー
            data (Path): コマンドやパイプラインの設定ファイルを保存するディレクトリ
            tenant_id (str, optional): テナントID. Defaults to None.
            appcls ([type], optional): アプリケーションクラス. Defaults to None.
            ver ([type], optional): バージョン. Defaults to None.
            language (str, optional): 言語. Defaults to None.
            redis_host (str, optional): Redisサーバーのホスト名. Defaults to "localhost".
            redis_port (int, optional): Redisサーバーのポート番号. Defaults to 6379.
            redis_password (str, optional): Redisサーバーのパスワード. Defaults to None.
            svname (str, optional): サーバーのサービス名. Defaults to 'server'.
            retry_count (int, optional): Redisサーバーへの再接続回数. Defaults to 3.
            retry_interval (int, optional): Redisサーバーに再接続までの秒数. Defaults to 5.
            timeout (int, optional): サーバーの応答が返ってくるまでの最大待ち時間. Defaults to 60.
            client_only (bool, optional): クライアントのみのサービスかどうか. Defaults to False.
            doc_root (Path, optional): カスタムファイルのドキュメントルート. フォルダ指定のカスタムファイルのパスから、doc_rootのパスを除去したパスでURLマッピングします。Defaults to None.
            gui_html (str, optional): GUIのHTMLファイル. Defaults to None.
            filer_html (str, optional): ファイラーのHTMLファイル. Defaults to None.
            result_html (str, optional): 結果のHTMLファイル. Defaults to None.
            users_html (str, optional): ユーザーのHTMLファイル. Defaults to None.
            agent_html (str, optional): エージェントのHTMLファイル. Defaults to None.
            audit_html (str, optional): 監査のHTMLファイル. Defaults to None.
            assets (List[str], optional): 静的ファイルのリスト. Defaults to None.
            limiter_html (str, optional): リミッターのHTMLファイル. Defaults to None.
            status_html (str, optional): ステータスのHTMLファイル. Defaults to None.
            signin_html (str, optional): ログイン画面のHTMLファイル. Defaults to None.
            notice_html (str, optional): お知らせのHTMLファイル. Defaults to None.
            signin_file (str, optional): ログイン情報のファイル. Defaults to args.signin_file.
            gui_mode (bool, optional): GUIモードかどうか. Defaults to False.
            cache_clear (bool, optional): キャッシュをクリアするかどうか. Defaults to False.
            cache_timeout (int, optional): キャッシュの有効期限(秒). Defaults to 60.
            web_features_packages (List[str], optional): webfeatureのパッケージ名のリスト. Defaults to None.
            web_features_prefix (List[str], optional): webfeatureのパッケージのモジュール名のプレフィックス. Defaults to None.
        """
        super().__init__()
        self.logger = logger
        self.debug = self.logger.level == logging.DEBUG
        self.data = data
        self.tenant_id = tenant_id
        self.appcls = appcls
        self.ver = ver
        self.language = language
        self.container = dict()
        self.redis_host = redis_host
        self.redis_port = redis_port
        self.redis_password = redis_password
        self.svname = svname
        self.retry_count = retry_count
        self.retry_interval = retry_interval
        self.timeout = timeout
        self.client_only = client_only
        if self.client_only:
            self.svname = 'client'
        if self.svname is None or self.svname == "":
            raise Exception("svname is empty.")
        if self.svname.find('-') >= 0:
            raise ValueError(f"Server name is invalid. '-' is not allowed. svname={svname}")
        self.redis_cli = redis_client.RedisClient(logger, host=redis_host, port=redis_port, password=redis_password, svname=svname)
        self.doc_root = Path(doc_root) if doc_root is not None else Path(__file__).parent.parent / 'web'
        self.gui_html = Path(gui_html) if gui_html is not None else Path(__file__).parent.parent / 'web' / 'gui.html'
        self.filer_html = Path(filer_html) if filer_html is not None else Path(__file__).parent.parent / 'web' / 'filer.html'
        self.result_html = Path(result_html) if result_html is not None else Path(__file__).parent.parent / 'web' / 'result.html'
        self.users_html = Path(users_html) if users_html is not None else Path(__file__).parent.parent / 'web' / 'users.html'
        self.audit_html = Path(audit_html) if audit_html is not None else Path(__file__).parent.parent / 'web' / 'audit.html'
        self.agent_html = Path(agent_html) if agent_html is not None else Path(__file__).parent.parent / 'web' / 'agent.html'
        self.assets = []
        if assets is not None:
            if not isinstance(assets, list):
                raise ValueError(f'assets is not list. ({assets})')
            for a in assets:
                asset = Path(a)
                if asset.is_dir():
                    self.assets += [p for p in asset.glob('**/*') if p.is_file()]
                elif asset.is_file():
                    self.assets.append(asset)
                else:
                    logger.warning(f'assets not found. ({asset})')
        self.limiter_html = Path(limiter_html) if limiter_html is not None else Path(__file__).parent.parent / 'web' / 'limiter.html'
        self.status_html = Path(status_html) if status_html is not None else Path(__file__).parent.parent / 'web' / 'status.html'
        self.signin_html = Path(signin_html) if signin_html is not None else Path(__file__).parent.parent / 'web' / 'signin.html'
        self.notice_html = Path(notice_html) if notice_html is not None else Path(__file__).parent.parent / 'web' / 'notice.html'
        self.signin_file = Path(signin_file) if signin_file is not None else None
        self.gui_html_data = None
        self.filer_html_data = None
        self.result_html_data = None
        self.users_html_data = None
        self.audit_html_data = None
        self.assets_data = None
        self.limiter_html_data = None
        self.status_html_data = None
        self.agent_html_data = None
        self.signin_html_data = None
        self.notice_html_data = None
        self.cache_clear = cache_clear
        self.cache_timeout = cache_timeout
        self.gui_mode = gui_mode
        self.web_features_packages = web_features_packages
        self.web_features_prefix = web_features_prefix
        self.cmds_path = self.data / ".cmds"
        self.pipes_path = self.data / ".pipes"
        self.users_path = self.data / ".users"
        self.audit_path = self.data / '.audit'
        self.agent_path = self.data / '.agent'
        self.static_root = Path(__file__).parent.parent / 'web'
        common.mkdirs(self.cmds_path)
        common.mkdirs(self.pipes_path)
        common.mkdirs(self.users_path)
        common.mkdirs(self.audit_path)
        common.mkdirs(self.agent_path)
        self.pipe_th = None
        self.img_queue = queue.Queue(1000)
        self.cb_queue = queue.Queue(1000)
        self.options = options.Options.getInstance()
        self.webcap_client = requests.Session()
        from cmdbox.app.auth import signin, signin_saml
        signin_file_data = signin.Signin.load_signin_file(self.signin_file, None, self=self, logger=logger)
        self.signin = signin.getDefaultInstance(self.logger, self.signin_file, signin_file_data, self.redis_cli,
                                                self.appcls, self.ver, self.language)
        self.signin_saml = signin_saml.SigninSAML(self.logger, self.signin_file, signin_file_data, self.redis_cli,
                                                  self.appcls, self.ver, self.language)
        signin.Signin.set_webcls(self.__class__)
        self.role_class = role.get_RoleClass(signin_file_data)

        if self.logger.level == logging.DEBUG:
            self.logger.debug(f"web init parameter: data={self.data} -> {self.data.absolute() if self.data is not None else None}")
            self.logger.debug(f"web init parameter: redis_host={self.redis_host}")
            self.logger.debug(f"web init parameter: redis_port={self.redis_port}")
            self.logger.debug(f"web init parameter: redis_password=********")
            self.logger.debug(f"web init parameter: svname={self.svname}")
            self.logger.debug(f"web init parameter: client_only={self.client_only}")
            self.logger.debug(f"web init parameter: gui_html={self.gui_html} -> {self.gui_html.absolute() if self.gui_html is not None else None}")
            self.logger.debug(f"web init parameter: filer_html={self.filer_html} -> {self.filer_html.absolute() if self.filer_html is not None else None}")
            self.logger.debug(f"web init parameter: result_html={self.result_html} -> {self.result_html.absolute() if self.result_html is not None else None}")
            self.logger.debug(f"web init parameter: users_html={self.users_html} -> {self.users_html.absolute() if self.users_html is not None else None}")
            self.logger.debug(f"web init parameter: audit_html={self.audit_html} -> {self.audit_html.absolute() if self.audit_html is not None else None}")
            self.logger.debug(f"web init parameter: agent_html={self.agent_html} -> {self.agent_html.absolute() if self.agent_html is not None else None}")
            self.logger.debug(f"web init parameter: assets={self.assets} -> {[a.absolute() for a in self.assets] if self.assets is not None else None}")
            self.logger.debug(f"web init parameter: limiter_html={self.limiter_html} -> {self.limiter_html.absolute() if self.limiter_html is not None else None}")
            self.logger.debug(f"web init parameter: status_html={self.status_html} -> {self.status_html.absolute() if self.status_html is not None else None}")
            self.logger.debug(f"web init parameter: signin_html={self.signin_html} -> {self.signin_html.absolute() if self.signin_html is not None else None}")
            self.logger.debug(f"web init parameter: notice_html={self.notice_html} -> {self.notice_html.absolute() if self.notice_html is not None else None}")
            self.logger.debug(f"web init parameter: signin_file={self.signin_file} -> {self.signin_file.absolute() if self.signin_file is not None else None}")
            self.logger.debug(f"web init parameter: gui_mode={self.gui_mode}")
            self.logger.debug(f"web init parameter: web_features_packages={self.web_features_packages}")
            self.logger.debug(f"web init parameter: web_features_prefix={self.web_features_prefix}")
            self.logger.debug(f"web init parameter: cmds_path={self.cmds_path} -> {self.cmds_path.absolute() if self.cmds_path is not None else None}")
            self.logger.debug(f"web init parameter: pipes_path={self.pipes_path} -> {self.pipes_path.absolute() if self.pipes_path is not None else None}")
            self.logger.debug(f"web init parameter: users_path={self.users_path} -> {self.users_path.absolute() if self.users_path is not None else None}")
            self.logger.debug(f"web init parameter: audit_path={self.audit_path} -> {self.audit_path.absolute() if self.audit_path is not None else None}")
            self.logger.debug(f"web init parameter: agent_path={self.agent_path} -> {self.agent_path.absolute() if self.agent_path is not None else None}")

    def init_webfeatures(self, app:FastAPI):
        self.filemenu = dict()
        self.toolmenu = dict()
        self.viewmenu = dict()
        self.aboutmenu = dict()
        if self.options.is_features_loaded('web'):
            return
        # webfeatureの読込み
        self.wf_dep = []
        def wf_route(pk, prefix, excludes, w, app, appcls, ver, language, logger):
            if pk in w.wf_dep: return
            w.wf_dep.append(pk)
            for wf in module.load_webfeatures(pk, prefix, excludes, appcls=appcls, ver=ver, language=language, logger=logger):
                wf.route(self, app)
                self.filemenu = {**self.filemenu, **wf.filemenu(w)}
                self.toolmenu = {**self.toolmenu, **wf.toolmenu(w)}
                self.viewmenu = {**self.viewmenu, **wf.viewmenu(w)}
                self.aboutmenu = {**self.aboutmenu, **wf.aboutmenu(w)}

        if self.web_features_packages is not None:
            if self.web_features_prefix is None:
                raise ValueError(f"web_features_prefix is None. web_features_prefix={self.web_features_prefix}")
            if len(self.web_features_prefix) != len(self.web_features_packages):
                raise ValueError(f"web_features_prefix is not match. web_features_packages={self.web_features_packages}, web_features_prefix={self.web_features_prefix}")
            for i, pn in enumerate(self.web_features_packages):
                wf_route(pn, self.web_features_prefix[i], [], self, app, self.appcls, self.ver, self.language, self.logger)
        self.options.load_features_file('web',
                                        lambda pk, pn, excludes, appcls, ver, language, logger, _: wf_route(pk, pn, excludes, self, app, appcls, ver, language, logger),
                                        self.tenant_id, self.appcls, self.ver, self.language, self.logger)
        wf_route("cmdbox.app.features.web", "cmdbox_web_", [], self, app, self.appcls, self.ver, self.language, self.logger)
        # エイリアスの登録
        self.options.load_features_aliases_web(app.routes, self.logger)
        # 読込んだrouteの内容をログに出力
        if self.logger.level == logging.DEBUG:
            for route in app.routes:
                self.logger.debug(f"loaded webfeature: {route}")
        # 重複したパスをチェック
        routes = {}
        for route in app.routes.copy():
            path = getattr(route, "path", None)
            methods = getattr(route, "methods", None)
            endpoint:Callable = getattr(route, "endpoint", None)
            key = f"{methods}-{path}"
            if key in routes:
                # 重複したパスがある場合は、先に登録されたルートを削除して、後に登録されたルートを優先する
                app.routes.remove(routes[key]['route'])
                ep = routes[key]['endpoint']
                self.logger.warning(f"Duplicate web route path:{key}, " + \
                                 f"endpoint:{ep.__module__}.{ep.__class__.__name__}.{ep.__name__}" + \
                                 f" -> {endpoint.__module__}.{endpoint.__class__.__name__}.{endpoint.__name__}")
            else:
                routes[key] = dict(path=path, methods=methods, endpoint=endpoint, route=route)

    def get_role(self, role_name:str) -> role.Role:
        """
        指定されたrole_nameに対応するRoleを取得する

        Args:
            role_name (str): 取得対象のロール名

        Returns:
            Role: 指定されたrole_nameに対応するRole
        """
        if self.role_class is None:
            raise ValueError(f"Role class is not defined.")
        if self.role_class.valid_role(role_name) is False:
            raise ValueError(f"Invalid role name: {role_name}")
        return self.role_class[role_name]

    def list_role(self, req:Request=None) -> List[role.Role]:
        """
        登録されている全てのロールを取得する

        Args:
            req (Request): リクエストオブジェクト
        Returns:
            List[Role]: 登録されている全てのロール
        """
        if self.role_class is None:
            return []
        return [r for r in self.role_class]

    def is_my(self, req, uid:Union[str, int], user_name:str) -> bool:
        """
        自分の情報かどうかを確認する

        Args:
            req (Request): リクエストオブジェクト
            uid (Union[str, int]): ユーザーID
            user_name (str): ユーザー名

        Returns:
            bool: 自分の情報であればTrue、そうでなければFalse
        """
        if req is None or 'signin' not in req.session:
            return False
        if str(req.session['signin'].get('uid')) == str(uid) and req.session['signin'].get('name') == user_name:
            return True
        return False

    def has_role(self, req, req_role_names:Union[str, List[str]]) -> bool:
        """
        指定されたロールを持っているか確認する

        Args:
            req (Request): リクエストオブジェクト
            req_role_names (Union[str, List[str]]): 確認対象のロール名またはロール名のリスト

        Returns:
            bool: 指定されたreq_role_namesのロールを持っている場合はTrue、持っていない場合はFalse
        """
        # セッション情報がない場合は確認不要とする
        if req is None or 'signin' not in req.session:
            return True
        # ユーザーが所有しているRoleが無い場合はFalse
        user_role_names = req.session['signin'].get('roles', {}) or []
        if user_role_names is None:
            return False
        # 確認対象のRoleが無い場合はFalse
        if isinstance(user_role_names, str):
            user_role_names = [user_role_names]
        if req_role_names is None:
            return True
        if isinstance(req_role_names, str):
            req_role_names = [req_role_names]
        # ユーザーが所有しているRoleと確認対象のRoleを取得
        user_roles = [self.get_role(r) for r in user_role_names]
        req_roles = [self.get_role(r) for r in req_role_names]
        # 確認対象のRoleをユーザーが所有しているかどうかを判定
        return any(user_role.has_children(req_role) for user_role in user_roles for req_role in req_roles)

    def in_group(self, req, signin_data:Dict[str, Any], req_group_names:Union[str, List[str]]) -> bool:
        """
        指定されたグループに所属しているか確認する

        Args:
            req (Request): リクエストオブジェクト
            signin_data (Dict[str, Any]): サインインファイルのデータ
            req_group_names (Union[str, List[str]]): 確認対象のグループ名またはグループ名のリスト

        Returns:
            bool: 指定されたreq_group_namesのグループに所属している場合はTrue、所属していない場合はFalse
        """
        if req is None or 'signin' not in req.session or not signin_data:
            return True
        user_group_names = req.session['signin'].get('groups', {}) or []
        if isinstance(user_group_names, str):
            user_group_names = [user_group_names]
        if req_group_names is None:
            return True
        if isinstance(req_group_names, str):
            req_group_names = [req_group_names]
        req_group_names = self.signin.parent_group(signin_data, req_group_names)
        return any(g in user_group_names for g in req_group_names)

    def change_password(self, user_name:str, password:str, new_password:str, confirm_password:str):
        """
        パスワードを変更する

        Args:
            user_name (str): ユーザー名
            new_password (str): 新しいパスワード
            confirm_password (str): 確認用パスワード

        Raises:
            HTTPException: パスワードが一致しない場合
            HTTPException: ユーザーが存在しない場合
        """
        signin_data = self.signin.signin_file_data
        if signin_data is None:
            raise ValueError(f'signin_file_data is None. ({self.signin_file})')
        if self.signin_file is None:
            raise ValueError(f"signin_file is None.")
        if user_name is None or user_name == '':
            return dict(warn="User name is empty.")
        if password is None or password == '':
            return dict(warn="Password is empty.")
        if new_password is None or new_password == '':
            return dict(warn="New password is empty.")
        if confirm_password is None or confirm_password == '':
            return dict(warn="Confirm password is empty.")
        if new_password != confirm_password:
            return dict(warn="Password does not match.")
        for u in signin_data['users']:
            if u['name'] == user_name:
                p = password if u['hash'] == 'plain' else common.hash_password(password, u['hash'])
                if u['password'] != p:
                    return dict(warn="Password does not match.")
                jadge, msg = self.signin.check_password_policy(user_name, password, new_password)
                if not jadge:
                    return dict(warn=msg)
                u['password'] = new_password if u['hash'] == 'plain' else common.hash_password(new_password, u['hash'])
                # パスワード更新日時の保存
                self.user_data(None, u['uid'], user_name, 'password', 'last_update', datetime.datetime.now())
                # サインインファイルの保存
                self.signin.signin_file_data = signin_data
                common.save_yml(self.signin_file, signin_data, nolock=False)
                return dict(success="Password changed.")
        return dict(warn="User not found.")

    def get_user_apikeys(self, req:Request, signin_data:Dict[str, Any], user:Dict[str, Any], include_legacy:bool=True) -> Dict[str, str]:
        """
        ユーザーのApiKey一覧を取得する（user_data優先、必要に応じてsignin_fileをフォールバック）

        Args:
            req (Request): リクエストオブジェクト
            signin_data (Dict[str, Any]): サインインファイルデータ
            user (Dict[str, Any]): ユーザー情報
            include_legacy (bool, optional): signin_fileのapikeysをフォールバックとして含めるか. Defaults to True.

        Returns:
            Dict[str, str]: ApiKey名とApiKeyのマップ
        """
        if user is None:
            return dict()
        uid = user.get('uid', None)
        user_name = user.get('name', None)
        apikeys = dict()
        if uid is not None and user_name:
            user_apikeys = self.user_data(req, uid, user_name, 'apikey')
            if isinstance(user_apikeys, dict):
                apikeys = copy.deepcopy(user_apikeys)
        if include_legacy and isinstance(user.get('apikeys', None), dict):
            # 既存のsignin_file由来データは、未移行キーの救済としてのみマージする
            for k, v in user['apikeys'].items():
                if k not in apikeys:
                    apikeys[k] = v
        return apikeys

    def save_user_apikeys(self, req:Request, uid:str, user_name:str, apikeys:Dict[str, str]):
        """
        ユーザーのApiKey一覧をuser_dataへ保存する

        Args:
            uid (str): ユーザーID
            user_name (str): ユーザー名
            apikeys (Dict[str, str]): 保存するApiKey一覧
        """
        current = self.user_data(req, uid, user_name, 'apikey')
        current = current if isinstance(current, dict) else dict()
        for k in list(current.keys()):
            if k not in apikeys:
                self.user_data(req, uid, user_name, 'apikey', k, delkey=True)
        for k, v in apikeys.items():
            self.user_data(req, uid, user_name, 'apikey', k, v)

    def is_buildin_user(self, user_name:str) -> bool:
        """
        指定されたユーザーがビルトインユーザーかどうかを判定する

        Args:
            user_name (str): ユーザー名

        Returns:
            bool: ビルトインユーザーであればTrue、それ以外はFalse
        """
        user = self.user_list(user_name);
        if not user:
            return False
        user = user[0]
        return 'buildin' in user and user['buildin'] is True

    def user_list(self, name:str=None) -> List[Dict[str, Any]]:
        """
        サインインファイルのユーザー一覧を取得する

        Args:
            name (str, optional): ユーザー名. Defaults to None.

        Returns:
            List[Dict[str, Any]]: ユーザー一覧
        """
        signin_data = self.signin.signin_file_data
        if signin_data is None:
            raise ValueError(f'signin_file_data is None. ({self.signin_file})')
        if self.signin_file is None:
            raise ValueError(f"signin_file is None.")
        ret = []
        for u in copy.deepcopy(signin_data['users']):
            u['password'] = '********'
            apikeys = self.get_user_apikeys(None, signin_data, u, include_legacy=True)
            if len(apikeys) > 0:
                u['apikeys'] = apikeys
            elif 'apikeys' in u:
                del u['apikeys']
            if 'apikeys' in u:
                for an, ak in u['apikeys'].items():
                    exp = '-'
                    try:
                        cls = self.signin.__class__
                        publickey = None
                        if cls.verify_jwt_certificate is not None:
                            publickey = cls.verify_jwt_certificate.public_key()
                        if publickey is None and cls.verify_jwt_publickey is not None:
                            publickey = cls.verify_jwt_publickey
                        t = jwt.decode(ak, publickey, algorithms=[cls.verify_jwt_algorithm],
                                       issuer=cls.verify_jwt_issuer, audience=cls.verify_jwt_audience,
                                       options={'verify_iss': cls.verify_jwt_issuer is not None,
                                                'verify_aud': cls.verify_jwt_audience is not None})
                        exp = datetime.datetime.fromtimestamp(t['exp']).strftime('%Y-%m-%d %H:%M:%S')
                        u['apikeys'][an] = (ak, exp, '-')
                    except jwt.exceptions.InvalidTokenError as e:
                        u['apikeys'][an] = (ak, '-', str(e))
                    except Exception as e:
                        u['apikeys'][an] = (ak, '-', '-')
            u['groups'] = self.signin.parent_group(signin_data, u['groups'])
            if u['name'] == name:
                return [u]
            signin_last = self.user_data(None, u['uid'], u['name'], 'signin', 'last_update')
            pass_last_update = self.user_data(None, u['uid'], u['name'], 'password', 'last_update')
            pass_miss_count = self.user_data(None, u['uid'], u['name'], 'password', 'pass_miss_count')
            pass_miss_last = self.user_data(None, u['uid'], u['name'], 'password', 'pass_miss_last')

            if name is None or name == '':
                ret.append({**u, **dict(last_signin=signin_last, pass_last_update=pass_last_update,
                                pass_miss_count=pass_miss_count, pass_miss_last=pass_miss_last)})
        return ret

    def apikey_add(self, req:Request, user:Dict[str, Any]) -> str:
        """
        サインインファイルにユーザーのApiKeyを追加する

        Args:
            req (Request): リクエストオブジェクト
            user (Dict[str, Any]): ユーザー情報

        Returns:
            str: ApiKey
        """
        # Roleによる権限確認
        pfrole = self.has_role(req, ['PFDEVELOPER', 'PFMASTER'])
        admrole = self.has_role(req, ['USERADMIN'])
        mgrrole = self.has_role(req, ['MANAGER'])
        uid, user_name = user.get('uid'), user.get('name')
        myrole = self.is_my(req, uid, user_name)
        if not pfrole and not admrole and not mgrrole and not myrole:
            raise ValueError(f"User does not have the required role to access this data.")
        signin_data = self.signin.signin_file_data
        if signin_data is None:
            raise ValueError(f'signin_file_data is None. ({self.signin_file})')
        if self.signin_file is None:
            raise ValueError(f"signin_file is None.")
        if 'name' not in user:
            raise ValueError(f"User name is not found.")
        if 'apikey_name' not in user:
            raise ValueError(f"ApiKey name is not found.")
        if len([u for u in signin_data['users'] if u['name'] == user['name']]) <= 0:
            raise ValueError(f"User name is not exists.")
        apikey:str = None
        for u in signin_data['users']:
            if u['name'] == user['name']:
                # 所属グループ以外は編集できない
                if not pfrole and not admrole and not myrole and not self.in_group(req, signin_data, u.get('groups', [])):
                    raise ValueError(f"You cannot edit users who are not members of the group.")
                # プラットフォームロールを持つユーザーは編集できない
                if not pfrole and any(r in ['PFDEVELOPER', 'PFMASTER'] for r in u.get('roles', [])):
                    raise ValueError(f"This edit cannot be made.")
                # ユーザーのApiKeyを取得
                apikeys = self.get_user_apikeys(None, signin_data, u, include_legacy=True)
                if user['apikey_name'] in apikeys:
                    raise FileExistsError(f"ApiKey name is already exists.")
                apikey = common.random_string(64)
                apikeys[user['apikey_name']] = apikey
                if signin_data['apikey']['gen_jwt']['enabled']:
                    cls = self.signin.__class__
                    claims = cls.gen_jwt_claims.copy() if cls.gen_jwt_claims is not None else dict()
                    valid_day = int(user.get('valid_days', 0)) * 86400
                    claims['exp'] = int(time.time()) + (valid_day if valid_day > 0 else int(claims.get('exp', 3600)))
                    claims['uid'] = u['uid']
                    claims['name'] = u['name']
                    claims['groups'] = u['groups']
                    claims['roles'] = u['roles']
                    claims['email'] = u['email']
                    claims['apikey_name'] = user['apikey_name']
                    apikey = jwt.encode(claims, cls.gen_jwt_privatekey, algorithm=cls.gen_jwt_algorithm)
                    apikeys[user['apikey_name']] = apikey
                self.save_user_apikeys(req, u['uid'], u['name'], apikeys)
                # 互換性維持のため、移行期間はsignin_fileにも同期する
                u['apikeys'] = copy.deepcopy(apikeys)
                if req is not None:
                    req.session['apikeys'] = copy.deepcopy(apikeys)

        if self.logger.level == logging.DEBUG:
            self.logger.debug(f"apikey_add: {self.signin_file}")
        self.signin.signin_file_data = signin_data
        #common.save_yml(self.signin_file, signin_data, nolock=False)
        return apikey

    def apikey_del(self, req:Request, user:Dict[str, Any]):
        """
        サインインファイルのユーザーのApiKeyを削除する

        Args:
            req (Request): リクエストオブジェクト
            user (Dict[str, Any]): ユーザー情報
        """
        # Roleによる権限確認
        pfrole = self.has_role(req, ['PFDEVELOPER', 'PFMASTER'])
        admrole = self.has_role(req, ['USERADMIN'])
        mgrrole = self.has_role(req, ['MANAGER'])
        uid, user_name = user.get('uid'), user.get('name')
        myrole = self.is_my(req, uid, user_name)
        if not pfrole and not admrole and not mgrrole and not myrole:
            raise ValueError(f"User does not have the required role to access this data.")
        signin_data = self.signin.signin_file_data
        if signin_data is None:
            raise ValueError(f'signin_file_data is None. ({self.signin_file})')
        if self.signin_file is None:
            raise ValueError(f"signin_file is None.")
        if 'name' not in user:
            raise ValueError(f"User name is not found.")
        if 'apikey_name' not in user:
            raise ValueError(f"ApiKey name is not found.")
        if len([u for u in signin_data['users'] if u['name'] == user['name']]) <= 0:
            raise ValueError(f"User name is not exists.")
        apikey:str = None
        for u in signin_data['users']:
            if u['name'] == user['name']:
                # 所属グループ以外は編集できない
                if not pfrole and not admrole and not myrole and not self.in_group(req, signin_data, u.get('groups', [])):
                    raise ValueError(f"You cannot edit users who are not members of the group.")
                # プラットフォームロールを持つユーザーは編集できない
                if not pfrole and any(r in ['PFDEVELOPER', 'PFMASTER'] for r in u.get('roles', [])):
                    raise ValueError(f"This edit cannot be made.")
                apikeys = self.get_user_apikeys(req, signin_data, u, include_legacy=True)
                if user['apikey_name'] not in apikeys:
                    continue
                apikey = apikeys[user['apikey_name']]
                del apikeys[user['apikey_name']]
                self.save_user_apikeys(req, u['uid'], u['name'], apikeys)
                # 互換性維持のため、移行期間はsignin_fileにも同期する
                if len(apikeys) <= 0:
                    if 'apikeys' in u:
                        del u['apikeys']
                else:
                    u['apikeys'] = copy.deepcopy(apikeys)
                if req is not None:
                    req.session['apikeys'] = copy.deepcopy(apikeys)
        if apikey is None:
            raise ValueError(f"ApiKey name is not exists.")

        if self.signin_file is None:
            raise ValueError(f"signin_file is None.")
        if self.logger.level == logging.DEBUG:
            self.logger.debug(f"apikey_del: {self.signin_file}")
        self.signin.signin_file_data = signin_data
        #common.save_yml(self.signin_file, signin_data, nolock=False)
        return apikey

    def user_add(self, user:Dict[str, Any], req:Request=None):
        """
        サインインファイルにユーザーを追加する

        Args:
            user (Dict[str, Any]): ユーザー情報
            req (Request, optional): リクエストオブジェクト
        """
        signin_data = self.signin.signin_file_data
        if signin_data is None:
            raise ValueError(f'signin_file_data is None. ({self.signin_file})')
        if self.signin_file is None:
            raise ValueError(f"signin_file is None.")
        if 'uid' not in user or not user['uid']:
            raise ValueError(f"User uid is not found or empty.")
        try:
            user['uid'] = int(user['uid'])
        except:
            raise ValueError(f"User uid is not number.")
        if 'name' not in user or not user['name']:
            raise ValueError(f"User name is not found or empty.")
        if 'hash' not in user or not user['hash']:
            raise ValueError(f"User hash is not found or empty.")
        hash = user['hash']
        if hash!='oauth2' and hash!='saml' and ('password' not in user or not user['password']):
            raise ValueError(f"User password is not found or empty.")
        if 'email' not in user or not user['email']:
            raise ValueError(f"User email is not found or empty.")
        user['groups'] = user.get('groups', []) or []
        if type(user['groups']) is not list:
            user['groups'] = [user.get('groups')]
        user['groups'] = [g for g in list(set(user['groups'])) if g or g.strip()]
        if len(user['groups']) <= 0:
            raise ValueError(f"User groups is not found or empty.")
        for gn in user['groups']:
            if len(self.group_list(gn, ret_hidden=True)) <= 0:
                raise ValueError(f"Group is not found. ({gn})")
        if 'roles' not in user or not user['roles']:
            user['roles'] = ['MEMBER']
        if 'roles' in user and type(user['roles']) is str:
            user['roles'] = [user['roles']]
        if type(user['roles']) is not list:
            raise ValueError(f"User roles is not found or empty.")
        for role_name in user['roles']:
            self.get_role(role_name)
        if len([u for u in signin_data['users'] if u['uid'] == user['uid']]) > 0:
            raise ValueError(f"User uid is already exists.")
        if len([u for u in signin_data['users'] if u['name'] == user['name']]) > 0:
            raise ValueError(f"User name is already exists.")
        if hash not in ['oauth2', 'saml', 'plain', 'md5', 'sha1', 'sha256']:
            raise ValueError(f"User hash is not supported.")
        # Roleによる権限確認
        pfrole = self.has_role(req, ['PFDEVELOPER', 'PFMASTER'])
        admrole = self.has_role(req, ['USERADMIN'])
        mgrrole = self.has_role(req, ['MANAGER'])
        if not pfrole and not admrole and not mgrrole:
            raise ValueError(f"User does not have the required role to access this data.")
        # buildin設定が有効化されているユーザーは追加できない
        if 'buildin' in user and user['buildin']:
            raise ValueError(f"You cannot add a built-in user.")
        # buildin設定が有効化されているグループは設定できない
        if req and 'signin' in req.session:
            my_buildin_user = self.is_buildin_user(req.session.get('signin', {}).get('name', ''))
            my_buildin_group = self.is_buildin_group(req.session.get('signin', {}).get('groups', []))
        else:
            my_buildin_user = False
            my_buildin_group = False
        for gn in user['groups']:
            group = next((g for g in signin_data['groups'] if g['name'] == gn), None)
            if group and 'buildin' in group and group['buildin'] is True \
                and not my_buildin_user and not my_buildin_group:
                raise ValueError(f"You cannot assign a built-in group to a user.")
        # 所属グループ以外は編集できない
        if not pfrole and not admrole and not self.in_group(req, signin_data, user['groups']):
            raise ValueError(f"You cannot add users who are not members of the group.")
        # 上位ロールを持つユーザーは編集できない
        if not pfrole:
            roles = user.get('roles', [])
            if any(r in ['PFDEVELOPER', 'PFMASTER'] for r in roles):
                raise ValueError(f"You cannot make additions that exceed your role's permissions.")
            if not admrole:
                if any(r in ['USERADMIN'] for r in roles):
                    raise ValueError(f"You cannot make additions that exceed your role's permissions.")
                if not mgrrole and any(r in ['MANAGER'] for r in roles):
                    raise ValueError(f"You cannot make additions that exceed your role's permissions.")

        jadge, msg = self.signin.check_password_policy(user['name'], '', user['password'])
        if not jadge:
            raise ValueError(msg)
        if hash != 'plain':
            user['password'] = common.hash_password(user['password'], hash if hash != 'oauth2' and hash != 'saml' else 'sha1')
        else:
            user['password'] = user['password']
        user['home'] = f".users/{user['name']}"
        signin_data['users'].append(user)
        if self.logger.level == logging.DEBUG:
            self.logger.debug(f"user_add: {self.signin_file}")
        # サインインファイルの保存
        self.signin.signin_file_data = signin_data
        common.save_yml(self.signin_file, signin_data, nolock=False)
        # パスワード更新日時の保存
        self.user_data(req, user['uid'], user['name'], 'password', 'last_update', datetime.datetime.now())

    def user_edit(self, user:Dict[str, Any], req:Request=None):
        """
        サインインファイルのユーザー情報を編集する

        Args:
            user (Dict[str, Any]): ユーザー情報
            req (Request, optional): リクエストオブジェクト
        """
        signin_data = self.signin.signin_file_data
        if signin_data is None:
            raise ValueError(f'signin_file_data is None. ({self.signin_file})')
        if self.signin_file is None:
            raise ValueError(f"signin_file is None.")
        if 'uid' not in user or not user['uid']:
            raise ValueError(f"User uid is not found or empty.")
        try:
            user['uid'] = int(user['uid'])
        except:
            raise ValueError(f"User uid is not number.")
        if 'name' not in user or not user['name']:
            raise ValueError(f"User name is not found or empty.")
        if 'hash' not in user or not user['hash']:
            raise ValueError(f"User hash is not found or empty.")
        if 'email' not in user or not user['email']:
            raise ValueError(f"User email is not found or empty.")
        hash = user['hash']
        user['groups'] = user.get('groups', []) or []
        if type(user['groups']) is not list:
            user['groups'] = [user.get('groups')]
        user['groups'] = [g for g in list(set(user['groups'])) if g or g.strip()]
        if len(user['groups']) <= 0:
            raise ValueError(f"User groups is not found or empty.")
        for gn in user['groups']:
            if len(self.group_list(gn, ret_hidden=True)) <= 0:
                raise ValueError(f"Group is not found. ({gn})")
        existing_user = next((u for u in signin_data['users'] if u['uid'] == user['uid']), None)
        if existing_user is None:
            raise ValueError(f"User uid is not found.")
        if 'roles' not in user or not user['roles']:
            user['roles'] = existing_user.get('roles', ['MEMBER'])
            if isinstance(user['roles'], str):
                user['roles'] = [user['roles']]
        elif isinstance(user['roles'], str):
            user['roles'] = [user['roles']]
        if type(user['roles']) is not list:
            raise ValueError(f"User roles is not found or empty.")
        for role_name in user['roles']:
            self.get_role(role_name)
        if len([u for u in signin_data['users'] if u['uid'] == user['uid']]) <= 0:
            raise ValueError(f"User uid is not found.")
        if len([u for u in signin_data['users'] if u['name'] == user['name']]) <= 0:
            raise ValueError(f"User name is not found.")
        if hash not in ['oauth2', 'saml', 'plain', 'md5', 'sha1', 'sha256']:
            raise ValueError(f"User hash is not supported.")
        # Roleによる権限確認
        pfrole = self.has_role(req, ['PFDEVELOPER', 'PFMASTER'])
        admrole = self.has_role(req, ['USERADMIN'])
        mgrrole = self.has_role(req, ['MANAGER'])
        myrole = self.is_my(req, user['uid'], user['name'])
        if not pfrole and not admrole and not mgrrole:
            raise ValueError(f"User does not have the required role to access this data.")
        # buildin設定が有効化されているグループは設定できない
        if req and 'signin' in req.session:
            my_buildin_user = self.is_buildin_user(req.session.get('signin', {}).get('name', ''))
            my_buildin_group = self.is_buildin_group(req.session.get('signin', {}).get('groups', []))
        else:
            my_buildin_user = False
            my_buildin_group = False
        for gn in user['groups']:
            group = next((g for g in signin_data['groups'] if g['name'] == gn), None)
            if group and 'buildin' in group and group['buildin'] is True \
                and not my_buildin_user and not my_buildin_group:
                raise ValueError(f"You cannot assign a built-in group to a user.")
        # 上位ロールを持つユーザーに編集できない
        if not pfrole:
            roles = user.get('roles', [])
            if any(r in ['PFDEVELOPER', 'PFMASTER'] for r in roles):
                raise ValueError(f"You cannot make edits that exceed your role's permissions.")
            if not admrole:
                if any(r in ['USERADMIN'] for r in roles):
                    raise ValueError(f"You cannot make edits that exceed your role's permissions.")
                if not mgrrole and any(r in ['MANAGER'] for r in roles):
                    raise ValueError(f"You cannot make edits that exceed your role's permissions.")

        for u in signin_data['users']:
            if u['uid'] == user['uid']:
                if 'buildin' in u and u['buildin'] \
                    and not my_buildin_user and not my_buildin_group:
                    raise ValueError(f"You cannot edit a built-in user.")
                # 所属グループ以外は編集できない
                if not pfrole and not admrole and not myrole and not self.in_group(req, signin_data, u.get('groups', [])):
                    raise ValueError(f"You cannot edit users who are not members of the group.")
                # 上位ロールを持つユーザーは編集できない
                if not pfrole:
                    roles = u.get('roles', [])
                    if any(r in ['PFDEVELOPER', 'PFMASTER'] for r in roles):
                        raise ValueError(f"You cannot make edits that exceed your role's permissions.")
                    if not admrole:
                        if any(r in ['USERADMIN'] for r in roles):
                            raise ValueError(f"You cannot make edits that exceed your role's permissions.")
                        if not mgrrole and any(r in ['MANAGER'] for r in roles):
                            raise ValueError(f"You cannot make edits that exceed your role's permissions.")
                u['name'] = user['name']
                if 'password' in user and user['password'] is not None and user['password'] != '':
                    jadge, msg = self.signin.check_password_policy(user['name'], u['password'], user['password'])
                    if not jadge:
                        raise ValueError(msg)
                    if hash != 'plain':
                        u['password'] = common.hash_password(user['password'], hash if hash != 'oauth2' and hash != 'saml' else 'sha1')
                    else:
                        u['password'] = user['password']
                    # パスワード更新日時の保存
                    self.user_data(req, user['uid'], user['name'], 'password', 'last_update', datetime.datetime.now())
                u['hash'] = user['hash']
                u['groups'] = user['groups']
                u['email'] = user['email']
                u['roles'] = user['roles']
        if self.logger.level == logging.DEBUG:
            self.logger.debug(f"user_edit: {self.signin_file}")
        # サインインファイルの保存
        self.signin.signin_file_data = signin_data
        common.save_yml(self.signin_file, signin_data, nolock=False)

    def user_del(self, uid:int, req:Request=None, my_buildin_user:bool=False, my_buildin_group:bool=False):
        """
        サインインファイルからユーザーを削除する

        Args:
            uid (int): ユーザーID
            req (Request, optional): リクエストオブジェクト
            my_buildin_user (bool, optional): 自身がビルトインユーザーかどうか
            my_buildin_group (bool, optional): 自身がビルトイングループかどうか
        """
        signin_data = self.signin.signin_file_data
        if signin_data is None:
            raise ValueError(f'signin_file_data is None. ({self.signin_file})')
        if self.signin_file is None:
            raise ValueError(f"signin_file is None.")
        try:
            uid = int(uid)
        except:
            raise ValueError(f"User uid is not number. ({uid})")
        # Roleによる権限確認
        pfrole = self.has_role(req, ['PFDEVELOPER', 'PFMASTER'])
        admrole = self.has_role(req, ['USERADMIN'])
        mgrrole = self.has_role(req, ['MANAGER'])
        if not pfrole and not admrole and not mgrrole:
            raise ValueError(f"User does not have the required role to access this data.")

        # ユーザーがbuildin設定されていないことをチェック
        users = []
        for u in signin_data['users']:
            if u['uid'] == uid:
                if 'buildin' in u and u['buildin']:
                    raise ValueError(f"This user is a built-in user.")
                # 所属グループ以外は編集できない
                if not pfrole and not admrole and not self.in_group(req, signin_data, u.get('groups', [])):
                    raise ValueError(f"You cannot edit users who are not members of the group.")
                # 上位ロールを持つユーザーは削除できない
                if not pfrole:
                    roles = u.get('roles', [])
                    if any(r in ['PFDEVELOPER', 'PFMASTER'] for r in roles):
                        raise ValueError(f"You cannot make deletions that exceed your role's permissions.")
                    if not admrole:
                        if any(r in ['USERADMIN'] for r in roles):
                            raise ValueError(f"You cannot make deletions that exceed your role's permissions.")
                        if not mgrrole and any(r in ['MANAGER'] for r in roles):
                            raise ValueError(f"You cannot make deletions that exceed your role's permissions.")
            else:
                users.append(u)
        # ユーザーの削除
        if len(users) == len(signin_data['users']):
            raise ValueError(f"User uid is not found. ({uid})")
        signin_data['users'] = users
        if self.logger.level == logging.DEBUG:
            self.logger.debug(f"user_del: {self.signin_file}")
        self.signin.signin_file_data = signin_data
        common.save_yml(self.signin_file, signin_data, nolock=False)

    def session_list(self) -> List[Dict[str, Any]]:
        """
        Redisに保存されているセッション情報一覧を取得する

        Returns:
            List[Dict[str, Any]]: セッション情報の一覧
        """
        try:
            # セッションキーのプレフィックス
            session_prefix = f"{self.ver.__appid__}:{self.svname}:session."
            # すべてのセッションキーを取得
            session_keys = self.redis_cli.keys(f"{session_prefix}*")
            sessions = []
            for key in session_keys:
                try:
                    # セッション情報を取得
                    value = self.redis_cli.get(key)
                    value = value.decode() if isinstance(value, bytes) else value
                    key = key.decode() if isinstance(key, bytes) else key
                    session_data = json.loads(value) if value else None
                    if session_data:
                        session_id = key.replace(session_prefix, "")
                        signin = session_data.get('signin', {})
                        meta = session_data.get('__metadata__', {})
                        last_access = meta.get('last_access', 0)
                        last = time.strftime('%Y/%m/%d %H:%M:%S', time.localtime(last_access))
                        remaining = (int(last_access) + int(meta.get('lifetime', 0))) - int(time.time())
                        sessions.append({
                            'session_id': session_id,
                            'uid': signin.get('uid', '-'),
                            'name': signin.get('name', '-'),
                            'groups': signin.get('groups', []),
                            'email': signin.get('email', '-'),
                            'last': last,
                            'remaining': remaining,
                            'clmsg_id': signin.get('clmsg_id', '-'),
                        })
                except Exception as e:
                    if self.logger.level == logging.DEBUG:
                        self.logger.debug(f"Failed to get session data for {key}: {e}")
                    continue
            if self.logger.level == logging.DEBUG:
                self.logger.debug(f"session_list: found {len(sessions)} sessions")
            return sessions
        except Exception as e:
            raise ValueError(f"Failed to get session list from Redis: {e}")

    def is_buildin_group(self, groups:List[str]) -> bool:
        """
        指定されたグループリストにビルトイングループが含まれているかどうかを判定する

        Args:
            groups (List[str]): グループ名のリスト

        Returns:
            bool: ビルトイングループが含まれている場合はTrue、それ以外はFalse
        """
        signin_data = self.signin.signin_file_data
        if signin_data is None:
            raise ValueError(f'signin_file_data is None. ({self.signin_file})')
        for g in signin_data['groups']:
            if g['name'] in groups and 'buildin' in g and g['buildin'] is True:
                return True
        return False

    def group_list(self, name:str=None, ret_hidden:bool=False) -> List[Dict[str, Any]]:
        """
        サインインファイルのグループ一覧を取得する

        Args:
            name (str, optional): グループ名. Defaults to None.
            ret_hidden (bool, optional): hidden設定が有効化されているグループを返すかどうか. Defaults to False.

        Returns:
            List[Dict[str, Any]]: グループ一覧
        """
        signin_data = self.signin.signin_file_data
        if signin_data is None:
            raise ValueError(f'signin_file_data is None. ({self.signin_file})')
        if name is None or name == '':
            ret = copy.deepcopy(signin_data['groups'])
            if not ret_hidden:
                ret = [g for g in ret if 'hidden' not in g or g['hidden'] is False]
            return ret
        for g in copy.deepcopy(signin_data['groups']):
            if g['name'] == name:
                return [g]
        return []

    def group_add(self, group:Dict[str, Any], my_buildin_user:bool=False, my_buildin_group:bool=False):
        """
        サインインファイルにグループを追加する

        Args:
            group (Dict[str, Any]): グループ情報
            my_buildin_user (bool, optional): 自身がビルトインユーザーかどうか. Defaults to False.
            my_buildin_group (bool, optional): 自身がビルトイングループかどうか. Defaults to False.
        """
        signin_data = self.signin.signin_file_data
        if signin_data is None:
            raise ValueError(f'signin_file_data is None. ({self.signin_file})')
        if self.signin_file is None:
            raise ValueError(f"signin_file is None.")
        if 'gid' not in group or not group['gid']:
            raise ValueError(f"Group gid is not found.")
        if 'name' not in group or not group['name']:
            raise ValueError(f"Group name is not found.")
        if 'parent' in group and (group['parent'] is None or group['parent'] == ''):
            del group['parent']
        elif 'parent' in group and group['parent'] not in [g['name'] for g in signin_data['groups']]:
            raise ValueError(f"Group parent is not found.")
        if 'parent' in group and group['parent'] == group['name']:
            raise ValueError(f"Group parent is same as group name.")
        if len([g for g in signin_data['groups'] if g['gid'] == group['gid']]) > 0:
            raise ValueError(f"Group gid is already exists.")
        if len([g for g in signin_data['groups'] if g['name'] == group['name']]) > 0:
            raise ValueError(f"Group name is already exists.")
        # buildin設定が有効化されているグループを親に設定できない
        add_buildin_subgroup = False
        if 'parent' in group and group['parent'] is not None:
            for g in signin_data['groups']:
                if 'buildin' in g and g['buildin'] is True and g['name'] == group['parent']:
                    if my_buildin_user is False and my_buildin_group is False:
                        raise ValueError(f"You cannot set a built-in group as a parent group.")
                    add_buildin_subgroup = True
        # buildin設定が有効化されているグループは追加できない
        if 'buildin' in group:
            if group['buildin']:
                raise ValueError(f"You cannot add a built-in group.")
            del group['buildin']
        # readonly設定はFalseで保存する
        group['readonly'] = False
        # hidden設定はFalseで保存する（但し自身がbuildinグループを親に持つの場合はTrueにする）
        group['hidden'] = add_buildin_subgroup
        group['home'] = f".groups/{group['name']}"
        signin_data['groups'].append(group)
        if self.signin_file is None:
            raise ValueError(f"signin_file is None.")
        # cmdruleへの適用
        for rule in signin_data['cmdrule']['rules']:
            groups_correct = self.signin.__class__.correct_group(signin_data, rule['groups'], signin_data['groups'])
            rule['groups_correct'] = list(set(copy.deepcopy(groups_correct)))
        # pathruleへの適用
        for rule in signin_data['pathrule']['rules']:
            groups_correct = self.signin.__class__.correct_group(signin_data, rule['groups'], signin_data['groups'])
            rule['groups_correct'] = list(set(copy.deepcopy(groups_correct)))
        if self.logger.level == logging.DEBUG:
            self.logger.debug(f"group_add: {self.signin_file}")
        self.signin.signin_file_data = signin_data
        common.save_yml(self.signin_file, signin_data, nolock=False)

    def group_edit(self, group:Dict[str, Any], my_buildin_user:bool=False, my_buildin_group:bool=False):
        """
        サインインファイルのグループ情報を編集する

        Args:
            group (Dict[str, Any]): グループ情報
        Args:
            my_buildin_user (bool, optional): 自身がビルトインユーザーかどうか. Defaults to False.
            my_buildin_group (bool, optional): 自身がビルトイングループかどうか. Defaults to False.

        """
        signin_data = self.signin.signin_file_data
        if signin_data is None:
            raise ValueError(f'signin_file_data is None. ({self.signin_file})')
        if self.signin_file is None:
            raise ValueError(f"signin_file is None.")
        if 'gid' not in group:
            raise ValueError(f"Group gid is not found.")
        if 'name' not in group:
            raise ValueError(f"Group name is not found.")
        if 'parent' in group and (group['parent'] is None or group['parent'] == ''):
            del group['parent']
        elif 'parent' in group and group['parent'] not in [g['name'] for g in signin_data['groups']]:
            raise ValueError(f"Group parent is not found.")
        if 'parent' in group and group['parent'] == group['name']:
            raise ValueError(f"Group parent is same as group name.")
        if len([g for g in signin_data['groups'] if str(g['gid']) == str(group['gid'])]) <= 0:
            raise ValueError(f"Group gid is not found.")
        if len([g for g in signin_data['groups'] if g['name'] == group['name']]) <= 0:
            raise ValueError(f"Group name is not found.")
        # buildin設定が有効化されているグループを親に設定できない
        if 'parent' in group and group['parent'] is not None:
            for g in signin_data['groups']:
                if 'buildin' in g and g['buildin'] is True and g['name'] == group['parent']:
                    if my_buildin_user is False and my_buildin_group is False:
                        raise ValueError(f"You cannot set a built-in group as a parent group.")
        for g in signin_data['groups']:
            if str(g['gid']) == str(group['gid']):
                # buildin設定が有効化されているグループは編集できない
                if 'buildin' in g and g['buildin']:
                    raise ValueError(f"You cannot edit a built-in group.")
                # readonly設定が有効化されているグループは編集できない
                if 'readonly' in g and g['readonly']:
                    raise ValueError(f"You cannot edit a read-only group.")
                # hidden設定が有効化されているグループは編集できない
                if 'hidden' in g and g['hidden'] and my_buildin_user is False and my_buildin_group is False:
                    raise ValueError(f"You cannot edit a hidden group.")
                g['name'] = group['name']
                g['startpage'] = group['startpage'] if 'startpage' in group else None
                g['parent'] = group['parent'] if 'parent' in group else None
                if not g['parent']:
                    del g['parent']
                if 'buildin' in group and not group['buildin']:
                    del group['buildin']
        if self.signin_file is None:
            raise ValueError(f"signin_file is None.")
        # cmdruleへの適用
        for rule in signin_data['cmdrule']['rules']:
            groups_correct = self.signin.__class__.correct_group(signin_data, rule['groups'], signin_data['groups'])
            rule['groups_correct'] = list(set(copy.deepcopy(groups_correct)))
        # pathruleへの適用
        for rule in signin_data['pathrule']['rules']:
            groups_correct = self.signin.__class__.correct_group(signin_data, rule['groups'], signin_data['groups'])
            rule['groups_correct'] = list(set(copy.deepcopy(groups_correct)))
        if self.logger.level == logging.DEBUG:
            self.logger.debug(f"group_edit: {self.signin_file}")
        self.signin.signin_file_data = signin_data
        common.save_yml(self.signin_file, signin_data, nolock=False)

    def group_del(self, gid:str, my_buildin_user:bool=False, my_buildin_group:bool=False):
        """
        サインインファイルからグループを削除する

        Args:
            gid (str): グループID
            my_buildin_user (bool): ビルドインユーザーかどうか
            my_buildin_group (bool): ビルドイングループかどうか
        """
        signin_data = self.signin.signin_file_data
        if signin_data is None:
            raise ValueError(f'signin_file_data is None. ({self.signin_file})')
        if self.signin_file is None:
            raise ValueError(f"signin_file is None.")
        # グループがユーザーに使用されているかチェック
        user_group_ids = []
        for user in signin_data['users']:
            for group in user['groups']:
                user_group_ids += [g['gid'] for g in signin_data['groups'] if g['name'] == group]
        if gid in user_group_ids:
            raise ValueError(f"Group gid({gid}) is used by user.")
        # グループが親グループに使用されているかチェック
        parent_group_ids = []
        for group in signin_data['groups']:
            if 'parent' in group:
                parent_group_ids += [g['gid'] for g in signin_data['groups'] if g['name'] == group['parent']]
        if gid in parent_group_ids:
            raise ValueError(f"Group gid({gid}) is used by parent group.")
        # グループがcmdruleグループに使用されているかチェック
        cmdrule_group_ids = []
        for rule in signin_data['cmdrule']['rules']:
            for group in rule['groups']:
                cmdrule_group_ids += [g['gid'] for g in signin_data['groups'] if g['name'] == group]
        if gid in cmdrule_group_ids:
            raise ValueError(f"Group gid({gid}) is used by cmdrule group.")
        # グループがpathruleグループに使用されているかチェック
        pathrule_group_ids = []
        for rule in signin_data['pathrule']['rules']:
            for group in rule['groups']:
                pathrule_group_ids += [g['gid'] for g in signin_data['groups'] if g['name'] == group]
        if gid in pathrule_group_ids:
            raise ValueError(f"Group gid({gid}) is used by pathrule group.")
        # グループの各設定が有効でないことをチェック
        for g in signin_data['groups']:
            if g['gid'] == gid:
                # グループがbuildin設定がされていないことをチェック
                if 'buildin' in g and g['buildin']:
                    raise ValueError(f"This group is a built-in group.")
                # readonly設定が有効化されているグループは削除できない
                if 'readonly' in g and g['readonly']:
                    raise ValueError(f"This group is a read-only group.")
                # hidden設定が有効化されているグループは削除できない
                if 'hidden' in g and g['hidden'] and my_buildin_user is False and my_buildin_group is False:
                    raise ValueError(f"This group is a hidden group.")

        # グループ削除
        groups = [g for g in signin_data['groups'] if g['gid'] != gid]
        if len(groups) == len(signin_data['groups']):
            raise ValueError(f"Group gid({gid}) is not found.")
        signin_data['groups'] = groups
        # cmdruleへの適用
        for rule in signin_data['cmdrule']['rules']:
            groups_correct = self.signin.__class__.correct_group(signin_data, rule['groups'], signin_data['groups'])
            rule['groups_correct'] = list(set(copy.deepcopy(groups_correct)))
        # pathruleへの適用
        for rule in signin_data['pathrule']['rules']:
            groups_correct = self.signin.__class__.correct_group(signin_data, rule['groups'], signin_data['groups'])
            rule['groups_correct'] = list(set(copy.deepcopy(groups_correct)))
        if self.logger.level == logging.DEBUG:
            self.logger.debug(f"group_del: {self.signin_file}")
        self.signin.signin_file_data = signin_data
        common.save_yml(self.signin_file, signin_data, nolock=False)

    def user_data_hash(self, uid:str, user_name:str) -> int:
        """
        ユーザーデータのハッシュ値を取得する

        Args:
            uid (str): ユーザーID
            user_name (str): ユーザー名

        Returns:
            int: ハッシュ値
        """
        user_path = self.users_path / f"user-{uid}_{user_name}.json"
        return user_path.stat().st_mtime_ns if user_path.is_file() else 0

    def can_edit_user(self, req:Request, uid:str, user_name:str) -> bool:
        """
        指定されたユーザーを編集できるかどうかを判定する

        Args:
            req (Request): リクエスト
            uid (str): ユーザーID
            user_name (str): ユーザー名

        Returns:
            bool: 編集可能であればTrue、そうでなければFalse
        """
        # Roleによる権限確認
        pfrole = self.has_role(req, ['PFDEVELOPER', 'PFMASTER'])
        admrole = self.has_role(req, ['USERADMIN'])
        mgrrole = self.has_role(req, ['MANAGER'])
        myrole = self.is_my(req, uid, user_name)
        if not pfrole and not admrole and not mgrrole and not myrole:
            return False
        # 所属グループ以外は編集できない
        signin_data = self.signin.signin_file_data
        users = [u for u in signin_data['users'] if u['name'] == user_name]
        user = copy.deepcopy(users[0]) if users else dict()
        if req is not None and not users and not myrole:
            return False
        if not pfrole and not admrole and not myrole and not self.in_group(req, signin_data, user.get('groups', [])):
            return False
        # 上位ロールを持つユーザーに編集できない
        if not pfrole:
            roles = user.get('roles', [])
            if any(r in ['PFDEVELOPER', 'PFMASTER'] for r in roles):
                return False
            if not admrole:
                if any(r in ['USERADMIN'] for r in roles):
                    return False
                if not mgrrole and any(r in ['MANAGER'] for r in roles):
                    return False
        return True

    def user_data(self, req:Request, uid:str, user_name:str, categoly:str, key:str=None, val:Any=None, delkey:bool=False) -> Any:
        """
        ユーザーデータを取得または設定する

        Args:
            req (Request): リクエスト
            uid (str): ユーザーID
            user_name (str): ユーザー名
            categoly (str): カテゴリ
            key (str, optional): キー. Defaults to None.
            val (Any, optional): 値. Defaults to None.
            delkey (bool, optional): キー削除. Defaults to False.

        Returns:
            Any: 値 or カテゴリのデータ
        """
        # Roleによる権限確認
        pfrole = self.has_role(req, ['PFDEVELOPER', 'PFMASTER'])
        admrole = self.has_role(req, ['USERADMIN'])
        mgrrole = self.has_role(req, ['MANAGER'])
        myrole = self.is_my(req, uid, user_name)
        if not pfrole and not admrole and not mgrrole and not myrole:
            raise ValueError(f"User does not have the required role to access this data.")

        user_path = self.users_path / f"user-{uid}_{user_name}.json"
        # 常にファイルから読み直す。
        if user_path.is_file():
            user_data = common.loaduser(user_path)
        else:
            user_data = dict()
        if categoly not in user_data:
            user_data[categoly] = dict()

        # 所属グループ以外は編集できない
        signin_data = self.signin.signin_file_data
        users = [u for u in signin_data['users'] if u['name'] == user_name]
        user = copy.deepcopy(users[0]) if users else dict()
        if req is not None and not users and not myrole:
            raise ValueError(f"User not found.")
        if not pfrole and not admrole and not myrole and not self.in_group(req, signin_data, user.get('groups', [])):
            raise ValueError(f"You cannot edit users who are not members of the group.")
        # 上位ロールを持つユーザーに編集できない
        if not pfrole:
            roles = user.get('roles', [])
            if any(r in ['PFDEVELOPER', 'PFMASTER'] for r in roles):
                raise ValueError(f"You cannot make edits that exceed your role's permissions.")
            if not admrole:
                if any(r in ['USERADMIN'] for r in roles):
                    raise ValueError(f"You cannot make edits that exceed your role's permissions.")
                if not mgrrole and any(r in ['MANAGER'] for r in roles):
                    raise ValueError(f"You cannot make edits that exceed your role's permissions.")

        # キー削除の場合
        if delkey:
            if key is not None and key in user_data[categoly]:
                del user_data[categoly][key]
                common.saveuser(user_data, user_path)
            return None
        # キーが指定されていない場合はカテゴリのデータを返す
        if key is None:
            return user_data[categoly] if categoly in user_data else None
        # キーが指定されている場合は値を設定または取得する
        if val is None:
            return user_data[categoly][key] if key in user_data[categoly] else None
        if isinstance(val, datetime.datetime):
            val = datetime.datetime.isoformat(val, timespec='seconds')

        user_data[categoly][key] = val
        common.saveuser(user_data, user_path)
        return val

    def start(self, allow_host:str="0.0.0.0", listen_port:int=8081, ssl_listen_port:int=8443,
              ssl_cert:Path=None, ssl_key:Path=None, ssl_keypass:str=None, ssl_ca_certs:Path=None,
              session_domain:str=None, session_path:str='/', session_secure:bool=False, session_timeout:int=900, outputs_key:List[str]=[],
              gunicorn_workers:int=-1, gunicorn_timeout:int=30,
              x_content_type_options:bool=False, x_frame_options:bool=False, strict_transport_security:bool=False,
              cache_control_max_age:int=3600):
        """
        Webサーバを起動する

        Args:
            allow_host (str, optional): 許可ホスト. Defaults to "
            listen_port (int, optional): リスンポート. Defaults to 8081.
            ssl_listen_port (int, optional): SSLリスンポート. Defaults to 8443.
            ssl_cert (Path, optional): SSL証明書ファイル. Defaults to None.
            ssl_key (Path, optional): SSL秘密鍵ファイル. Defaults to None.
            ssl_keypass (str, optional): SSL秘密鍵パスワード. Defaults to None.
            ssl_ca_certs (Path, optional): SSL CA証明書ファイル. Defaults to None.
            session_domain (str, optional): セッションドメイン. Defaults to None.
            session_path (str, optional): セッションパス. Defaults to '/'.
            session_secure (bool, optional): セッションセキュア. Defaults to False.
            session_timeout (int, optional): セッションタイムアウト. Defaults to 900.
            outputs_key (list, optional): 出力キー. Defaults to [].
            gunicorn_workers (int, optional): Gunicornワーカー数. Defaults to -1.
            gunicorn_timeout (int, optional): Gunicornタイムアウト. Defaults to 30.
            x_content_type_options (bool, optional): X-Content-Type-Options ヘッダーを有効にするか. Defaults to False.
            x_frame_options (bool, optional): X-Frame-Options ヘッダーを有効にするか. Defaults to False.
            strict_transport_security (bool, optional): Strict-Transport-Security ヘッダーを有効にするか. Defaults to False.
            cache_control_max_age (int, optional): Cache-Control ヘッダーの max-age. Defaults to 3600.
        """
        self.allow_host = allow_host
        self.listen_port = listen_port
        self.ssl_listen_port = ssl_listen_port
        self.ssl_cert = ssl_cert
        self.ssl_key = ssl_key
        self.ssl_keypass = ssl_keypass
        self.ssl_ca_certs = ssl_ca_certs
        self.outputs_key = outputs_key
        self.session_domain = session_domain
        self.session_path = session_path
        self.session_secure = session_secure
        self.session_timeout = session_timeout
        self.gunicorn_workers = gunicorn_workers
        self.gunicorn_timeout = gunicorn_timeout
        self.x_content_type_options = x_content_type_options
        self.x_frame_options = x_frame_options
        self.strict_transport_security = strict_transport_security
        self.cache_control_max_age = cache_control_max_age
        if self.logger.level == logging.DEBUG:
            self.logger.debug(f"web start parameter: allow_host={self.allow_host}")
            self.logger.debug(f"web start parameter: listen_port={self.listen_port}")
            self.logger.debug(f"web start parameter: ssl_listen_port={self.ssl_listen_port}")
            self.logger.debug(f"web start parameter: ssl_cert={self.ssl_cert} -> {self.ssl_cert.absolute() if self.ssl_cert is not None else None}")
            self.logger.debug(f"web start parameter: ssl_key={self.ssl_key} -> {self.ssl_key.absolute() if self.ssl_key is not None else None}")
            self.logger.debug(f"web start parameter: ssl_keypass={self.ssl_keypass}")
            self.logger.debug(f"web start parameter: ssl_ca_certs={self.ssl_ca_certs} -> {self.ssl_ca_certs.absolute() if self.ssl_ca_certs is not None else None}")
            self.logger.debug(f"web start parameter: outputs_key={self.outputs_key}")
            self.logger.debug(f"web start parameter: session_domain={self.session_domain}")
            self.logger.debug(f"web start parameter: session_path={self.session_path}")
            self.logger.debug(f"web start parameter: session_secure={self.session_secure}")
            self.logger.debug(f"web start parameter: session_timeout={self.session_timeout}")
            self.logger.debug(f"web start parameter: gunicorn_workers={self.gunicorn_workers}")
            self.logger.debug(f"web start parameter: gunicorn_timeout={self.gunicorn_timeout}")
            self.logger.debug(f"web start parameter: x_content_type_options={self.x_content_type_options}")
            self.logger.debug(f"web start parameter: x_frame_options={self.x_frame_options}")
            self.logger.debug(f"web start parameter: strict_transport_security={self.strict_transport_security}")
            self.logger.debug(f"web start parameter: cache_control_max_age={self.cache_control_max_age}")

        # Redis接続テスト（serverモードと同様に行う）
        if not self.redis_cli.check_server(find_svname=False, retry_count=self.retry_count, retry_interval=self.retry_interval, outstatus=True):
            raise Exception(f"Failed to connect to Redis server: {self.redis_host}:{self.redis_port}")

        # 非同期Redisクライアント用の接続プール設定（タイムアウト明示化）
        from redis.asyncio.connection import ConnectionPool
        pool = ConnectionPool(host=self.redis_host, port=self.redis_port, password=self.redis_password, 
                             protocol=2, socket_connect_timeout=self.timeout, socket_keepalive=True)
        session_redis = Redis(connection_pool=pool)
        @asynccontextmanager
        async def _lifespan(_app: FastAPI):
            try:
                yield
            finally:
                await session_redis.aclose()
        app = FastAPI(lifespan=_lifespan)

        @app.middleware("http")
        async def set_context_cookie(req:Request, call_next):
            res:Response = await call_next(req)
            res.set_cookie("context_path", self.session_path, path=self.session_path, domain=self.session_domain)
            return res

        @app.middleware("http")
        async def set_secure_headers(req:Request, call_next):
            res:Response = await call_next(req)
            res.headers["Access-Control-Allow-Origin"] = "*"
            if self.x_content_type_options:
                res.headers["X-Content-Type-Options"] = "nosniff"
            if self.x_frame_options:
                res.headers["X-Frame-Options"] = "SAMEORIGIN"
            if self.strict_transport_security:
                res.headers["Strict-Transport-Security"] = "max-age=15768000"
            return res

        session_store = MergeRedisStore(connection=session_redis, prefix=f"{self.ver.__appid__}:{self.svname}:session.")
        mwparam = dict(store=session_store, cookie_path=self.session_path,
                       lifetime=self.session_timeout, rolling=True, cookie_same_site="lax")
        if self.session_domain is not None:
            mwparam['cookie_domain'] = self.session_domain
        if self.session_secure:
            mwparam['cookie_https_only'] = True # セッションハイジャック対策
        app.add_middleware(SessionAutoloadMiddleware)
        app.add_middleware(SessionMiddleware, **mwparam)

        @app.middleware("http")
        async def remove_session_cookie_on_assets(req:Request, call_next):
            res:Response = await call_next(req)
            path = req.url.path if req.url is not None else ''
            is_assets = path.startswith('/assets/') or path.startswith('/signin/assets/')
            val_cache = str(res.headers.get('cache-control')).lower()
            is_cache = 'cache-control' in res.headers and val_cache.startswith('private')
            if is_assets or is_cache:
                set_cookies = res.headers.getlist('set-cookie')
                if set_cookies:
                    del res.headers['set-cookie']
            return res

        self.init_webfeatures(app)

        if self.gui_mode:
            def _open_browser():
                time.sleep(1) # サーバーが起動するまで少し待つ
                ssl = self.ssl_cert is not None and self.ssl_key is not None
                schema = "https" if ssl else "http"
                browser_port = self.ssl_listen_port if ssl else self.listen_port
                webbrowser.open(f'{schema}://localhost:{browser_port}/gui')
            bth = threading.Thread(target=_open_browser, daemon=True)
            bth.start()
        self.is_running = True
        th = None
        th_ssl = None
        if self.ssl_cert is not None and self.ssl_key is not None:
            https_config = Config(app=app, host=self.allow_host, port=self.ssl_listen_port,
                                  ssl_certfile=self.ssl_cert, ssl_keyfile=self.ssl_key,
                                  ssl_keyfile_password=self.ssl_keypass, ssl_ca_certs=self.ssl_ca_certs)
            th_ssl = ThreadedASGI(app, self.logger, config=https_config,
                                  gunicorn_config=dict(workers=self.gunicorn_workers, timeout=self.gunicorn_timeout))
            th_ssl.start()
        else:
            http_config = Config(app=app, host=self.allow_host, port=self.listen_port)
            th = ThreadedASGI(app, self.logger, config=http_config,
                              gunicorn_config=dict(workers=self.gunicorn_workers, timeout=self.gunicorn_timeout))
            th.start()
        try:
            def _w(f):
                f.write(str(os.getpid()))
            pid_path = self.data / "web.pid"
            common.save_file(pid_path, _w, nolock=False)
            while self.is_running:
                gevent.sleep(1)
            if th is not None:
                th.stop()
            if th_ssl is not None:
                th_ssl.stop()
        except KeyboardInterrupt:
            if th is not None:
                th.stop()
            if th_ssl is not None:
                th_ssl.stop()

    def stop(self):
        """
        Webサーバを停止する
        """
        try:
            def _r(f):
                pid = f.read()
                if pid != "":
                    if platform.system() == "Windows":
                        os.system(f"taskkill /F /PID {pid}")
                    else:
                        os.kill(int(pid), signal.SIGKILL)
                    self.logger.info(f"Stop web.")
                else:
                    self.logger.warning(f"pid is empty.")
            pid_path = self.data / "web.pid"
            common.load_file(pid_path, _r, nolock=True)
            pid_path.unlink(missing_ok=True)
        except:
            traceback.print_exc()
        finally:
            self.logger.info(f"Exit web.")

class ThreadedASGI:
    def __init__(self, app:FastAPI, logger:logging.Logger, config:Config, gunicorn_config:Dict[str, Any]=None, force_single:bool=False):
        self.app = app
        self.logger = logger
        self.config = config
        self.gunicorn_config = gunicorn_config
        # windows環境下ではシングルプロセスで動作させる
        self.force_single = True if platform.system() == "Windows" else force_single
        # loggerの設定
        common.reset_logger("uvicorn")
        common.reset_logger("uvicorn.error")
        common.reset_logger("uvicorn.access")
        #common.reset_logger("gunicorn.error")
        #common.reset_logger("gunicorn.access")
        if self.force_single:
            config.ws = "wsproto"
            config.ws_ping_interval = None
            config.ws_ping_timeout = None
            self.server = uvicorn.Server(config)
            self.thread = RaiseThread(daemon=True, target=self.server.run)
        else:
            from gunicorn.app.wsgiapp import WSGIApplication
            class App(WSGIApplication):
                def __init__(self, app, options):
                    self.options = options
                    self.application = app
                    self.started = True
                    super().__init__()
                def load_config(self):
                    config = {k: v for k, v in self.options.items() if k in self.cfg.settings and v is not None}
                    for key, value in config.items():
                        self.cfg.set(key.lower(), str(value))
                def load(self):
                    return self.application
            opt = dict(bind=f"{config.host}:{config.port}",
                       worker_class="cmdbox.app.web.ASGIWorker",
                       access_log_format='[%(t)s] %(p)s %(l)s %(h)s "%(r)s" %(s)s',
                       loglevel=logging.getLevelName(self.logger.level),
                       keyfile=config.ssl_keyfile, certfile=config.ssl_certfile,
                       ca_certs=config.ssl_ca_certs, keyfile_password=config.ssl_keyfile_password,
                       limit_request_line=8190, limit_request_fields=100, limit_request_field_size=8190)

            self.gunicorn_config = self.gunicorn_config or {}
            if 'workers' not in self.gunicorn_config:
                self.gunicorn_config['workers'] = None
            if self.gunicorn_config['workers'] is None or self.gunicorn_config['workers'] <= 0:
                self.gunicorn_config['workers'] = multiprocessing.cpu_count()
            if 'timeout' not in self.gunicorn_config:
                self.gunicorn_config['timeout'] = None
            if self.gunicorn_config['timeout'] is None or self.gunicorn_config['timeout'] <= 0:
                self.gunicorn_config['timeout'] = 30

            opt = {**opt, **self.gunicorn_config}
            self.server = App(app, opt)

    def start(self):
        if self.force_single:
            self.thread.start()
            self.thread.join()
        else:
            self.server.run()

    def stop(self):
        if self.force_single:
            if self.thread.is_alive():
                self.server.should_exit = True
                self.thread.raise_exception()
                while self.thread.is_alive():
                    time.sleep(0.1)
        else:
            self.server.started = False

    def is_alive(self):
        if self.force_single:
            return self.thread.is_alive()
        else:
            return self.server.started

class RaiseThread(threading.Thread):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._run = self.run
        self.run = self.set_id_and_run

    def set_id_and_run(self):
        self.id = threading.get_native_id()
        self._run()

    def get_id(self):
        return self.id

    def raise_exception(self):
        res = ctypes.pythonapi.PyThreadState_SetAsyncExc(
            ctypes.c_long(self.get_id()), 
            ctypes.py_object(SystemExit)
        )
        if res > 1:
            ctypes.pythonapi.PyThreadState_SetAsyncExc(
                ctypes.c_long(self.get_id()), 
                0
            )
            print('Failure in raising exception')

if platform.system() != "Windows":
    from uvicorn.workers import UvicornWorker
    class ASGIWorker(UvicornWorker):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            self.config.ws = "wsproto"
            self.config.ws_ping_interval = None
            self.config.ws_ping_timeout = None
