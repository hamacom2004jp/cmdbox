from cmdbox.app import feature
from cmdbox.app.commons import resdata, validator
from cmdbox.app.license.license import License
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import logging
import pydantic


class LicenseCert(feature.OneshotResultEdgeFeature, validator.Validator):
    def get_mode(self) -> Union[str, List[str]]:
        return 'license'

    def get_cmd(self) -> str:
        return 'cert'

    def get_option(self) -> Dict[str, Any]:
        return dict(
            use_redis=self.USE_REDIS_FALSE, nouse_webmode=False, use_agent=True,
            description_ja="license addで使用する証明書ファイルを取得します。",
            description_en="Get the certificate file used by license add.",
            choice=[]
        )

    @validator.apprun_check
    def apprun(self, logger: logging.Logger, args: argparse.Namespace, tm: float, pf: List[Dict[str, float]] = []) -> Tuple[int, Dict[str, Any], Any]:
        try:
            lobj = License.getInstance()
            if lobj is None:
                msg = dict(warn="License implementation could not be loaded.")
                logger.warning(msg["warn"])
                return self.RESP_WARN, msg, None

            cert_file = lobj.license_conf.get('cert_file', 'license.crt') or 'license.crt'
            cert_path = Path(cert_file)
            if not cert_path.is_file():
                msg = dict(warn=f"Certificate file not found. ({cert_path})")
                logger.warning(msg["warn"])
                return self.RESP_WARN, msg, None
            license_file = lobj.license_conf.get('license_file', 'license.data') or 'license.data'
            license_file = Path(license_file)
            if not license_file.is_file():
                msg = dict(warn=f"License file not found. ({license_file})")
                logger.warning(msg["warn"])
                return self.RESP_WARN, msg, None

            cert_text = cert_path.read_text(encoding='utf-8')
            license_text = license_file.read_text(encoding='utf-8')
            msg = dict(success=dict(data=dict(
                certificate=cert_text,
                license_data=license_text,
            )))
            return self.RESP_SUCCESS, msg, None
        except Exception as e:
            msg = dict(warn=f"{e}")
            logger.error(f"Error in license_cert: {e}", exc_info=True)
            return self.RESP_WARN, msg, None

    def output_schema(self) -> type:
        class CertData(resdata.Base):
            certificate: Union[str, None] = pydantic.Field(default=None, description="PEM形式の証明書本文")
            license_data: Union[str, None] = pydantic.Field(default=None, description="ライセンスファイル本文")

        class Data(resdata.Data):
            data: Union[CertData, None] = pydantic.Field(default=None, description="証明書情報")

        class Result(resdata.Result):
            success: Union[Data, None] = pydantic.Field(default=None, description="成功した場合の結果")

        return Result
