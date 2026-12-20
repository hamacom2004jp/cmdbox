from cmdbox.app import common, feature, web
from cmdbox.app.commons import resdata, validator
from cmdbox.app.options import Options
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import logging
import pydantic


class WebSessionList(feature.UnsupportEdgeFeature, validator.Validator):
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
        return 'session_list'
    
    def get_option(self):
        """
        この機能のオプションを返します

        Returns:
            Dict[str, Any]: オプション
        """
        return dict(
            use_redis=self.USE_REDIS_MEIGHT, nouse_webmode=False, use_agent=False,
            description_ja="Redisに保存されているセッション情報一覧を取得します。",
            description_en="Get a list of session information stored in Redis.",
            choice=[
                dict(opt="data", type=Options.T_DIR, default=self.default_data, required=False, multi=False, hide=False, choice=None, web="mask",
                     description_ja=f"省略した時は `$HOME/.{self.ver.__appid__}` を使用します。",
                     description_en=f"When omitted, `$HOME/.{self.ver.__appid__}` is used."),
                dict(opt="signin_file", type=Options.T_FILE, default=f'.{self.ver.__appid__}/user_list.yml', required=True, multi=False, hide=False, choice=None, fileio="in", web="mask",
                     description_ja=f"サインイン可能なユーザーとパスワードを記載したファイルを指定します。通常 '.{self.ver.__appid__}/user_list.yml' を指定します。",
                     description_en=f"Specify a file containing users and passwords with which they can signin.Typically, specify '.{self.ver.__appid__}/user_list.yml'."),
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
        w = None
        try:
            client_data = Path(args.client_data or args.data)
            w = web.Web.getInstance(logger, client_data, tenant_id=args.tenant_id, appcls=self.appcls, ver=self.ver,
                        redis_host=args.host, redis_port=args.port, redis_password=args.password, svname=args.svname,
                        retry_count=args.retry_count, retry_interval=args.retry_interval, timeout=args.timeout,
                        signin_file=args.signin_file)
            sessions = w.session_list()
            msg = dict(success=dict(
                session_count=len(sessions),
                sessions=sessions
            ))
            return self.RESP_SUCCESS, msg, w
        except Exception as e:
            msg = dict(warn=f"{e}")
            return self.RESP_WARN, msg, w

    def output_schema(self) -> type:
        class Session(resdata.Data):
            session_id: Union[str, None] = pydantic.Field(default=None, description="セッションID")
            uid: Union[str, int, None] = pydantic.Field(default=None, description="ユーザーID")
            name: Union[str, None] = pydantic.Field(default=None, description="ユーザー名")
            groups: Union[List[str], None] = pydantic.Field(default=None, description="ユーザーの所属グループ")
            email: Union[str, None] = pydantic.Field(default=None, description="ユーザーのメールアドレス")
            last: Union[str, None] = pydantic.Field(default=None, description="最終アクセス日時")
            remaining: Union[str, int, None] = pydantic.Field(default=None, description="残り時間（秒）")
            clmsg_id: Union[str, None] = pydantic.Field(default=None, description="クライアントメッセージID")

        class SuccessData(resdata.Data):
            session_count: Union[int, None] = pydantic.Field(default=None, description="セッション数")
            sessions: Union[List[Session], None] = pydantic.Field(default=None, description="セッション一覧")

        class Result(resdata.Result):
            success: Union[SuccessData, None] = pydantic.Field(default=None, description="成功した場合の結果")

        return Result
