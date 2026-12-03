from cmdbox.app import common, feature, web
from cmdbox.app.auth import signin
from cmdbox.app.commons import convert, resdata, validator
from cmdbox.app.options import Options
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import logging
import pydantic
import json


class WebTotpList(feature.UnsupportEdgeFeature, validator.Validator):
    def get_mode(self) -> Union[str, List[str]]:
        """
        この機能のモードを返します

        Returns:
            Union[str, List[str]]: モード
        """
        return 'web'

    def get_cmd(self):
        """
        この機能のコマンドを返します

        Returns:
            str: コマンド
        """
        return 'totp_list'

    def get_option(self):
        """
        この機能のオプションを返します

        Returns:
            Dict[str, Any]: オプション
        """
        return dict(
            use_redis=self.USE_REDIS_MEIGHT, nouse_webmode=False, use_agent=False,
            description_ja="Webモードのユーザーの多要素認証情報をリスト表示します。",
            description_en="List multi-factor authentication information for users in Web mode.",
            choice=[
                dict(opt="host", type=Options.T_STR, default=self.default_host, required=True, multi=False, hide=True, choice=None, web="mask",
                     description_ja="Redisサーバーのサービスホストを指定します。",
                     description_en="Specify the service host of the Redis server."),
                dict(opt="port", type=Options.T_INT, default=self.default_port, required=True, multi=False, hide=True, choice=None, web="mask",
                     description_ja="Redisサーバーのサービスポートを指定します。",
                     description_en="Specify the service port of the Redis server."),
                dict(opt="password", type=Options.T_PASSWD, default=self.default_pass, required=True, multi=False, hide=True, choice=None, web="mask",
                     description_ja="Redisサーバーのアクセスパスワード(任意)を指定します。省略時は `password` を使用します。",
                     description_en="Specify the access password of the Redis server (optional). If omitted, `password` is used."),
                dict(opt="svname", type=Options.T_STR, default=self.default_svname, required=True, multi=False, hide=True, choice=None, web="readonly",
                     description_ja="サーバーのサービス名を指定します。省略時は `server` を使用します。",
                     description_en="Specify the service name of the inference server. If omitted, `server` is used."),
                dict(opt="data", type=Options.T_DIR, default=self.default_data, required=False, multi=False, hide=False, choice=None, web="mask",
                     description_ja=f"省略した時は `$HOME/.{self.ver.__appid__}` を使用します。",
                     description_en=f"When omitted, `$HOME/.{self.ver.__appid__}` is used."),
                dict(opt="retry_count", type=Options.T_INT, default=3, required=False, multi=False, hide=True, choice=None,
                     description_ja="Redisサーバーへの再接続回数を指定します。0以下を指定すると永遠に再接続を行います。",
                     description_en="Specifies the number of reconnections to the Redis server.If less than 0 is specified, reconnection is forever."),
                dict(opt="retry_interval", type=Options.T_INT, default=5, required=False, multi=False, hide=True, choice=None,
                     description_ja="Redisサーバーに再接続までの秒数を指定します。",
                     description_en="Specifies the number of seconds before reconnecting to the Redis server."),
                dict(opt="timeout", type=Options.T_INT, default="60", required=False, multi=False, hide=True, choice=None,
                     description_ja="サーバーの応答が返ってくるまでの最大待ち時間を指定します。",
                     description_en="Specify the maximum waiting time until the server responds."),
                dict(opt="user_name", type=Options.T_STR, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="ユーザー名を指定します。省略時はすべてのユーザーを対象とします。",
                     description_en="Specify a user name. If omitted, all users are targeted."),
                dict(opt="signin_file", type=Options.T_FILE, default=f'.{self.ver.__appid__}/user_list.yml', required=True, multi=False, hide=False, choice=None, fileio="in", web="mask",
                     description_ja=f"サインイン可能なユーザーとパスワードを記載したファイルを指定します。通常 '.{self.ver.__appid__}/user_list.yml' を指定します。",
                     description_en=f"Specify a file containing users and passwords with which they can signin.Typically, specify '.{self.ver.__appid__}/user_list.yml'.")
            ]
        )

    @validator.apprun_check
    def apprun(self, logger:logging.Logger, args:argparse.Namespace, tm:float, pf:List[Dict[str, float]]=[]) -> Tuple[int, Dict[str, Any], Any]:
        """
        この機能の実行を行います

        Args:
            logger (logging.Logger): ロガー
            args (argparse.Namespace): 引数
            tm (float): 実行開始時間
            pf (List[Dict[str, float]]): 呼出元のパフォーマンス情報

        Returns:
            Tuple[int, Dict[str, Any], Any]: 終了コード, 結果, オブジェクト
        """
        _web = None
        try:
            client_data = Path(args.client_data or args.data)
            _web = web.Web.getInstance(logger, client_data, tenant_id=args.tenant_id, appcls=self.appcls, ver=self.ver,
                        redis_host=args.host, redis_port=args.port, redis_password=args.password, svname=args.svname,
                        retry_count=args.retry_count, retry_interval=args.retry_interval, timeout=args.timeout,
                        signin_file=args.signin_file)
            scope = signin.get_request_scope()
            req = scope["req"] if scope["req"] is not None else scope["websocket"]
            if req is None:
                return self.RESP_WARN, dict(warn="HTTPRequest is None."), None
            s = _web.signin.check_signin(req=req, res=scope["res"])
            if s: return self.RESP_WARN, dict(warn="User is not signed in."), None
            if "signin" not in req.session or req.session["signin"] is None or "name" not in req.session["signin"]:
                return self.RESP_WARN, dict(warn="User is not signed in."), None
            # TOTP情報のリスト取得を行う
            st, msg, _ = self.list_info(client_data, args.user_name, req, _web)
            if st != self.RESP_SUCCESS:
                return st, msg, None
            common.print_format(msg, args.format, tm, pf=pf)
            return self.RESP_SUCCESS, msg, None
        except Exception as e:
            msg = dict(warn=f"{e}")
            common.print_format(msg, args.format, tm, pf=pf)
            return self.RESP_WARN, msg, None

    def output_schema(self) -> type:
        class TOTPRecord(resdata.Base):
            uid: Union[str, None] = pydantic.Field(default=None, description="ユーザーID")
            user_name: Union[str, None] = pydantic.Field(default=None, description="ユーザー名")
            exists: Union[bool, None] = pydantic.Field(default=None, description="TOTP情報が存在するか")
        class Data(resdata.Data):
            data: Union[List[TOTPRecord], None] = pydantic.Field(default=None, description="処理結果のデータ")
        class Result(resdata.Result):
            success: Union[Data, None] = pydantic.Field(default=None, description="成功した場合の結果")
        return Result

    def list_info(self, client_data:Path, user_name:Union[str, None], req, _web:web.Web) -> Tuple[int, Dict[str, Any], None]:
        totp_list = []
        try:
            # user_nameが指定されている場合、そのユーザーのみを対象にする
            if user_name:
                user = _web.user_list(user_name)
                if user:
                    uid = user[0]['uid']
                    # TOTP情報ファイルのパスを構築
                    totp_path = client_data / ".totp" / f"{common.safe_fname(uid)}_{common.safe_fname(user_name)}.json"
                    totp_info = {
                        'uid': str(uid),
                        'user_name': user_name,
                        'exists': totp_path.exists()
                    }
                    totp_list.append(totp_info)
            else:
                # 全ユーザーの情報を取得
                all_users = _web.user_list()
                if all_users:
                    for user in all_users:
                        uid = user.get('uid')
                        user_nm = user.get('name')
                        if uid and user_nm:
                            # TOTP情報ファイルのパスを構築
                            totp_path = client_data / ".totp" / f"{common.safe_fname(uid)}_{common.safe_fname(user_nm)}.json"
                            totp_info = {
                                'uid': str(uid),
                                'user_name': user_nm,
                                'exists': totp_path.exists()
                            }
                            totp_list.append(totp_info)
        except Exception as e:
            return self.RESP_WARN, dict(warn=f"Failed to get user list: {e}"), None

        msg = dict(success=dict(data=totp_list))
        return self.RESP_SUCCESS, msg, None
