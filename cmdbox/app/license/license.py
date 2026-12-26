from abc import abstractmethod
from cmdbox.app import common
from cmdbox.app.options import Options
from cmdbox.app.features.cli import cmdbox_web_gencert
from cryptography import x509
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization
from datetime import datetime, timedelta
from jwt.exceptions import ExpiredSignatureError
from pathlib import Path
from typing import Dict, Any, Union
from contextlib import contextmanager
import importlib
import inspect
import jwt
import logging
import os
import sys
import zoneinfo


class License(object):
    _instance = None
    _tz = zoneinfo.ZoneInfo("Asia/Tokyo")
    _timespec = 'seconds'
    _hash_alg = 'sha256'
    _sign_alg = 'RS256'

    @staticmethod
    def getInstance(appcls=None, ver=None, language:str=None, logger:logging.Logger=None):
        if License._instance is not None:
            return License._instance
        try:
            _options = Options.getInstance(appcls, ver)
            license_module = _options.features_yml_data.get('license', {}).get('license_module')
            license_mod = importlib.import_module(license_module)
            license_members = inspect.getmembers(license_mod, inspect.isclass)
            for name, cls in license_members:
                if cls is not License and issubclass(cls, License):
                    lobj = cls(appcls, ver, language, logger)
                    License._instance = lobj
                    return lobj
            return None
        except Exception as e:
            logger.error(f'Failed to load license. {e}')
            raise e

    def __init__(self, appcls, ver, language:str, logger:logging.Logger):
        self.appcls = appcls
        self.ver = ver
        self.language = language
        self.logger = logger
        self.payload = None
        _options = Options.getInstance(self.appcls, self.ver)
        self.license_conf = _options.features_yml_data.get('license', {}) or {}

    @contextmanager
    def _process_lock(self):
        license_file = self.license_conf.get('license_file', 'license.data') or 'license.data'
        lock_file = Path(f'{license_file}.process.lock')
        lock_file.parent.mkdir(parents=True, exist_ok=True)

        with open(lock_file, 'a+b') as fd:
            if os.fstat(fd.fileno()).st_size == 0:
                fd.write(b'\0')
                fd.flush()

            try:
                if sys.platform == 'win32':
                    import msvcrt
                    fd.seek(0)
                    msvcrt.locking(fd.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.lockf(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except (BlockingIOError, PermissionError, OSError):
                yield False
                return

            try:
                yield True
            finally:
                if sys.platform == 'win32':
                    fd.seek(0)
                    msvcrt.locking(fd.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.lockf(fd, fcntl.LOCK_UN)

    def process(self):
        """
        ライセンスの読み込みと検証を行います。
        Raises:
            License.LicenseError: ライセンスの検証に失敗した場合に発生します。
            ExpiredSignatureError: ライセンスの有効期限が切れている場合に発生します。
        """
        with self._process_lock() as acquired:
            if not acquired:
                self.logger.info('License process is already running in another process; skipping.')
                return
            try:
                payload = self.load_license()
                self.verify_license(payload)
            except (License.LicenseError, ExpiredSignatureError) as e:
                # ライセンスの検証に失敗した場合はエラー
                raise e
            except Exception:
                # ライセンスの読込に失敗したら設定に指定のライセンスを作成する
                self.gen_cert()
                self.gen_license()
                self.logger.info('The license file could not be loaded, so a temporary license will be created.')

    @abstractmethod
    def load_license(self) -> Dict[str, Any]:
        """
        ライセンスファイルを読み込みます。
        Returns:
            Dict[str, Any]: ライセンスに含まれるデータ
        """
        raise NotImplementedError('load_license method must be implemented by subclass')

    class LicenseError(Exception):
        pass

    def verify_license(self, payload:Dict[str, Any]):
        """
        ライセンスの有効性を検証します。
        Args:
            payload (Dict[str, Any]): ライセンスのペイロード
        Raises:
            ValueError: 暗号化パスワードが無効な場合、またはライセンスが有効でない場合に発生します。
        """
        encrypt_pass = self.license_conf.get('encrypt_pass')
        if hasattr(self, '_license_valid') and self._license_valid:
            return
        # 暗号化パスワードの検証
        if not self.verify_encrypt_pass(encrypt_pass):
            self.logger.error('Invalid encryption password', exc_info=True)
            raise License.LicenseError('Invalid encryption password')

        license_payload = payload.get('payload') if isinstance(payload.get('payload'), dict) else payload
        now = datetime.now(tz=License._tz)

        def parse_period(value):
            if isinstance(value, (int, float)):
                return datetime.fromtimestamp(value, tz=License._tz)
            if isinstance(value, str):
                period = datetime.fromisoformat(value)
                if period.tzinfo is None:
                    period = period.replace(tzinfo=License._tz)
                return period.astimezone(License._tz)
            raise License.LicenseError('Invalid license period')

        period_start = parse_period(license_payload['period_start'])
        period_end = parse_period(license_payload['period_end'])
        if now < period_start:
            self.logger.error('License is not yet valid', exc_info=True)
            raise License.LicenseError('License is not yet valid')
        if now > period_end:
            self.logger.error('License has expired', exc_info=True)
            raise License.LicenseError('License has expired')
        self.logger.info('License is valid')
        self._license_valid = True

    @abstractmethod
    def verify_encrypt_pass(self, encrypt_pass:str) -> bool:
        """
        暗号化パスワードがライセンスのものと一致するかを検証します。
        Args:
            encrypt_pass (str): データ暗号化用のパスワード
        Returns:
            bool: パスワードが正しい場合はTrue、そうでない場合はFalse
        """
        raise NotImplementedError('verify_encrypt_pass method must be implemented by subclass')

    @abstractmethod
    def encrypt(self, str_data:str) -> str:
        """
        文字列データを暗号化します。
        Args:
            str_data (str): 暗号化する文字列データ
        Returns:
            str: 暗号化された文字列データ
        """
        raise NotImplementedError('encrypt method must be implemented by subclass')

    @abstractmethod
    def decrypt(self, str_data:str) -> str:
        """
        文字列データを復号化します。
        Args:
            str_data (str): 復号化する文字列データ
        Returns:
            str: 復号化された文字列データ
        """
        raise NotImplementedError('decrypt method must be implemented by subclass')

    def gen_cert(self):
        """
        秘密鍵と公開鍵証明書を生成します。
        """
        public_key = self.license_conf.get('public_key', 'license.pkey') or 'license.pkey'
        private_key = self.license_conf.get('private_key', 'license.key') or 'license.key'
        license_cert = self.license_conf.get('cert_file', 'license.crt') or 'license.crt'
        cert_issuer = self.license_conf.get('cert_issuer', self.ver.__appid__) or self.ver.__appid__
        cert_subject = self.license_conf.get('cert_subject', self.ver.__appid__) or self.ver.__appid__
        cert_validity_days = self.license_conf.get('cert_validity_days', 365) or 365

        if not Path(license_cert).exists():
            gencert = cmdbox_web_gencert.WebGencert(self.appcls, self.ver, self.language)
            gencert.gen_cert(self.logger, cert_issuer, cert_subject, cert_subject, cert_validity_days,
                            license_cert, "PEM", public_key, "PEM", private_key, "PEM")

    def gen_license(self, license_file:str=None):
        """
        ライセンスファイルを生成します。
        """
        private_key = self.license_conf.get('private_key')
        license_cert = self.license_conf.get('cert_file', 'license.crt') or 'license.crt'
        license_file = license_file or self.license_conf.get('license_file', 'license.data') or 'license.data'
        encrypt_pass = self.license_conf.get('encrypt_pass')
        license_validity_days = self.license_conf.get('license_validity_days', 365) or 365
        period_start = datetime.now(tz=License._tz)
        period_end = period_start + timedelta(days=license_validity_days)
        payload = self.license_conf.get('payload', {})

        # 新しいライセンスの生成準備
        with open(license_cert, 'rb') as f:
            certificate = x509.load_pem_x509_certificate(f.read(), backend=default_backend())
        with open(private_key, 'rb') as f:
            private_key = serialization.load_pem_private_key(f.read(), None, backend=default_backend())
        # 有効期限の設定
        now = datetime.now(License._tz)
        period_start = period_start or now
        period_end = period_end or now + timedelta(minutes=10)
        # データ暗号化用のパスワードの設定
        encrypt_pass = encrypt_pass and common.hash_password(encrypt_pass, License._hash_alg) or None
        payload = payload or {}
        payload = {**dict(appcls=self.ver.__title__, ver=self.ver.__version__,
                          createdt=now.isoformat(timespec=License._timespec),
                          period_start=period_start.isoformat(timespec=License._timespec),
                          period_end=period_end.isoformat(timespec=License._timespec),
                          encrypt_pass=encrypt_pass),
                   **payload}
        lic_json = dict(sub=certificate.subject.rfc4514_string(),
                        iss=certificate.issuer.rfc4514_string(),
                        aud=f"{self.ver.__title__}-v{self.ver.__version__}",
                        exp=int(period_end.timestamp()),
                        payload=payload)
        # ライセンス情報をJWT形式で保存
        with open(license_file, 'wb') as f:
            f.write(jwt.encode(lic_json, private_key, algorithm=License._sign_alg).encode('utf-8'))

