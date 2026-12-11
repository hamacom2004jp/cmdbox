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


class NoticeSave(feature.OneshotResultEdgeFeature, validator.Validator):
    def __init__(self, appcls, ver, language=None):
        super().__init__(appcls, ver, language)

    def get_mode(self) -> Union[str, List[str]]:
        return 'notice'

    def get_cmd(self) -> str:
        return 'save'

    def get_option(self) -> Dict[str, Any]:
        return dict(
            use_redis=self.USE_REDIS_FALSE, nouse_webmode=False, use_agent=True,
            description_ja="お知らせ情報を追加/保存します。",
            description_en="Add or save notice information.",
            choice=[
                dict(opt="notice_title", type=Options.T_STR, default=None, required=True, multi=False, hide=False, choice=None,
                     description_ja="お知らせタイトルを指定します。",
                     description_en="Specify the notice title."),
                dict(opt="notice_type", type=Options.T_STR, default="infomation", required=True, multi=False, hide=False,
                     choice=["news", "topic", "maintenance", "infomation", "message"],
                     description_ja="お知らせタイプを指定します。news: ニュース, topic: トピック, maintenance: メンテナンス, infomation: お知らせ, message: メッセージ",
                     description_en="Specify the notice type. news: News, topic: Topic, maintenance: Maintenance, infomation: Information, message: Message"),
                dict(opt="display_type", type=Options.T_STR, default="card", required=True, multi=False, hide=False,
                     choice=["card", "toast", "modal"],
                     description_ja="お知らせの表示タイプを指定します。 card: カード表示, toast: トースト表示, modal: モーダル表示",
                     description_en="Specify the display type of the notice. card: Card display, toast: Toast display, modal: Modal display"),
                dict(opt="display_log", type=Options.T_STR, default="no", required=True, multi=False, hide=False,
                     choice=["no", "view", "confirm"],
                     description_ja="表示ログ記録方式を指定します。 no: 記録しない, view: 閲覧時に記録, confirm: 確認時に記録",
                     description_en="Specify when to record display logs. no: Do not record, view: Record on view, confirm: Record on confirm"),
                dict(opt="notice_content", type=Options.T_TEXT, default=None, required=True, multi=False, hide=False, choice=None,
                     description_ja="お知らせ内容本文（Markdown形式）を指定します。",
                     description_en="Specify the notice body in Markdown format."),
                dict(opt="notice_short", type=Options.T_TEXT, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="お知らせ内容の要約を指定します。省略した場合は本文から生成します。",
                     description_en="Specify the short summary of the notice. If omitted, it will be generated from the body."),
                dict(opt="display_start", type=Options.T_DATETIME, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="お知らせの表示開始日時を指定します。省略した場合は即時表示されます。",
                     description_en="Specify the display start datetime of the notice. If omitted, it will be displayed immediately."),
                dict(opt="display_end", type=Options.T_DATETIME, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="お知らせの表示終了日時を指定します。省略した場合は無期限に表示されます。",
                     description_en="Specify the display end datetime of the notice. If omitted, it will be displayed indefinitely."),
                dict(opt="notice_from", type=Options.T_STR, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="お知らせの発信者を指定します。",
                     description_en="Specify the sender of the notice."),
                dict(opt="notice_attachments", type=Options.T_FILE, default=None, required=False, multi=True, hide=False, choice=None,
                     description_ja="お知らせの添付ファイルパスを指定します。",
                     description_en="Specify attachment file paths for the notice."),
                dict(opt="target_groups", type=Options.T_MLIST, default=None, required=False, multi=False, hide=False, choice=[],
                     callcmd="async () => {await cmdbox.callcmd('web','group_list',{},(res)=>{"
                              + "const val = $(\"[name='target_groups']\").val();"
                              + "$(\"[name='target_groups']\").empty().append('<option></option>');"
                              + "res['data'].map(elm=>{$(\"[name='target_groups']\").append('<option value=\"'+elm[\"name\"]+'\">'+elm[\"name\"]+'</option>');});"
                              + "$(\"[name='target_groups']\").val(val);"
                              + "},$(\"[name='title']\").val(),'target_groups');"
                              + "}",
                     description_ja="お知らせ先のグループを指定します。",
                     description_en="Specify target groups for this notice."),
                dict(opt="target_users", type=Options.T_STR, default=None, required=False, multi=True, hide=False, choice=None,
                     description_ja="お知らせ先のユーザーを指定します。",
                     description_en="Specify target users for this notice."),
                dict(opt="source_groups", type=Options.T_MLIST, default=None, required=False, multi=False, hide=False, choice=[],
                     callcmd="async () => {await cmdbox.callcmd('web','group_list',{},(res)=>{"
                              + "const val = $(\"[name='source_groups']\").val();"
                              + "$(\"[name='source_groups']\").empty().append('<option></option>');"
                              + "res['data'].map(elm=>{$(\"[name='source_groups']\").append('<option value=\"'+elm[\"name\"]+'\">'+elm[\"name\"]+'</option>');});"
                              + "$(\"[name='source_groups']\").val(val);"
                              + "},$(\"[name='title']\").val(),'source_groups');"
                              + "}",
                     description_ja="このお知らせを編集できるグループを指定します。",
                     description_en="Specify source groups that can edit this notice."),
                dict(opt="notice_id", type=Options.T_STR, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="お知らせIDを指定します。省略時は自動採番します。",
                     description_en="Specify notice ID. If omitted, it will be generated automatically."),
            ]
        )

    @validator.apprun_check
    def apprun(self, logger: logging.Logger, args: argparse.Namespace, tm: float, pf: List[Dict[str, float]] = []) -> Tuple[int, Dict[str, Any], Any]:
        try:
            notices_dir = Path(args.client_data) / '.notices'
            notices_dir.mkdir(parents=True, exist_ok=True)

            notice_id = args.notice_id if hasattr(args, 'notice_id') and args.notice_id else common.random_string(size=12)

            is_safe, error_msg = validator.Validator.validate_safe_path(notices_dir, f"{notice_id}.json")
            if not is_safe:
                msg = dict(warn=error_msg)
                logger.warning(msg['warn'])
                return self.RESP_WARN, msg, None

            notice_file = notices_dir / f"{notice_id}.json"
            saved_at = datetime.now().isoformat()

            attachments = []
            if hasattr(args, 'notice_attachments') and args.notice_attachments:
                attachments = args.notice_attachments if isinstance(args.notice_attachments, list) else [args.notice_attachments]

            target_groups = []
            if hasattr(args, 'target_groups') and args.target_groups:
                target_groups = args.target_groups if isinstance(args.target_groups, list) else [args.target_groups]

            target_users = []
            if hasattr(args, 'target_users') and args.target_users:
                target_users = args.target_users if isinstance(args.target_users, list) else [args.target_users]

            source_groups = []
            if hasattr(args, 'source_groups') and args.source_groups:
                source_groups = args.source_groups if isinstance(args.source_groups, list) else [args.source_groups]

            notice_data = dict(
                notice_id=notice_id,
                notice_title=args.notice_title,
                notice_type=args.notice_type,
                notice_short=args.notice_short if hasattr(args, 'notice_short') else None,
                notice_content=args.notice_content if hasattr(args, 'notice_content') else None,
                notice_attachments=attachments,
                notice_from=args.notice_from if hasattr(args, 'notice_from') else None,
                display_start=str(args.display_start) if hasattr(args, 'display_start') and args.display_start is not None else None,
                display_end=str(args.display_end) if hasattr(args, 'display_end') and args.display_end is not None else None,
                display_log=args.display_log,
                display_type=args.display_type,
                target_groups=target_groups,
                target_users=target_users,
                source_groups=source_groups,
                saved_at=saved_at,
            )

            common.save_file(notice_file, lambda f: json.dump(notice_data, f, default=common.default_json_enc, ensure_ascii=False, indent=2), nolock=False)
            msg = dict(success=dict(data=notice_data, msg=f"Notice saved."))
            return self.RESP_SUCCESS, msg, None
        except Exception as e:
            msg = dict(warn=f"{e}")
            logger.error(f"Error in notice_save: {e}", exc_info=True)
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
            msg: Union[str, None] = pydantic.Field(default=None, description="処理結果メッセージ")
        class Result(resdata.Result):
            success: Union[Data, None] = pydantic.Field(default=None, description="成功した場合の結果")
        return Result
