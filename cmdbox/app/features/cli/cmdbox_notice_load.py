from cmdbox.app import feature
from cmdbox.app.commons import cache, resdata, validator
from cmdbox.app.options import Options
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import logging
import json
import pydantic


class NoticeLoad(feature.OneshotResultEdgeFeature, validator.Validator):
    def __init__(self, appcls, ver, language=None):
        super().__init__(appcls, ver, language)

    def get_mode(self) -> Union[str, List[str]]:
        return 'notice'

    def get_cmd(self) -> str:
        return 'load'

    def get_option(self) -> Dict[str, Any]:
        return dict(
            use_redis=self.USE_REDIS_FALSE, nouse_webmode=False, use_agent=True,
            description_ja="お知らせ情報を読み込みます。指定されたnotice_idの情報を取得します。",
            description_en="Load a notice. Retrieves information for the specified notice_id.",
            choice=[
                dict(opt="notice_id", type=Options.T_STR, default=None, required=True, multi=False, hide=False, choice=None,
                     description_ja="読み込むお知らせIDを指定します。",
                     description_en="Specify notice_id to load."),
            ]
        )

    @cache.apprun_cache(args_key='notice_id')
    @validator.apprun_check
    def apprun(self, logger: logging.Logger, args: argparse.Namespace, tm: float, pf: List[Dict[str, float]] = []) -> Tuple[int, Dict[str, Any], Any]:
        try:
            notices_dir = Path(args.client_data) / '.notices'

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

            with notice_file.open('r', encoding='utf-8') as f:
                notice_data = json.load(f)

            msg = dict(success=dict(data=notice_data))
            return self.RESP_SUCCESS, msg, None
        except Exception as e:
            msg = dict(warn=f"{e}")
            logger.error(f"Error in notice_load: {e}", exc_info=True)
            return self.RESP_WARN, msg, None

    def output_schema(self) -> type:
        class NoticeData(resdata.Base):
            notice_id: Union[str, None] = pydantic.Field(default=None, description="お知らせID")
            notice_title: Union[str, None] = pydantic.Field(default=None, description="お知らせタイトル")
            notice_type: Union[str, None] = pydantic.Field(default=None, description="お知らせタイプ")
            notice_short: Union[str, None] = pydantic.Field(default=None, description="お知らせ要約")
            notice_content: Union[str, None] = pydantic.Field(default=None, description="お知らせ本文")
            notice_attachments: Union[List[str], None] = pydantic.Field(default=None, description="添付ファイル")
            notice_from: Union[str, None] = pydantic.Field(default=None, description="発信者")
            display_start: Union[str, None] = pydantic.Field(default=None, description="表示開始日時")
            display_end: Union[str, None] = pydantic.Field(default=None, description="表示終了日時")
            display_log: Union[str, None] = pydantic.Field(default=None, description="表示ログ記録方式")
            display_type: Union[str, None] = pydantic.Field(default=None, description="表示タイプ")
            target_groups: Union[List[str], None] = pydantic.Field(default=None, description="対象グループ")
            target_users: Union[List[str], None] = pydantic.Field(default=None, description="対象ユーザー")
            source_groups: Union[List[str], None] = pydantic.Field(default=None, description="編集可能グループ")
            saved_at: Union[str, None] = pydantic.Field(default=None, description="保存日時")
        class Data(resdata.Data):
            data: Union[NoticeData, None] = pydantic.Field(default=None, description="お知らせ情報")
        class Result(resdata.Result):
            success: Union[Data, None] = pydantic.Field(default=None, description="成功した場合の結果")
        return Result
