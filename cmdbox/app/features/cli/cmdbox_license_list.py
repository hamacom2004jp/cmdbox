from cmdbox.app import common, feature
from cmdbox.app.commons import resdata, validator
from cmdbox.app.options import Options
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import json
import logging
import pydantic


class LicenseList(feature.OneshotResultEdgeFeature, validator.Validator):
    def get_mode(self) -> Union[str, List[str]]:
        return 'license'

    def get_cmd(self) -> str:
        return 'list'

    def get_option(self) -> Dict[str, Any]:
        return dict(
            use_redis=self.USE_REDIS_FALSE, nouse_webmode=False, use_agent=True,
            description_ja="保存されているライセンスを一覧表示します。",
            description_en="Lists saved licenses.",
            choice=[
                dict(opt="kwd", type=Options.T_STR, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="検索する発行先名を指定します。中間マッチで検索します。",
                     description_en="Specify the subject name to search for. Searches for partial matches."),
            ]
        )

    @validator.apprun_check
    def apprun(self, logger: logging.Logger, args: argparse.Namespace, tm: float, pf: List[Dict[str, float]] = []) -> Tuple[int, Dict[str, Any], Any]:
        try:
            if not args.client_data:
                msg = dict(warn="client_data is required.")
                logger.warning(msg["warn"])
                return self.RESP_WARN, msg, None

            licenses_dir = Path(args.client_data) / ".licenses"
            if not licenses_dir.is_dir():
                return self.RESP_SUCCESS, dict(success=dict(data=[], msg="No licenses found.")), None

            kwd = getattr(args, "kwd", None)
            if kwd:
                pattern = f"license-*{common.safe_fname(kwd)}*.json"
            else:
                pattern = "license-*.json"

            results: List[Dict[str, Any]] = []
            for license_json_path in sorted(licenses_dir.glob(pattern)):
                if not license_json_path.is_file():
                    continue
                with license_json_path.open("r", encoding="utf-8") as f:
                    data = json.load(f)
                payload = data.get("payload", {}) or {}
                payload and "encrypt_pass" in payload and payload.pop("encrypt_pass")
                payload and "machine_info" in payload and payload.pop("machine_info")
                payload and "machine_hashes" in payload and payload.pop("machine_hashes")
                results.append(dict(
                    subject_name=data.get("subject_name"),
                    license_type=data.get("license_type"),
                    payload=payload,
                ))

            msg = dict(success=dict(data=results, msg=f"Found {len(results)} license(s)."))
            return self.RESP_SUCCESS, msg, None
        except Exception as e:
            msg = dict(warn=f"{e}")
            logger.error(f"Error in license_list: {e}", exc_info=True)
            return self.RESP_WARN, msg, None

    def output_schema(self) -> type:
        class LicenseData(resdata.Base):
            subject_name: Union[str, None] = pydantic.Field(default=None, description="発行先名")
            license_type: Union[str, None] = pydantic.Field(default=None, description="ライセンスタイプ")
            payload: Dict[str, Any] = pydantic.Field(default_factory=dict, description="ライセンスのペイロード")
        class Data(resdata.Data):
            data: List[LicenseData] = pydantic.Field(default_factory=list, description="ライセンス一覧")
            msg: Union[str, None] = pydantic.Field(default=None, description="処理結果メッセージ")
        class Result(resdata.Result):
            success: Union[Data, None] = pydantic.Field(default=None, description="成功した場合の結果")
        return Result
