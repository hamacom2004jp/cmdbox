from cmdbox.app import common, feature
from cmdbox.app.commons import resdata, validator
from cmdbox.app.options import Options
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
from datetime import datetime
import argparse
import logging
import json
import pydantic


class NoticeLogAdd(feature.OneshotResultEdgeFeature, validator.Validator):
    def __init__(self, appcls, ver, language=None):
        super().__init__(appcls, ver, language)

    def get_mode(self) -> Union[str, List[str]]:
        return 'notice'

    def get_cmd(self) -> str:
        return 'log_add'

    def get_option(self) -> Dict[str, Any]:
        return dict(
            use_redis=self.USE_REDIS_FALSE, nouse_webmode=False, use_agent=True,
            description_ja="お知らせ情報の参照記録を追加します。",
            description_en="Add a notice view record.",
            choice=[
                dict(opt="notice_id", type=Options.T_STR, default=None, required=True, multi=False, hide=False, choice=None,
                     description_ja="参照記録を追加するお知らせIDを指定します。",
                     description_en="Specify notice_id to add a view record for."),
                dict(opt="user_id", type=Options.T_STR, default=None, required=True, multi=False, hide=False, choice=None,
                     description_ja="お知らせを参照したユーザーIDを指定します。",
                     description_en="Specify user_id who viewed the notice."),
                dict(opt="group_name", type=Options.T_STR, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="参照したユーザーのグループ名を指定します。",
                     description_en="Specify group name of the viewing user."),
                dict(opt="action", type=Options.T_STR, default="view", required=True, multi=False, hide=False, choice=["view", "confirm"],
                     description_ja="参照アクションを指定します。",
                     description_en="Specify view action."),
                dict(opt="displayed_at", type=Options.T_DATETIME, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="参照日時を指定します。省略時は現在時刻を使用します。",
                     description_en="Specify displayed datetime. Current time is used if omitted."),
            ]
        )

    @validator.apprun_check
    def apprun(self, logger: logging.Logger, args: argparse.Namespace, tm: float, pf: List[Dict[str, float]] = []) -> Tuple[int, Dict[str, Any], Any]:
        try:
            notices_dir = Path(args.client_data) / '.notices'
            if common.get_common_value('webcall', False):
                is_safe, error_msg = validator.Validator.validate_safe_path(notices_dir, f"{args.notice_id}.json")
                if not is_safe:
                    msg = dict(warn=error_msg)
                    logger.warning(msg['warn'])
                    return self.RESP_WARN, msg, None

            notice_file = notices_dir / f"{args.notice_id}.json"
            if not notice_file.exists():
                msg = dict(warn=f"Notice '{args.notice_id}' not found at '{notice_file}'.")
                logger.warning(msg['warn'])
                return self.RESP_WARN, msg, None

            logs_dir = Path(args.client_data) / '.notice_logs' / args.notice_id
            logs_dir.mkdir(parents=True, exist_ok=True)

            log_id = common.random_string(size=12)

            is_safe, error_msg = validator.Validator.validate_safe_path(logs_dir, f"{log_id}.json")
            if not is_safe:
                msg = dict(warn=error_msg)
                logger.warning(msg['warn'])
                return self.RESP_WARN, msg, None

            displayed_at = str(args.displayed_at) if hasattr(args, 'displayed_at') and args.displayed_at is not None else datetime.now().isoformat()
            log_data = dict(
                notice_id=args.notice_id,
                log_id=log_id,
                user_id=args.user_id,
                group_name=args.group_name if hasattr(args, 'group_name') else None,
                action=args.action,
                displayed_at=displayed_at,
                saved_at=datetime.now().isoformat(),
            )

            log_file = logs_dir / f"{log_id}.json"
            common.save_file(log_file, lambda f: json.dump(log_data, f, default=common.default_json_enc, ensure_ascii=False, indent=2), nolock=False)

            msg = dict(success=dict(data=log_data, msg=f"Notice log added. notice_id={args.notice_id}, log_id={log_id}"))
            return self.RESP_SUCCESS, msg, None
        except Exception as e:
            msg = dict(warn=f"{e}")
            logger.error(f"Error in notice_log_add: {e}", exc_info=True)
            return self.RESP_WARN, msg, None

    def output_schema(self) -> type:
        class NoticeLogData(resdata.Base):
            notice_id: Union[str, None] = pydantic.Field(default=None, description="お知らせID")
            log_id: Union[str, None] = pydantic.Field(default=None, description="ログID")
            user_id: Union[str, None] = pydantic.Field(default=None, description="ユーザーID")
            group_name: Union[str, None] = pydantic.Field(default=None, description="グループ名")
            action: Union[str, None] = pydantic.Field(default=None, description="参照アクション")
            displayed_at: Union[str, None] = pydantic.Field(default=None, description="表示日時")
            saved_at: Union[str, None] = pydantic.Field(default=None, description="保存日時")
        class Data(resdata.Data):
            data: Union[NoticeLogData, None] = pydantic.Field(default=None, description="お知らせ参照記録")
            msg: Union[str, None] = pydantic.Field(default=None, description="処理結果メッセージ")
        class Result(resdata.Result):
            success: Union[Data, None] = pydantic.Field(default=None, description="成功した場合の結果")
        return Result
