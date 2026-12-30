from abc import abstractmethod
from cmdbox.app import common
from cmdbox.app.commons import cache, convert
from cmdbox.app.features.cli import cmdbox_web_gencert
from cryptography import x509
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization
from datetime import datetime, timedelta
from jwt.exceptions import ExpiredSignatureError
from pathlib import Path
from typing import Dict, Any, Union
from contextlib import contextmanager
import copy
import importlib
import inspect
import json
import jwt
import logging
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import zoneinfo


class License(object):
    _instance = None
    _tz = zoneinfo.ZoneInfo("Asia/Tokyo")
    _timespec = 'seconds'
    _hash_alg = 'sha256'
    _sign_alg = 'RS256'

    @staticmethod
    def getInstance(appcls=None, ver=None, language:str=None, logger:logging.Logger=None, cache_timeout:int=3600*24):
        if License._instance is not None:
            return License._instance
        try:
            # ライセンスモジュールの設定はソースコード内の値を利用する
            features_yml = Path(ver.__file__).parent / 'extensions' / 'features.yml'
            features_yml_data = common.load_yml(features_yml, nolock=True)
            license_module = features_yml_data.get('license', {}).get('license_module')
            license_mod = importlib.import_module(license_module)
            license_members = inspect.getmembers(license_mod, inspect.isclass)
            for name, cls in license_members:
                if cls is not License and issubclass(cls, License):
                    lobj = cls(appcls, ver, language, logger,
                               features_yml_data, cache_timeout=cache_timeout)
                    lobj.features_yml_data = features_yml_data
                    License._instance = lobj
                    return lobj
            return None
        except Exception as e:
            logger.error(f'Failed to load license. {e}')
            raise e

    def __init__(self, appcls, ver, language:str, logger:logging.Logger,
                 features_yml_data, cache_timeout:int=3600*24):
        self.appcls = appcls
        self.ver = ver
        self.language = language
        self.logger = logger
        self.cache = cache.MemoryCache()
        self.cache_timeout = cache_timeout
        self.license_conf = features_yml_data.get('license', {}) or {}
        self.license_conf = copy.deepcopy(self.license_conf)
        # 設定されたパスを確認し、必要に応じてアプリケーションディレクトリに変更する
        app_path = Path(f'.{self.ver.__appid__}')
        # ライセンスファイル
        license_file = self.license_conf.get('license_file', 'license.data')
        if not license_file.startswith(f'.{self.ver.__appid__}'):
            self.license_conf['license_file'] = app_path / license_file
        # ライセンス証明書ファイル
        license_cert = self.license_conf.get('license_cert', 'license.crt')
        if not license_cert.startswith(f'.{self.ver.__appid__}'):
            self.license_conf['license_cert'] = app_path / license_cert
        # 証明書ファイル
        cert_file = self.license_conf.get('cert_file', 'license.crt')
        if not cert_file.startswith(f'.{self.ver.__appid__}'):
            self.license_conf['cert_file'] = app_path / cert_file
        public_key = self.license_conf.get('public_key', 'license.pkey')
        # 公開鍵ファイル
        if not public_key.startswith(f'.{self.ver.__appid__}'):
            self.license_conf['public_key'] = app_path / public_key
        # 秘密鍵ファイル
        private_key = self.license_conf.get('private_key', 'license.key')
        if not private_key.startswith(f'.{self.ver.__appid__}'):
            self.license_conf['private_key'] = app_path / private_key

    @contextmanager
    def _process_lock(self):
        license_file = self.license_conf.get('license_file')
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

    def get_payload(self, license_data:str) -> Dict[str, Any]:
        """
        指定されたライセンスデータからペイロードを取得します。

        Args:
            license_data (str): ライセンスデータの文字列
        Returns:
            Dict[str, Any]: ライセンスのペイロード
        Raises:
            License.LicenseError: ライセンスデータが無効な場合に発生します。
        """
        try:
            parts = str(license_data).strip().split('.')
            if len(parts) < 2:
                raise License.LicenseError("Invalid license format")
            license_token = parts[1].strip()
            if not license_token:
                raise License.LicenseError("Invalid license format")
            # JWTのpayloadはbase64urlかつpadding省略されるため補完してデコードする
            license_token += '=' * (-len(license_token) % 4)
            decoded = convert.b64str2str(license_token.encode('ascii'))
            data = json.loads(decoded)
        except (ValueError, UnicodeDecodeError) as e:
            raise License.LicenseError(f"Invalid license payload encoding: {e}")
        except json.JSONDecodeError as e:
            raise License.LicenseError(f"Invalid license data: {e}")
        if not isinstance(data, dict):
            raise License.LicenseError("License data must be a JSON object")
        payload = data.get("payload", data)
        if not isinstance(payload, dict):
            raise License.LicenseError("Payload in license data must be a JSON object")
        return payload

    @abstractmethod
    def load_license(self) -> Dict[str, Any]:
        """
        ライセンスファイルを読み込みます。
        Returns:
            Dict[str, Any]: ライセンスに含まれるデータ
        """
        raise NotImplementedError('load_license method must be implemented by subclass')

    def load_cert(self) -> x509.Certificate:
        """
        証明書を読み込みます。
        Returns:
            x509.Certificate: 読み込まれた証明書
        """
        certificate = self.cache.get('certificate')
        if certificate is not None:
            return certificate
        cert_file = self.license_conf.get('cert_file')
        with open(cert_file, 'rb') as f:
            certificate = x509.load_pem_x509_certificate(f.read(), backend=default_backend())
        self.cache.set('certificate', certificate, self.cache_timeout)
        return certificate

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

    def encrypt_dict(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        辞書データを暗号化します。
        Args:
            data (Dict[str, Any]): 暗号化する辞書データ
        Returns:
            Dict[str, Any]: 暗号化された辞書データ
        """
        encrypted_data = dict(encrypted_data=self.encrypt(common.to_str(data)))
        return encrypted_data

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

    def decrypt_dict(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        辞書データを復号化します。
        Args:
            data (Dict[str, Any]): 復号化する辞書データ
        Returns:
            Dict[str, Any]: 復号化された辞書データ
        """
        if 'encrypted_data' not in data:
            return data
        decrypted_data = json.loads(self.decrypt(data['encrypted_data']))
        return decrypted_data

    def gen_cert(self):
        """
        秘密鍵と公開鍵証明書を生成します。
        """
        public_key = self.license_conf.get('public_key')
        private_key = self.license_conf.get('private_key')
        cert_file = self.license_conf.get('cert_file')
        cert_issuer = self.license_conf.get('cert_issuer', self.ver.__appid__) or self.ver.__appid__
        cert_subject = self.license_conf.get('cert_subject', self.ver.__appid__) or self.ver.__appid__
        cert_validity_days = self.license_conf.get('cert_validity_days', 365) or 365

        if not Path(cert_file).exists():
            gencert = cmdbox_web_gencert.WebGencert(self.appcls, self.ver, self.language)
            gencert.gen_cert(self.logger, cert_issuer, cert_subject, cert_subject, cert_validity_days,
                            cert_file, "PEM", public_key, "PEM", private_key, "PEM")

    def gen_license(self, license_file:str=None, payload:Dict[str, Any]=None) -> Dict[str, Any]:
        """
        ライセンスファイルを生成します。
        Args:
            license_file (str, optional): 生成するライセンスファイルのパス。指定しない場合は設定から取得。
            payload (Dict[str, Any], optional): ライセンスのペイロード。指定しない場合は設定から取得。

        Returns:
            Dict[str, Any]: 生成されたライセンス情報のpayloadの辞書
        """
        private_key = self.license_conf.get('private_key')
        cert_file = self.license_conf.get('cert_file')
        license_file = license_file or self.license_conf.get('license_file')
        license_cert = self.license_conf.get('license_cert')
        encrypt_pass = self.license_conf.get('encrypt_pass')
        license_validity_days = self.license_conf.get('license_validity_days', 365) or 365
        period_start = datetime.now(tz=License._tz)
        period_end = period_start + timedelta(days=license_validity_days)
        payload = payload or self.license_conf.get('payload', {}) or {}
        machine_info = payload.get('machine_info')
        machine_hashes = payload.get('machine_hashes')

        # 新しいライセンスの生成準備
        with open(cert_file, 'rb') as f:
            certificate = x509.load_pem_x509_certificate(f.read(), backend=default_backend())
        with open(private_key, 'rb') as f:
            private_key = serialization.load_pem_private_key(f.read(), None, backend=default_backend())
        # 有効期限の設定
        now = datetime.now(License._tz)
        period_start = period_start or now
        period_end = period_end or now + timedelta(minutes=10)
        # データ暗号化用のパスワードの設定
        encrypt_pass = encrypt_pass and common.hash_password(encrypt_pass, License._hash_alg) or None
        payload = {**dict(appcls=self.ver.__title__, ver=self.ver.__version__,
                          createdt=now.isoformat(timespec=License._timespec),
                          period_start=period_start.isoformat(timespec=License._timespec),
                          period_end=period_end.isoformat(timespec=License._timespec),
                          encrypt_pass=encrypt_pass),
                   **payload}
        machine_info = machine_info or self.collect_fingerprint_components()
        _mh = self.component_hashes(machine_info)
        # 指定されたマシンハッシュが計算されたハッシュと一致するか確認
        if machine_hashes and not all(k in _mh and machine_hashes[k] == _mh[k] for k in machine_hashes):
            raise License.LicenseError("Provided machine_hashes do not match the computed machine hashes.")
        machine_hashes = machine_hashes or _mh
        payload['machine_info'] = machine_info
        payload['machine_hashes'] = machine_hashes
        lic_json = dict(sub=certificate.subject.rfc4514_string(),
                        iss=certificate.issuer.rfc4514_string(),
                        aud=f"{self.ver.__title__}-v{self.ver.__version__}",
                        exp=int(period_end.timestamp()),
                        payload=payload)
        # ライセンス情報をJWT形式で保存
        with open(license_file, 'wb') as f:
            f.write(jwt.encode(lic_json, private_key, algorithm=License._sign_alg).encode('utf-8'))
        # 署名で使用した証明書を保存
        with open(license_cert, 'wb') as f:
            f.write(certificate.public_bytes(serialization.Encoding.PEM))
        return payload

    def _run_cmd(self, args: list[str], timeout:float=3.0) -> Union[str, None]:
        """
        指定されたコマンドを実行し、標準出力を取得します。

        Args:
            args (list[str]): 実行するコマンドと引数のリスト。
            timeout (float): コマンドのタイムアウト時間（秒）。
        Returns:
            str | None: コマンドの標準出力（空文字列の場合は None）、実行できない場合も None。
        """
        if not shutil.which(args[0]):
            return None
        try:
            out = subprocess.check_output(
                args,
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=timeout,
            )
            text = out.strip()
            return text or None
        except (OSError, subprocess.SubprocessError):
            return None

    def get_hostname(self) -> Union[str, None]:
        """
        ホスト名を取得します。

        Returns:
            str | None: ホスト名（小文字）または取得できない場合は None。
        """
        # キャッシュから取得を試みる
        if self.cache.exists("hostname"):
            return self.cache.get("hostname")
        # ホスト名を取得
        name = platform.node() or socket.gethostname()
        name = name.strip().lower() or None
        self.cache.set("hostname", name, self.cache_timeout)
        return name

    def get_machine_guid(self) -> Union[str, None]:
        """
        マシン固有のGUIDを取得します。

        Returns:
            str | None: マシンGUIDまたは取得できない場合は None。
        """
        # キャッシュから取得を試みる
        if self.cache.exists("machine_guid"):
            return self.cache.get("machine_guid")
        sys_name = platform.system().lower()
        if sys_name == "windows":
            try:
                import winreg
                with winreg.OpenKey(
                    winreg.HKEY_LOCAL_MACHINE,
                    r"SOFTWARE\Microsoft\Cryptography",
                ) as key:
                    val, _ = winreg.QueryValueEx(key, "MachineGuid")
                    val = str(val).strip().lower() or None
                    self.cache.set("machine_guid", val, self.cache_timeout)
                    return val
            except OSError:
                self.cache.set("machine_guid", None, self.cache_timeout)
                return None
        if sys_name == "linux":
            for p in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
                path = Path(p)
                if path.is_file():
                    val = path.read_text(encoding="utf-8", errors="ignore").strip().lower()
                    if val:
                        self.cache.set("machine_guid", val, self.cache_timeout)
                        return val
            self.cache.set("machine_guid", None, self.cache_timeout)
            return None
        if sys_name == "darwin":
            out = self._run_cmd(["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"])
            if out:
                m = re.search(r'"IOPlatformUUID"\s*=\s*"([^"]+)"', out)
                if m:
                    val = m.group(1).strip().lower()
                    self.cache.set("machine_guid", val, self.cache_timeout)
                    return val
        self.cache.set("machine_guid", None, self.cache_timeout)
        return None

    def get_disk_uuid(self) -> Union[str, None]:
        """
        システムディスクの UUID を取得する

        Returns:
            Union[str, None]: システムディスクの UUID または None
        """
        if self.cache.exists("disk_uuid"):
            return self.cache.get("disk_uuid")
        sys_name = platform.system().lower()
        if sys_name == "windows":
            # PowerShell (CIM) でシステムドライブ（C:）のパーティション/ディスクUUID相当を取得
            ps = (
                "$part = Get-CimInstance Win32_LogicalDisk -Filter \"DeviceID='C:'\" "
                "| Get-CimAssociatedInstance -ResultClassName Win32_DiskPartition; "
                "$disk = $part | Get-CimAssociatedInstance -ResultClassName Win32_DiskDrive; "
                "[PSCustomObject]@{PartUuid=$part.UUID;Serial=$disk.SerialNumber} | ConvertTo-Json -Compress"
            )
            out = self._run_cmd(["powershell", "-NoProfile", "-Command", ps], timeout=5.0)
            if out:
                try:
                    data = json.loads(out)
                    part_uuid = (data.get("PartUuid") or "").strip().lower()
                    serial = (data.get("Serial") or "").strip().lower()
                    if part_uuid or serial:
                        val = f"{part_uuid}:{serial}"
                        self.cache.set("disk_uuid", val, self.cache_timeout)
                        return val
                except json.JSONDecodeError:
                    pass
            self.cache.set("disk_uuid", None, self.cache_timeout)
            return None
        if sys_name == "linux":
            # ルート(/)が載るブロックデバイスの UUID / PARTUUID を取得
            src = self._run_cmd(["findmnt", "-n", "-o", "SOURCE", "/"])
            if src:
                uuid = self._run_cmd(["blkid", "-s", "UUID", "-o", "value", src])
                if uuid:
                    val = uuid.lower()
                    self.cache.set("disk_uuid", val, self.cache_timeout)
                    return val
            # 代替: /dev/disk/by-uuid からシンボリックリンク照合
            by_uuid = Path("/dev/disk/by-uuid")
            if by_uuid.is_dir() and src:
                real_src = str(Path(src).resolve())
                for entry in by_uuid.iterdir():
                    if str(entry.resolve()) == real_src:
                        val = entry.name.lower()
                        self.cache.set("disk_uuid", val, self.cache_timeout)
                        return val
            self.cache.set("disk_uuid", None, self.cache_timeout)
            return None
        if sys_name == "darwin":
            out = self._run_cmd(["diskutil", "info", "/"])
            if out:
                for key in ("Volume UUID", "Disk / Partition UUID"):
                    m = re.search(rf"{re.escape(key)}:\s*([A-Fa-f0-9-]+)", out)
                    if m:
                        val = m.group(1).strip().lower()
                        self.cache.set("disk_uuid", val, self.cache_timeout)
                        return val
        self.cache.set("disk_uuid", None, self.cache_timeout)
        return None

    def get_cpu_generation_info(self) -> Dict[str, Union[str, None]]:
        """
        CPU の世代情報を取得する

        Returns:
            Dict[str, Union[str, None]]: CPU のブランド名、ファミリ/モデル情報、世代ヒントを含む辞書
        """
        if self.cache.get("cpu_generation_info"):
            return self.cache.get("cpu_generation_info")
        sys_name = platform.system().lower()
        brand: str | None = None
        family_model: str | None = None
        if sys_name == "windows":
            try:
                import winreg
                with winreg.OpenKey(
                    winreg.HKEY_LOCAL_MACHINE,
                    r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
                ) as key:
                    brand, _ = winreg.QueryValueEx(key, "ProcessorNameString")
                    brand = re.sub(r"\s+", " ", str(brand)).strip()
                    ident, _ = winreg.QueryValueEx(key, "Identifier")
                    family_model = str(ident).strip()
            except OSError:
                pass
        elif sys_name == "linux":
            cpuinfo = Path("/proc/cpuinfo")
            if cpuinfo.is_file():
                text = cpuinfo.read_text(encoding="utf-8", errors="ignore")
                m_name = re.search(r"^model name\s*:\s*(.+)$", text, re.M)
                if m_name:
                    brand = re.sub(r"\s+", " ", m_name.group(1)).strip()
                fam = re.search(r"^cpu family\s*:\s*(.+)$", text, re.M)
                mod = re.search(r"^model\s*:\s*(.+)$", text, re.M)
                step = re.search(r"^stepping\s*:\s*(.+)$", text, re.M)
                parts = [
                    f"family={fam.group(1).strip()}" if fam else None,
                    f"model={mod.group(1).strip()}" if mod else None,
                    f"stepping={step.group(1).strip()}" if step else None,
                ]
                joined = ",".join(p for p in parts if p)
                family_model = joined or None
        elif sys_name == "darwin":
            brand = self._run_cmd(["sysctl", "-n", "machdep.cpu.brand_string"])
            fam = self._run_cmd(["sysctl", "-n", "machdep.cpu.family"])
            mod = self._run_cmd(["sysctl", "-n", "machdep.cpu.model"])
            parts = [
                f"family={fam}" if fam else None,
                f"model={mod}" if mod else None,
            ]
            family_model = ",".join(p for p in parts if p) or None
        # 世代の「粗い推定」（モデル名ベース・参考値）
        gen_hint: str | None = None
        if brand:
            # 例: Intel Core i7-13700H -> 13th, Core Ultra 7 155H -> Series 1
            m_intel = re.search(r"\b(?:i[3579]|Ultra\s+[3579])-(\d{2})\d{3}", brand)
            if m_intel:
                gen_hint = f"intel-gen-{m_intel.group(1)}"
            else:
                # 例: AMD Ryzen 7 7840HS -> 7000系
                m_amd = re.search(r"\bRyzen\s+(?:AI\s+)?[3579]\s+(\d)\d{3}", brand)
                if m_amd:
                    gen_hint = f"amd-ryzen-{m_amd.group(1)}000"
                elif "Apple M" in brand:
                    gen_hint = brand
        val = dict(brand=brand, family_model=family_model, gen_hint=gen_hint,)
        self.cache.set("cpu_generation_info", val, self.cache_timeout)
        return val

    def collect_fingerprint_components(self) -> Dict[str, Any]:
        """
        システムのフィンガープリント構成要素を収集する

        Returns:
            Dict[str, Any]: OS、アーキテクチャ、ホスト名、マシン GUID、ディスク UUID、CPU 情報を含む辞書
        """
        cpu = self.get_cpu_generation_info()
        val = dict(
            os=platform.system().lower(),
            arch=platform.machine().lower(),
            hostname=self.get_hostname(),
            machine_guid=self.get_machine_guid(),
            disk_uuid=self.get_disk_uuid(),
            cpu_brand=cpu["brand"],
            cpu_family_model=cpu["family_model"],
            cpu_gen_hint=cpu["gen_hint"],
        )
        return val

    def component_hashes(self, fingerprint:Dict[str, Any]) -> Dict[str, str]:
        """
        指定されたフィンガープリント構成要素からハッシュ値を生成する

        Args:
            fingerprint (Dict[str, Any]): フィンガープリント構成要素の辞書
        Returns:
            Dict[str, str]: 指定されたキーに対応するハッシュ値の辞書
        """
        keys = ("machine_guid", "disk_uuid", "hostname", "cpu_family_model")
        hashes: dict[str, str] = {}
        for k in keys:
            val = fingerprint.get(k)
            if val:
                raw = f"{self.ver.__title__}:{self.ver.__version__}:{fingerprint['os']}:{k}:{val}"
                hashes[k] = common.hash_password(raw, "sha256")
        return hashes
