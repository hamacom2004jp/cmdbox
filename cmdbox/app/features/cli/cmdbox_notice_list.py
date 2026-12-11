from cmdbox.app import feature
from cmdbox.app.commons import cache, resdata, validator
from cmdbox.app.options import Options
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import logging
import json
import pydantic


class NoticeList(feature.OneshotResultEdgeFeature, validator.Validator):
    def __init__(self, appcls, ver, language=None):
        super().__init__(appcls, ver, language)

    def get_mode(self) -> Union[str, List[str]]:
        return 'notice'

    def get_cmd(self) -> str:
        return 'list'

    def get_option(self) -> Dict[str, Any]:
        return dict(
            use_redis=self.USE_REDIS_FALSE, nouse_webmode=False, use_agent=True,
            description_ja="登録済みのお知らせ情報を一覧表示します。",
            description_en="Lists registered notices.",
            choice=[
                dict(opt="kwd", type=Options.T_STR, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="検索したいお知らせIDを指定します。中間マッチで検索します。",
                     description_en="Specify notice_id to search for. Uses partial matching."),
            ]
        )

    @cache.apprun_cache(exclude_fn=lambda args: hasattr(args, 'kwd') and args.kwd)
    @validator.apprun_check
    def apprun(self, logger: logging.Logger, args: argparse.Namespace, tm: float, pf: List[Dict[str, float]] = []) -> Tuple[int, Dict[str, Any], Any]:
        try:
            results: List[Dict[str, Any]] = []

            notices_dir = Path(args.client_data) / '.notices'
            if not notices_dir.exists():
                msg = dict(success=dict(data=results, msg="No notices found."))
                return self.RESP_SUCCESS, msg, None

            kwd = args.kwd if hasattr(args, 'kwd') and args.kwd else '*'

            for notice_file in sorted(notices_dir.glob(f"{kwd}.json")):
                try:
                    with notice_file.open('r', encoding='utf-8') as f:
                        notice_data = json.load(f)
                    results.append(notice_data)
                except Exception as e:
                    logger.warning(f"Error reading {notice_file}: {e}")

            msg = dict(success=dict(data=results, msg=f"Found {len(results)} notice(s)."))
            return self.RESP_SUCCESS, msg, None
        except Exception as e:
            msg = dict(warn=f"{e}")
            logger.error(f"Error in notice_list: {e}", exc_info=True)
            return self.RESP_WARN, msg, None

    def output_schema(self) -> type:
        class NoticeInfo(resdata.Base):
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
            data: Union[List[NoticeInfo], None] = pydantic.Field(default=None, description="お知らせ情報のリスト")
            msg: Union[str, None] = pydantic.Field(default=None, description="処理結果のメッセージ")
        class Result(resdata.Result):
            success: Union[Data, None] = pydantic.Field(default=None, description="成功した場合の結果")
        return Result
