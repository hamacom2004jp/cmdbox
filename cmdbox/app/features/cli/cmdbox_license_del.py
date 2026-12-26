from cmdbox.app import common, feature
from cmdbox.app.commons import resdata, validator
from cmdbox.app.options import Options
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import logging
import pydantic


class LicenseDel(feature.OneshotResultEdgeFeature, validator.Validator):
    def get_mode(self) -> Union[str, List[str]]:
        return 'license'

    def get_cmd(self) -> str:
        return 'del'

    def get_option(self) -> Dict[str, Any]:
        return dict(
            use_redis=self.USE_REDIS_FALSE, nouse_webmode=False, use_agent=True,
            description_ja="指定したライセンスを削除します。",
            description_en="Deletes the specified license.",
            choice=[
                dict(opt="license_name", type=Options.T_STR, default=None, required=True, multi=False, hide=False, choice=None,
                     description_ja="削除するライセンス名を指定します。",
                     description_en="Specify the license name to delete."),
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
            license_name = common.safe_fname(args.license_name)
            license_json_name = f"license-{license_name}.json"
            is_safe, error_msg = validator.Validator.validate_safe_path(licenses_dir, license_json_name)
            if not is_safe:
                msg = dict(warn=error_msg)
                logger.warning(msg["warn"])
                return self.RESP_WARN, msg, None

            license_json_path = licenses_dir / license_json_name
            if not license_json_path.is_file():
                msg = dict(warn=f"License '{args.license_name}' not found: '{license_json_path}'.")
                logger.warning(msg["warn"])
                return self.RESP_WARN, msg, None

            license_json_path.unlink()
            msg = dict(success=dict(
                data=dict(license_name=args.license_name, path=str(license_json_path)),
                msg=f"License '{args.license_name}' deleted.",
            ))
            return self.RESP_SUCCESS, msg, None
        except Exception as e:
            msg = dict(warn=f"{e}")
            logger.error(f"Error in license_del: {e}", exc_info=True)
            return self.RESP_WARN, msg, None

    def output_schema(self) -> type:
        class LicenseData(resdata.Base):
            license_name: Union[str, None] = pydantic.Field(default=None, description="ライセンス名")
            path: Union[str, None] = pydantic.Field(default=None, description="削除したライセンスのパス")
        class Data(resdata.Data):
            data: Union[LicenseData, None] = pydantic.Field(default=None, description="ライセンス削除情報")
            msg: Union[str, None] = pydantic.Field(default=None, description="処理結果メッセージ")
        class Result(resdata.Result):
            success: Union[Data, None] = pydantic.Field(default=None, description="成功した場合の結果")
        return Result
