from cmdbox.app import common, feature
from cmdbox.app.commons import cache, resdata, validator
from cmdbox.app.options import Options
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import logging
import json
import pydantic


class NoticeLogList(feature.OneshotResultEdgeFeature, validator.Validator):
    def __init__(self, appcls, ver, language=None):
        super().__init__(appcls, ver, language)

    def get_mode(self) -> Union[str, List[str]]:
        return 'notice'

    def get_cmd(self) -> str:
        return 'log_list'

    def get_option(self) -> Dict[str, Any]:
        return dict(
            use_redis=self.USE_REDIS_FALSE, nouse_webmode=False, use_agent=True,
            description_ja="お知らせ情報の参照記録を一覧表示します。",
            description_en="Lists notice view records.",
            choice=[
                dict(opt="notice_id", type=Options.T_STR, default=None, required=True, multi=False, hide=False, choice=None,
                     description_ja="一覧表示するお知らせIDを指定します。",
                     description_en="Specify notice_id whose logs should be listed."),
                dict(opt="kwd", type=Options.T_STR, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="検索したいログIDを指定します。中間マッチで検索します。",
                     description_en="Specify log_id keyword for partial matching."),
            ]
        )

    @cache.apprun_cache(exclude_fn=lambda args: (hasattr(args, 'kwd') and args.kwd) or not hasattr(args, 'notice_id'))
    @validator.apprun_check
    def apprun(self, logger: logging.Logger, args: argparse.Namespace, tm: float, pf: List[Dict[str, float]] = []) -> Tuple[int, Dict[str, Any], Any]:
        try:
            results: List[Dict[str, Any]] = []

            logs_base_dir = Path(args.client_data) / '.notice_logs'
            if common.get_common_value('webcall', False):
                is_safe, error_msg = validator.Validator.validate_safe_path(logs_base_dir, args.notice_id)
                if not is_safe:
                    msg = dict(warn=error_msg)
                    logger.warning(msg['warn'])
                    return self.RESP_WARN, msg, None

            logs_dir = logs_base_dir / args.notice_id
            if not logs_dir.exists():
                msg = dict(success=dict(data=results, msg="No notice logs found."))
                return self.RESP_SUCCESS, msg, None

            kwd = args.kwd if hasattr(args, 'kwd') and args.kwd else None

            for log_file in sorted(logs_dir.glob("*.json")):
                if kwd and kwd not in log_file.stem:
                    continue
                try:
                    with log_file.open('r', encoding='utf-8') as f:
                        log_data = json.load(f)
                    results.append(log_data)
                except Exception as e:
                    logger.warning(f"Error reading {log_file}: {e}")

            msg = dict(success=dict(data=results, msg=f"Found {len(results)} notice log(s)."))
            return self.RESP_SUCCESS, msg, None
        except Exception as e:
            msg = dict(warn=f"{e}")
            logger.error(f"Error in notice_log_list: {e}", exc_info=True)
            return self.RESP_WARN, msg, None

    def output_schema(self) -> type:
        class NoticeLogInfo(resdata.Base):
            notice_id: Union[str, None] = pydantic.Field(default=None, description="お知らせID")
            log_id: Union[str, None] = pydantic.Field(default=None, description="ログID")
            user_id: Union[str, None] = pydantic.Field(default=None, description="ユーザーID")
            group_name: Union[str, None] = pydantic.Field(default=None, description="グループ名")
            action: Union[str, None] = pydantic.Field(default=None, description="参照アクション")
            displayed_at: Union[str, None] = pydantic.Field(default=None, description="表示日時")
            saved_at: Union[str, None] = pydantic.Field(default=None, description="保存日時")
        class Data(resdata.Data):
            data: Union[List[NoticeLogInfo], None] = pydantic.Field(default=None, description="お知らせ参照記録のリスト")
            msg: Union[str, None] = pydantic.Field(default=None, description="処理結果のメッセージ")
        class Result(resdata.Result):
            success: Union[Data, None] = pydantic.Field(default=None, description="成功した場合の結果")
        return Result
