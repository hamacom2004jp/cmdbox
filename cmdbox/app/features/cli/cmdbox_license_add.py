from cmdbox.app import common, feature
from cmdbox.app.commons import convert, resdata, validator
from cmdbox.app.features.cli import cmdbox_client_file_download
from cmdbox.app.license.license import License
from cmdbox.app.options import Options
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import json
import logging
import pydantic


class LicenseAdd(feature.OneshotResultEdgeFeature, validator.Validator):

    def __init__(self, appcls, ver, language = None):
        super().__init__(appcls, ver, language)
        self.file_download = cmdbox_client_file_download.ClientFileDownload(appcls, ver, language)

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
                dict(opt="subject_name", type=Options.T_STR, default=None, required=True, multi=False, hide=False, choice=None,
                     description_ja="ライセンスの発行先を指定します。",
                     description_en="Specify the subject name."),
                dict(opt="license_type", type=Options.T_STR, default=None, required=False, multi=False, hide=False,
                     choice=['onpremises', 'private_cloud', 'public_cloud', 'hybrid'], choice_edit=True,
                     description_ja="ライセンスタイプを指定します。",
                     description_en="Specify the license type."),
                dict(opt="license_validity_days", type=Options.T_INT, default=365, required=False, multi=False, hide=False, choice=None,
                     description_ja="ライセンスの有効期間（日）を指定します。",
                     description_en="Specify the license validity period in days."),
                dict(opt="license_data", type=Options.T_FILE, default=None, required=True, multi=False, hide=False, fileio="in", choice=None,
                     description_ja="ユーザーが作成したライセンスの内容を指定します。この内容を元に有効化したライセンスを作成します。",
                     description_en="Specify the details of the user-created license. A validated license will be created based on these details."),
                dict(opt="fwpath", type=Options.T_FILE, default=None, required=True, multi=True, hide=False, choice=None, web="mask",
                     description_ja="指定したパスが範囲外であるかどうかを判定するパスを指定します。このパスの配下でない場合エラーにします。",
                     description_en="Specify the path to determine whether the specified path is out of bounds. If it is not under this path, it will result in an error.",),
                dict(opt="rjpath", type=Options.T_FILE, default=None, required=False, multi=True, hide=False, choice=None, web="mask",
                     description_ja="指定したパスが要求されたパスにマッチする場合、アクセスが拒否されます。正規表現として解釈します。",
                     description_en="If the specified path matches the requested path, access will be denied. Interpreted as a regular expression."),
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

            lobj = License.getInstance()
            if lobj is None:
                msg = dict(warn="License implementation could not be loaded.")
                logger.warning(msg["warn"])
                return self.RESP_WARN, msg, None

            license_conf = lobj.license_conf.copy()
            try:
                args.svpath = args.license_data
                args.scope = "client"
                st, msg, cl = self.file_download.apprun(logger, args, tm, pf)
                if st != self.RESP_SUCCESS:
                    return st, msg, cl
                success = msg.get("success", None)
                license_data = convert.b64str2str(success.get("data", None)) if success else None
                payload = lobj.get_payload(license_data)
                payload['activate_dt'] = datetime.now(tz=License._tz).isoformat(timespec=License._timespec)
            except Exception as e:
                msg = dict(warn=f"license_data is invalid. {e}")
                logger.warning(msg["warn"])
                return self.RESP_WARN, msg, None
            if getattr(args, "license_validity_days", None) is not None:
                license_conf["license_validity_days"] = args.license_validity_days

            licenses_dir = Path(args.client_data) / ".licenses"
            licenses_dir.mkdir(parents=True, exist_ok=True)
            subject_name = common.safe_fname(args.subject_name)
            payload["issuer_name"] = lobj.load_cert().issuer.rfc4514_string()
            payload["subject_name"] = subject_name
            payload["license_type"] = getattr(args, "license_type", None)
            license_json_name = f"license-{subject_name}.json"
            is_safe, error_msg = validator.Validator.validate_safe_path(licenses_dir, license_json_name)
            if not is_safe:
                msg = dict(warn=error_msg)
                logger.warning(msg["warn"])
                return self.RESP_WARN, msg, None

            license_json_path = licenses_dir / license_json_name
            if license_json_path.exists():
                msg = dict(warn=f"License '{args.subject_name}' already exists: '{license_json_path}'.")
                logger.warning(msg["warn"])
                return self.RESP_WARN, msg, None

            tmp_license_path = licenses_dir / f".license-{subject_name}.tmp"
            if tmp_license_path.exists():
                tmp_license_path.unlink()

            try:
                lobj.gen_license(tmp_license_path, payload)
                license_token = tmp_license_path.read_bytes().decode("utf-8")
            finally:
                if tmp_license_path.exists():
                    tmp_license_path.unlink()

            license_data = {
                "subject_name": args.subject_name,
                "license_type": getattr(args, "license_type", None),
                "license_validity_days": license_conf.get("license_validity_days"),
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
                    subject_name=args.subject_name,
                    path=str(license_json_path),
                    license_type=getattr(args, "license_type", None),
                ),
                msg=f"License added '{str(args.subject_name)}'.",
            ))
            return self.RESP_SUCCESS, msg, None
        except Exception as e:
            msg = dict(warn=f"{e}")
            logger.error(f"Error in license_add: {e}", exc_info=True)
            return self.RESP_WARN, msg, None

    def output_schema(self) -> type:
        class LicenseData(resdata.Base):
            subject_name: Union[str, None] = pydantic.Field(default=None, description="発行先名")
            path: Union[str, None] = pydantic.Field(default=None, description="保存先パス")
            license_type: Union[str, None] = pydantic.Field(default=None, description="ライセンスタイプ")
        class Data(resdata.Data):
            data: Union[LicenseData, None] = pydantic.Field(default=None, description="ライセンス追加情報")
            msg: Union[str, None] = pydantic.Field(default=None, description="処理結果メッセージ")
        class Result(resdata.Result):
            success: Union[Data, None] = pydantic.Field(default=None, description="成功した場合の結果")
        return Result
