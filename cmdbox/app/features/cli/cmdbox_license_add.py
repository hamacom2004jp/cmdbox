from cmdbox.app import common, feature
from cmdbox.app.commons import resdata, validator
from cmdbox.app.license.license import License
from cmdbox.app.options import Options
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import json
import logging
import pydantic


class LicenseAdd(feature.OneshotResultEdgeFeature, validator.Validator):
    def get_mode(self) -> Union[str, List[str]]:
        return 'license'

    def get_cmd(self) -> str:
        return 'add'

    def get_option(self) -> Dict[str, Any]:
        return dict(
            use_redis=self.USE_REDIS_FALSE, nouse_webmode=False, use_agent=True,
            description_ja="ライセンスファイルを生成して追加します。",
            description_en="Generates and adds a license file.",
            choice=[
                dict(opt="license_name", type=Options.T_STR, default=None, required=True, multi=False, hide=False, choice=None,
                     description_ja="保存するライセンス名を指定します。",
                     description_en="Specify the license name."),
                dict(opt="license_title", type=Options.T_STR, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="ライセンスのタイトルを指定します。",
                     description_en="Specify the license title."),
                dict(opt="license_type", type=Options.T_STR, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="ライセンスタイプを指定します。",
                     description_en="Specify the license type."),
                dict(opt="license_validity_days", type=Options.T_INT, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="ライセンスの有効期間（日）を指定します。",
                     description_en="Specify the license validity period in days."),
                dict(opt="encrypt_pass", type=Options.T_PASSWD, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="ライセンス暗号化パスワードを指定します。",
                     description_en="Specify the license encryption password."),
                dict(opt="tenant_id", type=Options.T_STR, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="ライセンス対象テナントIDを指定します。",
                     description_en="Specify the tenant ID."),
                dict(opt="tenant_type", type=Options.T_STR, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="ライセンス対象テナントタイプを指定します。",
                     description_en="Specify the tenant type."),
                dict(opt="tenant_key", type=Options.T_PASSWD, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="ライセンス対象テナントキーを指定します。",
                     description_en="Specify the tenant key."),
            ]
        )

    @validator.apprun_check
    def apprun(self, logger: logging.Logger, args: argparse.Namespace, tm: float, pf: List[Dict[str, float]] = []) -> Tuple[int, Dict[str, Any], Any]:
        try:
            if not args.client_data:
                msg = dict(warn="client_data is required.")
                logger.warning(msg["warn"])
                return self.RESP_WARN, msg, None

            if hasattr(args, "license_validity_days") and args.license_validity_days is not None:
                if args.license_validity_days <= 0:
                    msg = dict(warn="license_validity_days must be greater than 0.")
                    logger.warning(msg["warn"])
                    return self.RESP_WARN, msg, None

            lobj = License.getInstance(self.appcls, self.ver, self.language, logger)
            if lobj is None:
                msg = dict(warn="License implementation could not be loaded.")
                logger.warning(msg["warn"])
                return self.RESP_WARN, msg, None

            license_conf = dict(lobj.license_conf)
            license_conf["payload"] = dict(license_conf.get("payload") or {})

            payload = license_conf["payload"]
            payload["title"] = args.license_title if getattr(args, "license_title", None) else args.license_name
            optional_payload = {
                "license_type": getattr(args, "license_type", None),
                "tenant_id": getattr(args, "tenant_id", None),
                "tenant_type": getattr(args, "tenant_type", None),
                "tenant_key": getattr(args, "tenant_key", None),
            }
            for key, value in optional_payload.items():
                if value is not None:
                    payload[key] = value

            if getattr(args, "encrypt_pass", None):
                license_conf["encrypt_pass"] = args.encrypt_pass
            if getattr(args, "license_validity_days", None) is not None:
                license_conf["license_validity_days"] = args.license_validity_days
            lobj.license_conf = license_conf

            licenses_dir = Path(args.client_data) / ".licenses"
            licenses_dir.mkdir(parents=True, exist_ok=True)
            license_name = common.safe_fname(args.license_name)
            license_json_name = f"license-{license_name}.json"
            is_safe, error_msg = validator.Validator.validate_safe_path(licenses_dir, license_json_name)
            if not is_safe:
                msg = dict(warn=error_msg)
                logger.warning(msg["warn"])
                return self.RESP_WARN, msg, None

            license_json_path = licenses_dir / license_json_name
            if license_json_path.exists():
                msg = dict(warn=f"License '{args.license_name}' already exists: '{license_json_path}'.")
                logger.warning(msg["warn"])
                return self.RESP_WARN, msg, None

            tmp_license_path = licenses_dir / f".license-{license_name}.tmp"
            if tmp_license_path.exists():
                tmp_license_path.unlink()

            try:
                lobj.gen_license(tmp_license_path)
                license_token = tmp_license_path.read_bytes().decode("utf-8")
            finally:
                if tmp_license_path.exists():
                    tmp_license_path.unlink()

            license_data = {
                "license_name": args.license_name,
                "license_title": getattr(args, "license_title", None) or args.license_name,
                "license_type": getattr(args, "license_type", None),
                "license_validity_days": license_conf.get("license_validity_days"),
                "tenant_id": getattr(args, "tenant_id", None),
                "tenant_type": getattr(args, "tenant_type", None),
                "tenant_key": getattr(args, "tenant_key", None),
                "payload": payload,
                "license": license_token,
            }
            common.save_file(
                license_json_path,
                lambda f: json.dump(license_data, f, ensure_ascii=False, indent=2),
                nolock=False,
            )

            msg = dict(success=dict(
                data=dict(
                    license_name=args.license_name,
                    path=str(license_json_path),
                    license_type=getattr(args, "license_type", None),
                    tenant_id=getattr(args, "tenant_id", None),
                    tenant_type=getattr(args, "tenant_type", None),
                ),
                msg=f"License added at '{str(license_json_path)}'.",
            ))
            return self.RESP_SUCCESS, msg, None
        except Exception as e:
            msg = dict(warn=f"{e}")
            logger.error(f"Error in license_add: {e}", exc_info=True)
            return self.RESP_WARN, msg, None

    def output_schema(self) -> type:
        class LicenseData(resdata.Base):
            license_name: Union[str, None] = pydantic.Field(default=None, description="ライセンス名")
            path: Union[str, None] = pydantic.Field(default=None, description="保存先パス")
            license_type: Union[str, None] = pydantic.Field(default=None, description="ライセンスタイプ")
            tenant_id: Union[str, None] = pydantic.Field(default=None, description="テナントID")
            tenant_type: Union[str, None] = pydantic.Field(default=None, description="テナントタイプ")
        class Data(resdata.Data):
            data: Union[LicenseData, None] = pydantic.Field(default=None, description="ライセンス追加情報")
            msg: Union[str, None] = pydantic.Field(default=None, description="処理結果メッセージ")
        class Result(resdata.Result):
            success: Union[Data, None] = pydantic.Field(default=None, description="成功した場合の結果")
        return Result
