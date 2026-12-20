from cmdbox.app import common, feature, web
from cmdbox.app.auth import signin
from cmdbox.app.commons import cache, resdata, validator
from cmdbox.app.options import Options
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import logging
import pydantic


class WebGroupList(feature.UnsupportEdgeFeature, validator.Validator):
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
        return 'group_list'
    
    def get_option(self):
        """
        この機能のオプションを返します

        Returns:
            Dict[str, Any]: オプション
        """
        return dict(
            use_redis=self.USE_REDIS_FALSE, nouse_webmode=False, use_agent=False,
            description_ja="Webモードのグループ一覧を取得します。",
            description_en="Get a list of groups in Web mode.",
            choice=[
                dict(opt="data", type=Options.T_DIR, default=self.default_data, required=False, multi=False, hide=False, choice=None, web="mask",
                     description_ja=f"省略した時は `$HOME/.{self.ver.__appid__}` を使用します。",
                     description_en=f"When omitted, `$HOME/.{self.ver.__appid__}` is used."),
                dict(opt="group_name", type=Options.T_STR, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="グループ名を指定して取得します。省略した時は全てのグループを取得します。",
                     description_en="Retrieved by specifying a group name. If omitted, all groups are retrieved."),
                dict(opt="signin_file", type=Options.T_FILE, default=f'.{self.ver.__appid__}/user_list.yml', required=True, multi=False, hide=False, choice=None, fileio="in", web="mask",
                     description_ja=f"サインイン可能なユーザーとパスワードを記載したファイルを指定します。通常 '.{self.ver.__appid__}/user_list.yml' を指定します。",
                     description_en=f"Specify a file containing users and passwords with which they can signin.Typically, specify '.{self.ver.__appid__}/user_list.yml'."),
                dict(opt="ret_hidden", type=Options.T_BOOL, default=False, required=False, multi=False, hide=False, choice=[True, False],
                     description_ja="hidden設定が有効化されているグループを返すかどうかを指定します。省略時は False です。",
                     description_en="Specify whether to return groups with the hidden setting enabled. If omitted, it is False."),
            ]
        )

    @cache.apprun_cache(exclude_fn=lambda args: hasattr(args,'group_name') and args.group_name)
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
            scope = signin.get_request_scope()
            if scope and 'req' in scope and scope['req']:
                req = scope['req']
                buildin_user = w.is_buildin_user(req.session.get('signin', {}).get('name', ''))
                buildin_group = w.is_buildin_group(req.session.get('signin', {}).get('groups', []))
                groups = w.group_list(args.group_name, ret_hidden=(buildin_user or buildin_group))
            else:
                groups = w.group_list(args.group_name, ret_hidden=args.ret_hidden)
            msg = dict(success=dict(data=groups))
            return self.RESP_SUCCESS, msg, w
        except Exception as e:
            msg = dict(warn=f"{e}")
            return self.RESP_WARN, msg, w

    def output_schema(self) -> type:
        class GroupRecord(resdata.Base):
            gid: Union[str, int, None] = pydantic.Field(default=None, description="グループID")
            name: Union[str, None] = pydantic.Field(default=None, description="名前")
            home: Union[str, None] = pydantic.Field(default=None, description="ホームディレクトリ")
            parent: Union[str, None] = pydantic.Field(default=None, description="親グループ")
            startpage: Union[str, None] = pydantic.Field(default=None, description="開始ページ")
            buildin: Union[bool, None] = pydantic.Field(default=None, description="ビルトイングループかどうか")
            hidden: Union[bool, None] = pydantic.Field(default=None, description="hidden設定が有効化されているかどうか")
            readonly: Union[bool, None] = pydantic.Field(default=None, description="readonly設定が有効化されているかどうか")
        class Data(resdata.Data):
            data: Union[List[GroupRecord], None] = pydantic.Field(default=None, description="処理結果のデータ")
        class Result(resdata.Result):
            success: Union[Data, None] = pydantic.Field(default=None, description="成功した場合の結果")
        return Result
