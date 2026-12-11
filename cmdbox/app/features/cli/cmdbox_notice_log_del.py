from cmdbox.app import feature
from cmdbox.app.commons import resdata, validator
from cmdbox.app.options import Options
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import logging
import pydantic


class NoticeLogDel(feature.OneshotResultEdgeFeature, validator.Validator):
    def __init__(self, appcls, ver, language=None):
        super().__init__(appcls, ver, language)

    def get_mode(self) -> Union[str, List[str]]:
        return 'notice'

    def get_cmd(self) -> str:
        return 'log_del'

    def get_option(self) -> Dict[str, Any]:
        return dict(
            use_redis=self.USE_REDIS_FALSE, nouse_webmode=False, use_agent=True,
            description_ja="お知らせ情報の参照記録を削除します。",
            description_en="Delete a notice view record.",
            choice=[
                dict(opt="notice_id", type=Options.T_STR, default=None, required=True, multi=False, hide=False, choice=None,
                     description_ja="ログ削除対象のお知らせIDを指定します。",
                     description_en="Specify notice_id for log deletion."),
                dict(opt="log_id", type=Options.T_STR, default=None, required=True, multi=False, hide=False, choice=None,
                     description_ja="削除する参照ログIDを指定します。",
                     description_en="Specify log_id to delete."),
            ]
        )

    @validator.apprun_check
    def apprun(self, logger: logging.Logger, args: argparse.Namespace, tm: float, pf: List[Dict[str, float]] = []) -> Tuple[int, Dict[str, Any], Any]:
        try:
            logs_dir = Path(args.client_data) / '.notice_logs' / args.notice_id

            is_safe, error_msg = validator.Validator.validate_safe_path(logs_dir, f"{args.log_id}.json")
            if not is_safe:
                msg = dict(warn=error_msg)
                logger.warning(msg['warn'])
                return self.RESP_WARN, msg, None

            log_file = logs_dir / f"{args.log_id}.json"
            if not log_file.exists():
                msg = dict(warn=f"Notice log '{args.log_id}' not found at '{log_file}'.")
                logger.warning(msg['warn'])
                return self.RESP_WARN, msg, None

            log_file.unlink()

            msg = dict(success=dict(notice_id=args.notice_id, log_id=args.log_id, msg=f"Notice log deleted."))
            return self.RESP_SUCCESS, msg, None
        except Exception as e:
            msg = dict(warn=f"{e}")
            logger.error(f"Error in notice_log_del: {e}", exc_info=True)
            return self.RESP_WARN, msg, None

    def output_schema(self) -> type:
        class Data(resdata.Data):
            notice_id: Union[str, None] = pydantic.Field(default=None, description="お知らせID")
            log_id: Union[str, None] = pydantic.Field(default=None, description="削除されたログID")
            msg: Union[str, None] = pydantic.Field(default=None, description="処理結果のメッセージ")
        class Result(resdata.Result):
            success: Union[Data, None] = pydantic.Field(default=None, description="成功した場合の結果")
        return Result
