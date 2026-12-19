from cmdbox.app import common, feature, web
from cmdbox.app.commons import cache, validator
from cmdbox.app.options import Options
from cmdbox.app.auth import signin
from fastapi import Response
from fastmcp import FastMCP
from fastmcp.exceptions import NotFoundError
from fastmcp.tools import FunctionTool
from fastmcp.server.auth.providers.jwt import JWTVerifier
from fastmcp.server.providers import Provider
from fastmcp.server.middleware import Middleware, MiddlewareContext
from pathlib import Path
from typing import Callable, List, Dict, Any, Tuple
import argparse
import glob
import keyword
import logging
import time
import os


class Mcp:
    default_host:str = os.environ.get('REDIS_HOST', 'localhost')
    default_port:int = int(os.environ.get('REDIS_PORT', '6379'))
    default_pass:str = os.environ.get('REDIS_PASSWORD', 'password')
    default_svname:str = os.environ.get('SVNAME', 'server')

    def __init__(self, logger:logging.Logger, data:Path, sign:signin.Signin, appcls=None, ver=None, language:str=None):
        """
        MCP (Multi-Channel Protocol) クラスの初期化

        Args:
            logger (logging.Logger): ロガー
            data (Path): データのパス
            sign (signin.Signin): サインインオブジェクト
            appcls (type, optional): アプリケーションクラス. Defaults to None.
            ver (module, optional): バージョンモジュール. Defaults to None.
            language (str, optional): 言語. Defaults to None.
        """
        self.logger = logger
        self.data = data
        self.appcls = appcls
        self.ver = ver
        self.signin = sign
        self.language = language

    def create_mcpserver(self, logger:logging.Logger, args:argparse.Namespace) -> Any:
        """
        mcpserverを作成します

        Args:
            logger (logging.Logger): ロガー
            args (argparse.Namespace): 引数
            tool_providers (Provider): ツールプロバイダー

        Returns:
            Any: FastMCP
        """
        cls = self.signin.__class__
        publickey_str = cls.verify_jwt_publickey_str if hasattr(cls, 'verify_jwt_publickey_str') else None
        issuer = cls.verify_jwt_issuer if hasattr(cls, 'verify_jwt_issuer') else None
        audience = cls.verify_jwt_audience if hasattr(cls, 'verify_jwt_audience') else None
        if publickey_str is not None and issuer is not None and audience is not None:
            self.logger.info(f"Using JWTVerifier with public key, issuer: {issuer}, audience: {audience}")
            auth = JWTVerifier(
                public_key=publickey_str,
                issuer=issuer,
                audience=audience
            )
            mcp = FastMCP(name=self.ver.__appid__, auth=auth)
        else:
            self.logger.info(f"Using JWTVerifier without public key, issuer, or audience.")
            mcp = FastMCP(name=self.ver.__appid__)
        mcp.add_middleware(self.create_mw_logging(self.logger, args))
        mcp.add_middleware(self.create_mw_reqscope(self.logger, args))
        mcp.add_provider(self.create_tools(logger, args, False, mcp))
        return mcp

    def create_tools(self, logger:logging.Logger, args:argparse.Namespace, extract_callable:bool, mcp:FastMCP) -> Any:
        """
        ツールリストを作成します
        
        Args:
            logger (logging.Logger): ロガー
            args (argparse.Namespace): 引数
            extract_callable (bool): コール可能な関数を抽出するかどうか
            mcp (FastMCP): MCPサーバーのインスタンス

        Returns:
            ToolList: ToolListのリスト
        """
        tool_list = ToolListProvider(logger, self.data, tenant_id=args.tenant_id, mcp=mcp,
                                     appcls=self.appcls, ver=self.ver, language=self.language,
                                     tool_cache_timeout=args.tool_cache_timeout)
        tool_list.extract_callable = extract_callable
        return tool_list

    def create_mw_logging(self, logger:logging.Logger, args:argparse.Namespace) -> Any:
        """
        ログ出力用のミドルウェアを作成します

        Args:
            logger (logging.Logger): ロガー
            args (argparse.Namespace): 引数

        Returns:
            Any: ミドルウェア
        """
        from fastmcp.server.middleware import Middleware, MiddlewareContext
        class LoggingMiddleware(Middleware):
            async def on_message(self, context: MiddlewareContext, call_next):
                if logger.level == logging.DEBUG:
                    logger.debug(f"MCP Processing method=`{context.method}`, source=`{context.source}`, message=`{context.message}`")
                try:
                    result = await call_next(context)
                    if logger.level == logging.DEBUG:
                        logger.debug(f"MCP Complated method=`{context.method}`")
                    return result
                except Exception as e:
                    logger.error(f"MCP Error method=`{context.method}`, source=`{context.source}`, message=`{context.message}`: {e}", exc_info=True)
                    raise e
        return LoggingMiddleware()

    def create_mw_reqscope(self, logger:logging.Logger, args:argparse.Namespace) -> Any:
        """
        認証用のミドルウェアを作成します

        Args:
            logger (logging.Logger): ロガー
            args (argparse.Namespace): 引数
            web (Any): Web関連のオブジェクト

        Returns:
            Any: ミドルウェア
        """
        class ReqScopeMiddleware(Middleware):
            async def on_message(self, context: MiddlewareContext, call_next):
                try:
                    fastmcp_ctx = getattr(context, 'fastmcp_context', None)
                    req = None
                    if fastmcp_ctx is not None:
                        try:
                            req = fastmcp_ctx.request_context.request
                        except Exception:
                            # request_context がまだ用意されていない場合など
                            req = None
                    signin.request_scope.set(dict(req=req, res=Response(), websocket=None, web=web.Web.getInstance()))
                except Exception as e:
                    # ログだけ残して処理は続行する（ミドルウェアで例外が発生すると全体に影響するため）
                    try:
                        logger.debug(f"ReqScopeMiddleware: failed to set request scope: {e}")
                    except Exception:
                        pass
                result = await call_next(context)
                return result
        return ReqScopeMiddleware()


class ToolListProvider(Provider):
    def __init__(self, logger:logging.Logger, data:Path, tenant_id:str,
                 *tools:List, mcp:FastMCP=None, appcls=None, ver=None, language:str=None,
                 tool_cache_timeout:int=600):
        """
        ツールリストを初期化します

        Args:
            logger (logging.Logger): ロガー
            data (Path): データパス
            tenant_id (str): テナントID
            *tools (List): 追加するツールのリスト
            mcp (FastMCP, optional): FastMCP インスタンス. Defaults to None.
            appcls ([type], optional): アプリケーションクラス. Defaults to None.
            ver ([type], optional): バージョン. Defaults to None.
            language (str, optional): 言語. Defaults to None.
            tool_cache_timeout (int, optional): キャッシュの有効期限（秒）. Defaults to 600.
        """
        super().__init__()
        self.tools = []
        self.logger = logger
        self.data = data
        self.tenant_id = tenant_id
        self.extract_callable = False
        self.appcls = appcls
        self.ver = ver
        self.language = language
        self.mcp = mcp
        self.tool_cache_group = dict()
        self.tool_cache_timeout = tool_cache_timeout
        for tool in tools:
            if isinstance(tool, FunctionTool):
                if self.logger.level == logging.DEBUG:
                    self.logger.debug(f"adding tool: {tool.name}")
            else:
                raise TypeError(f"Expected FunctionTool, got {type(tool)}")
            self.tools.append(tool)

    async def _list_tools(self) -> List[Any]:
        """FastMCP provider が現在のツール一覧を取得するためのポイント。"""
        return list(self)

    async def _get_tool(self, name: str, version=None):
        """FastMCP provider が名前でツールを検索するために使用する。"""
        for tool in self:
            if getattr(tool, 'name', None) == name:
                return tool
        raise NotFoundError(f"Tool not found: {name}")

    async def _list_resources(self, uri=None) -> List[Any]:
        """FastMCP provider が現在のリソース一覧を取得するためのポイント。"""
        from fastmcp.resources import TextResource
        options = Options.getInstance()
        resources = []
        for tool in self:
            resourceUri = tool.meta.get('ui', {}).get('resourceUri', {})
            for tag in tool.tags:
                if tag.startswith("mode="):
                    mode = tag.replace("mode=", "")
                elif tag.startswith("cmd="):
                    cmd = tag.replace("cmd=", "")
            feat:feature.Feature = options.get_cmd_feature(mode, cmd)
            mime, html = feat.get_renderer_html(resourceUri)
            if not html: continue
            res = TextResource(uri=resourceUri, name=tool.name, title=tool.title,
                               description=f'Screen displaying the results of running {tool.name}.',
                               tags=tool.tags, text=html, mime_type=mime,
                               meta=dict(ui=dict(resourceUri=resourceUri,
                                          csp=dict(resourceDomains=feat.get_renderer_domains()))))
            if uri and resourceUri != uri:
                continue
            resources.append(res)
        return resources

    async def _get_resource(self, uri, version=None):
        resources = await self._list_resources(uri=uri)
        if resources:
            return resources[0]
        return None

    @property
    def extract_callable(self):
        """
        ツールリストから関数を抽出するかどうかを取得します

        Returns:
            bool: 関数を抽出する場合はTrue、しない場合はFalse
        """
        return self._extract_callable
    
    @extract_callable.setter
    def extract_callable(self, value:bool):
        """
        ツールリストから関数を抽出するかどうかを設定します

        Args:
            value (bool): 関数を抽出する場合はTrue、しない場合はFalse
        """
        if not isinstance(value, bool):
            raise TypeError(f"Expected bool, got {type(value)}")
        self._extract_callable = value

    def append(self, tool):
        """
        ツールを追加します

        Args:
            tool (FunctionTool): 追加するツール
        """
        from fastmcp.tools import FunctionTool
        if isinstance(tool, FunctionTool):
            self.tools.append(tool)
        else:
            raise TypeError(f"Expected FunctionTool, got {type(tool)}")

    def pop(self):
        """
        ツールを取り出します

        Returns:
            FunctionTool: 取り出したツール
        """
        if len(self.tools) == 0:
            raise IndexError("No tools available to pop.")
        return self.tools.pop()

    def __repr__(self):
        """
        ツールリストの文字列表現を返します

        Returns:
            str: ツールリストの文字列表現
        """
        return 'ToolList(' + repr(self.tools) + ')'

    def __str__(self):
        """
        ツールリストの文字列表現を返します

        Returns:
            str: ツールリストの文字列表現
        """
        return str(self.tools)

    def __getitem__(self, key:int):
        """
        ツールリストからツールを取得します

        Args:
            key (int): インデックス
        Returns:
            FunctionTool: 取得したツール
        """
        return self.tools[key]

    def __iter__(self):
        """
        ツールリストをイテレータとして返します

        Returns:
            Iterator[FunctionTool]: ツールリストのイテレータ
        """
        from cmdbox.app.web import Web
        from fastmcp.tools import FunctionTool
        options = Options.getInstance()
        ret_tools = self.tools.copy()
        web = Web.getInstance(self.logger, self.data, self.tenant_id)
        is_japan = common.is_japan(language=web.language)
        data = web.signin.signin_file_data
        if data is None:
            # サインインファイルが読み込まれていない場合は登録済みのリストを返す
            if self.extract_callable:
                # 関数を抽出する場合はツールリストから関数を抽出して返す
                return (tool.fn for tool in ret_tools if callable(tool.fn)).__iter__()
            return ret_tools.__iter__()
        try:
            # ユーザーコマンドの読み込み
            paths = glob.glob(str(Path(web.data) / ".cmds" / f"cmd-*.json"))
            cmd_list = [common.loadopt(path, True) for path in paths]
            # サインインユーザー取得
            scope = signin.get_request_scope()
            req = scope["req"] if scope["req"] is not None else scope["websocket"]
            sign = web.signin._check_signin(req, scope["res"], data, self.logger)
            if sign is not None or "signin" not in req.session or "groups" not in req.session["signin"]:
                self.logger.warning("You do not have permission to execute this command. check="+common.to_str(sign))
                #return ret_tools.__iter__()
                return [].__iter__()
            groups = req.session["signin"]["groups"]
            user_name = req.session["signin"]["name"]
            user_session = req.session["signin"]
            # グループキーごとのキャッシュを初期化
            _cache = cache.MemoryCache()
            if groups:
                gkey = "_".join(sorted(list(set(groups))))
                if gkey not in self.tool_cache_group:
                    self.tool_cache_group[gkey] = _cache
                else:
                    _cache = self.tool_cache_group[gkey]
            # キャッシュにツールリストが存在する場合はそれを返す
            if _cache.exists("tools"):
                ret_tools = _cache.get("tools")
                if self.extract_callable:
                    # 関数を抽出する場合はツールリストから関数を抽出して返す
                    return (tool.fn for tool in ret_tools if callable(tool.fn)).__iter__()
                return ret_tools.__iter__()
            cmd_list = sorted(cmd_list, key=lambda cmd: cmd["title"])
            ret = []
            for cmd in cmd_list:
                # エージェント経由での実行が許可されているかどうかをチェック
                if not options.get_cmd_attr(cmd['mode'], cmd['cmd'], 'use_agent'):
                    continue
                # コマンドに許可されているグループ(allow_groups)にユーザーが属していない場合はスキップ
                allow_groups = [g for g in cmd.get("allow_groups", []) if g]
                if allow_groups and not any(g in allow_groups for g in groups):
                    continue
                # ユーザーコマンドが実行可能かどうかをチェック
                if not signin.Signin._check_cmd(signin_file_data=data, user_groups=groups, mode=cmd['mode'], cmd=cmd['cmd'],
                                           opt=cmd, user_name=user_name, user_session=user_session, logger=self.logger,
                                           appcls=self.appcls, ver=self.ver, language=web.language):
                    continue
                description = cmd.get('description','') or ''
                ret.append(dict(title=cmd.get('title',''), mode=cmd['mode'], cmd=cmd['cmd'],
                                description=description + str(options.get_cmd_attr(cmd['mode'], cmd['cmd'], 'description_ja' if is_japan else 'description_en')),
                                tag=cmd.get('tag','')))
            cmd_list = ret
        except Exception as e:
            # ユーザーコマンドの読み込みに失敗した場合は警告を出して登録済みのリストを返す
            self.logger.warning(f"Error loading user commands: {e}", exc_info=True)
            #if self.extract_callable:
            #    # 関数を抽出する場合はツールリストから関数を抽出して返す
            #    return (tool.fn for tool in ret_tools if callable(tool.fn)).__iter__()
            #return ret_tools.__iter__()
            return [].__iter__()
        _tools_fns = [tool.name for tool in ret_tools]
        # ユーザーコマンドの定義を関数として生成
        for opt in cmd_list:
            func_name = opt.get('title','') or f"{mode}_{cmd}"
            mode, cmd, description = opt.get('mode') or '', opt.get('cmd') or '', opt.get('description') or ''
            # ユーザーコマンドもfeatures.ymlの定義に従って実行許可するかどうか。
            #if not options.get_cmd_attr(mode, cmd, 'use_agent'):
            #    continue
            choices = options.get_cmd_choices(mode, cmd, False, opt, skip_choice_fn=True)
            description += '\n' + str(options.get_cmd_attr(mode, cmd, 'description_ja' if is_japan else 'description_en'))
            # 関数の定義を生成
            if func_name:
                opt_path = self.data / ".cmds" / f"cmd-{func_name}.json"
                params = common.loadopt(opt_path)
            else:
                params = {}
            func_txt = self._create_func_txt(func_name, mode, cmd, is_japan, options, title=opt['title'], params=params)
            if func_txt is None: continue
            if self.logger.level == logging.DEBUG:
                self.logger.debug(f"generating agent tool: {func_name}")
            func_ctx = []
            # 関数を実行してコンテキストに追加
            exec(func_txt,
                dict(time=time,List=List, Path=Path, argparse=argparse, common=common, options=options, logging=logging, signin=signin,
                     appcls=self.appcls, ver=self.ver, language=self.language),
                dict(func_ctx=func_ctx))
            # 関数のスキーマを生成
            input_schema = dict(
                type="object",
                properties={o['opt']: self._to_schema(o, is_japan, params) for o in choices},
                required=[],
            )

            # output_schemaを生成
            output_schema = dict(type="object", properties=dict())
            feat:feature.Feature = options.get_cmd_feature(mode, cmd)
            if feat is not None and isinstance(feat, validator.Validator):
                schema = feat.output_schema()
                if schema is not None:
                    output_schema = schema.model_json_schema()
            renderer_uri = feat.get_renderer_uri()
            func_tool = FunctionTool(fn=func_ctx[0], name=func_name, title=func_name.title(), description=description, 
                                     tags=[f"mode={mode}", f"cmd={cmd}"],
                                     meta=dict(ui=dict(resourceUri=renderer_uri)) if renderer_uri else {},
                                     parameters=input_schema, output_schema=output_schema,)
            if func_name in _tools_fns:
                # 既に同名の関数が存在する場合は差し替え
                self.logger.warning(f"Function {func_name} already exists, replacing.")
                ret_tools = [tool for tool in ret_tools if tool.name != func_name]
            ret_tools.append(func_tool)
        _cache.set("tools", ret_tools, self.tool_cache_timeout)
        if self.extract_callable:
            # 関数を抽出する場合はツールリストから関数を抽出して返す
            return (tool.fn for tool in ret_tools if callable(tool.fn)).__iter__()
        return ret_tools.__iter__()

    def _to_schema(self, o:Dict[str, Any], is_japan:bool, params:Dict[str, Any]={}) -> Dict[str, Any]:
        t, m = o["type"], o["multi"]
        title = o['opt'].title().replace('_', ' ')
        description = o['description_ja'] if is_japan else o['description_en']
        if o['opt'] in params and params[o['opt']]:
            if 'web' in o and o['web']=='mask':
                description += f" (No designation required for masked value)"
            else:
                v = str(params[o['opt']]).replace('\\', '/')
                description += f" (Default: {v})"
        if t == Options.T_BOOL:
            return dict(title=title, type="array", items=dict(type="boolean"), description=description) if m \
                else dict(title=title, type="boolean", description=description)
        if t == Options.T_DATE:
            return dict(title=title, type="array", items=dict(type="string"), description=description) if m \
                else dict(title=title, type="string", description=description)
        if t == Options.T_DATETIME:
            return dict(title=title, type="array", items=dict(type="string"), description=description) if m \
                else dict(title=title, type="string", description=description)
        if t == Options.T_DICT:
            return dict(title=title, type="array", items=dict(additionalProperties=True, type="object"), description=description) if m \
                else dict(title=title, type="object", description=description)
        if t == Options.T_DIR or t == Options.T_FILE:
            return dict(title=title, type="array", items=dict(type="string"), description=description) if m \
                else dict(title=title, type="string", description=description)
        if t == Options.T_FLOAT:
            return dict(title=title, type="array", items=dict(type="number"), description=description) if m \
                else dict(title=title, type="number", description=description)
        if t == Options.T_INT:
            return dict(title=title, type="array", items=dict(type="integer"), description=description) if m \
                else dict(title=title, type="integer", description=description)
        if t == Options.T_STR or t == Options.T_TEXT or t == Options.T_RTEXT or t == Options.T_PASSWD:
            return dict(title=title, type="array", items=dict(type="string"), description=description) if m \
                    else dict(title=title, type="string", description=description)
        if t == Options.T_MLIST:
            return dict(title=title, type="array", items=dict(type="string"), description=description)
        raise ValueError(f"Unknown type: {t} for option {o['opt']}")

    def _escape_docstring(self, text:str) -> str:
        return text.replace('\\', '\\\\').replace('"""', r'\"\"\"')

    def _ds(self, d:str) -> str:
        v = d.replace('\\', '/') if d is not None else None
        return f"'{v}'" if v is not None else 'None'

    def _doc_arg(self, o:Dict[str, Any], is_japan:bool) -> str:
        t, m, d, r = o["type"], o["multi"], o["default"], o["required"]
        ret = ""
        dft = "None"
        if t == Options.T_BOOL:
            ret = "List[bool]" if m else f"bool"
            dft = "[]" if m else f"{d}"
        elif t == Options.T_DATE:
            ret = "List[str]" if m else f"str"
            dft = "[]" if m else self._ds(d)
        elif t == Options.T_DATETIME:
            ret = "List[str]" if m else f"str"
            dft = "[]" if m else self._ds(d)
        elif t == Options.T_DICT:
            ret = "Dict" if m else f"Dict"
            dft = "{}" if m else self._ds(d)
        elif t == Options.T_DIR or t == Options.T_FILE:
            if d is not None: d = str(d).replace('\\', '/')
            ret = "List[str]" if m else f"str"
            dft = "[]" if m else self._ds(d)
        elif t == Options.T_FLOAT:
            ret ="List[float]" if m else f"float"
            dft ="[]" if m else f"{d}"
        elif t == Options.T_INT:
            ret = "List[int]" if m else f"int"
            dft = "[]" if m else f"{d}"
        elif t == Options.T_STR or t == Options.T_TEXT or t == Options.T_RTEXT or t == Options.T_PASSWD:
            ret = "List[str]" if m else f"str"
            dft = "[]" if m else self._ds(d)
        elif t == Options.T_MLIST:
            ret = "List[str]"
            dft = "[]"
        else:
            raise ValueError(f"Unknown type: {t} for option {o['opt']}")
        desc = f'{o["description_ja"] if is_japan else o["description_en"]}'
        return self._escape_docstring(f"        {o['opt']} ({ret}, optional): {desc} Defaults to {dft}")

    def _create_func_txt(self, func_name:str, mode:str, cmd:str, is_japan:bool, options:Options, title:str='', params={}) -> str:
        if not func_name.isidentifier() or keyword.iskeyword(func_name):
            return None
        description = options.get_cmd_attr(mode, cmd, 'description_ja' if is_japan else 'description_en')
        choices = options.get_cmd_choices(mode, cmd, False, {}, skip_choice_fn=True)
        if len(choices) <= 1:
            return None
        for o in choices:
            if isinstance(o, str):
                continue
            if o["opt"] in params:
                o["default"] = params[o["opt"]]
        if "description" in params and params["description"]:
            description += '\n' + params["description"]

        description_escaped = self._escape_docstring(description)

        func_doc_args = "\n".join([self._doc_arg(o, is_japan) for o in choices])
        func_txt  = f"def {func_name}(*args, **kwargs):\n"
        func_txt += f'    """\n'
        func_txt += f'    {func_name} - MCP Tool Function\n'
        func_txt += f'    {description_escaped}\n'
        func_txt += f'\n'
        func_txt += f'    Args:\n'
        func_txt += f'        {func_doc_args}\n'
        func_txt += f'\n'
        func_txt += f'    Returns:\n'
        func_txt += f'        Dict[str, Any]: 実行結果\n'
        func_txt += f'    """\n'
        func_txt += f'    logger = logging.getLogger("mcpsv")\n'
        func_txt += f'    if not options.get_cmd_attr("'+mode+'", "'+cmd+'", "use_agent"):\n'
        func_txt += f'        logger.warning("{func_name} is not allowed to be executed by the system.")\n'
        func_txt += f'        return dict(warn="{func_name} is not allowed to be executed by the system.")\n'
        func_txt +=  '    schema = options.get_cmd_choices("'+mode+'", "'+cmd+'", False, skip_choice_fn=True)\n'
        func_txt +=  '    opt = {o["opt"]: o["default"] for o in schema}\n'
        func_txt += f'    if "{title}":\n'
        func_txt += f'        opt_path = Path(r"{self.data}") / ".cmds" / f"cmd-{title}.json"\n'
        func_txt += f'        opt.update(common.loadopt(opt_path))\n'
        func_txt +=  '    opt_no_override = [o["opt"] for o in schema if o.get("web", None)=="fixed"]\n'
        func_txt +=  '    logger.debug(f"opt_no_override={opt_no_override}")\n'
        func_txt +=  '    opt.update({k:v for k,v in kwargs.items() if k not in opt_no_override})\n'
        func_txt +=  '    logger.debug(f"opt={opt}")\n'
        func_txt += f'    scope = signin.get_request_scope()\n'
        func_txt += f'    if logger.level == logging.DEBUG:\n'
        func_txt +=  '        logger.debug(f"MCP Call scope={scope}")\n'
        func_txt += f'    _web = scope["web"]\n'
        func_txt += f'    opt["mode"] = "{mode}"\n'
        func_txt += f'    opt["cmd"] = "{cmd}"\n'
        func_txt += f'    opt["data"] = Path(r"{self.data}")\n'
        func_txt += f'    opt["format"] = False\n'
        func_txt += f'    opt["output_json"] = None\n'
        func_txt += f'    opt["output_json_append"] = False\n'
        func_txt += f'    opt["debug"] = logger.level == logging.DEBUG\n'
        func_txt += f'    opt["signin_file"] = _web.signin_file\n'
        func_txt += f'    opt["host"] = _web.redis_host\n'
        func_txt += f'    opt["port"] = _web.redis_port\n'
        func_txt += f'    opt["password"] = _web.redis_password\n'
        func_txt += f'    opt["svname"] = _web.svname\n'
        func_txt += f'    opt["client_only"] = _web.client_only\n'
        func_txt += f'    opt["client_data"] = _web.data\n'
        func_txt += f'    signin_data = signin.Signin.load_signin_file(opt.get("signin_file"))\n'
        func_txt += f'    req = scope["req"] if scope["req"] is not None else scope["websocket"]\n'
        func_txt += f'    sign = _web.signin._check_signin(req, scope["res"], signin_data, logger)\n'
        func_txt += f'    if sign is not None or "signin" not in req.session or "groups" not in req.session["signin"]:\n'
        func_txt += f'        logger.warning("The command could not be executed due to an authentication error. check="+common.to_str(sign))\n'
        func_txt += f'        logger.warning("mode={mode}, cmd={cmd}, sign="+common.to_str(sign)+", req.session="+common.to_str(req.session))\n'
        func_txt += f'        logger.warning("mode={mode}, cmd={cmd}, signin_file="+common.to_str(opt.get("signin_file")))\n'
        func_txt += f'        return dict(warn="The command could not be executed due to an authentication error. check="+common.to_str(sign))\n'
        func_txt += f'    if not opt.get("clmsg_id"):\n'
        func_txt += f'        if "clmsg_id" in req.session["signin"] and req.session["signin"]["clmsg_id"] is not None:\n'
        func_txt += f'            opt["clmsg_id"] = req.session["signin"]["clmsg_id"]\n'
        func_txt += f'    groups = req.session["signin"]["groups"]\n'
        func_txt += f'    user_name = req.session["signin"]["name"]\n'
        func_txt += f'    user_session = req.session["signin"]\n'
        func_txt += f'    options.load_features_args(opt, language="{self.language}", multi_check=False)\n'
        func_txt += f'    sign = signin.Signin._check_cmd(signin_file_data=signin_data, user_groups=groups, mode="{mode}", cmd="{cmd}", opt=opt, user_name=user_name, user_session=user_session, logger=logger, appcls=appcls, ver=ver, language=language)\n'
        func_txt += f'    if not sign:\n'
        func_txt += f'        logger.warning("You do not have permission to execute this command. check="+common.to_str(sign))\n'
        func_txt += f'        logger.warning("mode={mode}, cmd={cmd}, sign="+common.to_str(sign)+", groups="+common.to_str(groups))\n'
        func_txt += f'        logger.warning("mode={mode}, cmd={cmd}, signin_file="+common.to_str(opt.get("signin_file")))\n'
        func_txt += f'        return dict(warn="You do not have permission to execute this command. check="+common.to_str(sign))\n'
        func_txt += f'    feat = options.get_cmd_feature("{mode}", "{cmd}")\n'
        func_txt += f'    opt["groups"] = opt["signin_groups"] = groups\n'
        func_txt += f'    opt["signin_user"] = user_name\n'
        func_txt += f'    if groups and opt.get("allow_groups"):\n'
        func_txt += f'        allow_groups = opt["allow_groups"]\n'
        func_txt += f'        if type(allow_groups) is str: allow_groups = [allow_groups]\n'
        func_txt += f'        allow_groups = [group for group in allow_groups if group and group.strip()]\n'
        func_txt += f'        if allow_groups and not any(group in groups for group in allow_groups):\n'
        func_txt +=  '            return dict(warn=f"You attempted to run an unauthorized command-let. ( your groups: {groups} )")\n'
        func_txt += f'        opt["allow_groups"] = allow_groups\n'
        func_txt += f'    try:\n'
        func_txt += f'        args = argparse.Namespace(**opt)\n'
        func_txt +=  '        logger.info(f"MCP Call mode='+mode+', cmd='+cmd+', {feat.__class__.__name__}#apprun, args={args.__dict__}")\n'
        func_txt += f'        st, ret, _ = common.exec_sync(feat.apprun, logger, args, common.perf_counter(), [])\n'
        func_txt += f'        return ret\n'
        func_txt += f'    except Exception as e:\n'
        func_txt += f'        logger.error("Error occurs when tool is executed:", exc_info=True)\n'
        func_txt += f'        raise e\n'
        func_txt += f'func_ctx.append({func_name})\n'
        return func_txt
