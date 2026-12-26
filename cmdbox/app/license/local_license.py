from cmdbox.app import common
from cmdbox.app.commons import cache
from cmdbox.app.license.license import License
from cmdbox.app import common
from cryptography import x509
from cryptography.hazmat.backends import default_backend
from pathlib import Path
from typing import Dict, Any, Union
import jwt
import logging


class LocalLicense(License):
    def __init__(self, appcls, ver, language:str, logger:logging.Logger):
        super().__init__(appcls, ver, language, logger)
        self.cache = cache.MemoryCache()

    def load_license(self) -> Dict[str, Any]:
        """
        ライセンスファイルを読み込みます。
        Returns:
            Dict[str, Any]: ライセンスに含まれるデータ
        """
        license_file = self.license_conf.get('license_file', 'license.data') or 'license.data'
        license_cert = self.license_conf.get('cert_file', 'license.crt') or 'license.crt'
        if isinstance(license_file, str):
            license_file = Path(license_file)
        lic_data = self.cache.get('lic_data')
        if not lic_data:
            with open(license_file, 'rb') as f:
                lic_data = f.read()
                self.cache.set('lic_data', lic_data, 3600*24)
        if isinstance(license_cert, str):
            license_cert = Path(license_cert)
        certificate = self.cache.get('certificate')
        public_key = self.cache.get('public_key')
        if not certificate or not public_key:
            with open(license_cert, 'rb') as f:
                certificate = x509.load_pem_x509_certificate(f.read(), backend=default_backend())
                public_key = certificate.public_key()
                self.cache.set('certificate', certificate, 3600*24)
                self.cache.set('public_key', public_key, 3600*24)
        payload = jwt.decode(lic_data, public_key, algorithms=[License._sign_alg],
                          subject=certificate.subject.rfc4514_string(),
                          issuer=certificate.issuer.rfc4514_string(),
                          audience=f"{self.ver.__title__}-v{self.ver.__version__}",
                          options={
                              'verify_sub': True,
                              'verify_iss': True,
                              'verify_aud': False})
        self.payload = payload
        return payload

    def verify_encrypt_pass(self, encrypt_pass:str) -> bool:
        """
        暗号化パスワードがライセンスのものと一致するかを検証します。
        Args:
            encrypt_pass (str): データ暗号化用のパスワード
        Returns:
            bool: パスワードが正しい場合はTrue、そうでない場合はFalse
        """
        if not self.payload:
            raise ValueError('No license loaded')
        nested_payload = self.payload.get('payload', {})
        if not isinstance(nested_payload, dict):
            raise ValueError('Invalid nested payload')
        return common.hash_password(encrypt_pass, License._hash_alg) == nested_payload.get('encrypt_pass')

    def encrypt(self, str_data:str) -> str:
        """
        文字列データを暗号化します。
        Args:
            str_data (str): 暗号化する文字列データ
        Returns:
            str: 暗号化された文字列データ
        """
        if not self.payload:
            raise ValueError('No license loaded')
        nested_payload = self.payload.get('payload', {})
        if not isinstance(nested_payload, dict):
            raise ValueError('Invalid nested payload')
        return common.encrypt(str_data, nested_payload.get('encrypt_pass'))

    def decrypt(self, str_data:str) -> str:
        """
        文字列データを復号化します。
        Args:
            str_data (str): 復号化する文字列データ
        Returns:
            str: 復号化された文字列データ
        """
        if not self.payload:
            raise ValueError('No license loaded')
        nested_payload = self.payload.get('payload', {})
        if not isinstance(nested_payload, dict):
            raise ValueError('Invalid nested payload')
        return common.decrypt(str_data, nested_payload.get('encrypt_pass'))

