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
import jwt
from cryptography import x509
from cryptography.hazmat.backends import default_backend


class LicenseLoad(feature.OneshotResultEdgeFeature, validator.Validator):
    def get_mode(self) -> Union[str, List[str]]:
        return 'license'

    def get_cmd(self) -> str:
        return 'load'

    def get_option(self) -> Dict[str, Any]:
        return dict(
            use_redis=self.USE_REDIS_FALSE, nouse_webmode=False, use_agent=True,
            description_ja="指定したライセンスの内容を読み込みます。",
            description_en="Loads the specified license.",
            choice=[
                dict(opt="license_name", type=Options.T_STR, default=None, required=True, multi=False, hide=False, choice=None,
                     description_ja="読み込むライセンス名を指定します。",
                     description_en="Specify the license name to load."),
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

            with license_json_path.open("r", encoding="utf-8") as f:
                license_data = json.load(f)

            license_token = license_data.get("license")
            if isinstance(license_token, str) and license_token:
                lobj = License.getInstance(self.appcls, self.ver, self.language, logger)
                if lobj is None:
                    msg = dict(warn="License implementation could not be loaded.")
                    logger.warning(msg["warn"])
                    return self.RESP_WARN, msg, None

                license_cert = lobj.license_conf.get("cert_file", "license.crt") or "license.crt"
                if isinstance(license_cert, str):
                    license_cert = Path(license_cert)
                with license_cert.open("rb") as f:
                    certificate = x509.load_pem_x509_certificate(f.read(), backend=default_backend())

                jwt_payload = jwt.decode(
                    license_token,
                    certificate.public_key(),
                    algorithms=[License._sign_alg],
                    subject=certificate.subject.rfc4514_string(),
                    issuer=certificate.issuer.rfc4514_string(),
                    audience=f"{self.ver.__title__}-v{self.ver.__version__}",
                    verify=False,
                    options={"verify_sub": False, "verify_iss": False, "verify_aud": False},
                )
                nested_payload = jwt_payload.get("payload")
                license_data["license_payload"] = nested_payload if isinstance(nested_payload, dict) else jwt_payload

            msg = dict(success=dict(data=license_data))
            return self.RESP_SUCCESS, msg, None
        except Exception as e:
            msg = dict(warn=f"{e}")
            logger.error(f"Error in license_load: {e}", exc_info=True)
            return self.RESP_WARN, msg, None

    def output_schema(self) -> type:
        class Data(resdata.Data):
            data: Union[Dict[str, Any], None] = pydantic.Field(default=None, description="ライセンスデータ")
        class Result(resdata.Result):
            success: Union[Data, None] = pydantic.Field(default=None, description="成功した場合の結果")
        return Result
