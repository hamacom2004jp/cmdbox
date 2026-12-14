from cmdbox.app import common, client, feature, filer
from cmdbox.app.commons import cache, convert, limiter, redis_client, resdata, validator
from cmdbox.app.options import Options
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import logging
import json
import pydantic
import unicodedata
import os


class ClientFileUpload(feature.UnsupportEdgeFeature, validator.Validator, limiter.LimitedFeature):
    def __init__(self, appcls, ver, language=None, meta_chk=True):
        super().__init__(appcls, ver, language)
        self.meta_chk = meta_chk

    def get_mode(self) -> Union[str, List[str]]:
        """
        この機能のモードを返します

        Returns:
            Union[str, List[str]]: モード
        """
        return 'client'

    def get_cmd(self):
        """
        この機能のコマンドを返します

        Returns:
            str: コマンド
        """
        return 'file_upload'

    def get_option(self):
        """
        この機能のオプションを返します

        Returns:
            Dict[str, Any]: オプション
        """
        return dict(
            use_redis=self.USE_REDIS_MEIGHT, nouse_webmode=False, use_agent=True,
            description_ja="データフォルダ配下にファイルをアップロードします。",
            description_en="Upload a file under the data folder.",
            choice=[
                dict(opt="host", type=Options.T_STR, default=self.default_host, required=True, multi=False, hide=True, choice=None, web="mask",
                     description_ja="Redisサーバーのサービスホストを指定します。",
                     description_en="Specify the service host of the Redis server."),
                dict(opt="port", type=Options.T_INT, default=self.default_port, required=True, multi=False, hide=True, choice=None, web="mask",
                     description_ja="Redisサーバーのサービスポートを指定します。",
                     description_en="Specify the service port of the Redis server."),
                dict(opt="password", type=Options.T_PASSWD, default=self.default_pass, required=True, multi=False, hide=True, choice=None, web="mask",
                     description_ja="Redisサーバーのアクセスパスワード(任意)を指定します。省略時は `password` を使用します。",
                     description_en="Specify the access password of the Redis server (optional). If omitted, `password` is used."),
                dict(opt="svname", type=Options.T_STR, default=self.default_svname, required=True, multi=False, hide=True, choice=None, web="readonly",
                     description_ja="サーバーのサービス名を指定します。省略時は `server` を使用します。",
                     description_en="Specify the service name of the inference server. If omitted, `server` is used."),
                dict(opt="svpath", type=Options.T_FILE, default="/", required=True, multi=False, hide=False, choice=None,
                     description_ja="サーバーのデータフォルダ以下のパスを指定します。",
                     description_en="Specify the directory path to get the list of files.",
                     test_true={"server":"/file_server/upload",
                                "client":"/file_client/upload",
                                "current":"/file_current/upload"}),
                dict(opt="fwpath", type=Options.T_FILE, default=None, required=True, multi=True, hide=False, choice=None, web="mask",
                     description_ja="指定したパスが範囲外であるかどうかを判定するパスを指定します。このパスの配下でない場合エラーにします。",
                     description_en="Specify the path to determine whether the specified path is out of bounds. If it is not under this path, it will result in an error.",),
                dict(opt="rjpath", type=Options.T_FILE, default=None, required=False, multi=True, hide=False, choice=None, web="mask",
                     description_ja="指定したパスが要求されたパスにマッチする場合、アクセスが拒否されます。正規表現として解釈します。",
                     description_en="If the specified path matches the requested path, access will be denied. Interpreted as a regular expression."),
                dict(opt="lmpath", type=Options.T_DIR, default=None, required=False, multi=True, hide=False, choice=None, web="mask",
                     description_ja="svpathで指定されたパスにマッチする場合、このパスの配下のサイズを計算します。limiterのregistrationsに反映されます。",
                     description_en="If the specified path matches the svpath, the size under this path is calculated. Reflected in the limiter's registrations."),
                dict(opt="scope", type=Options.T_STR, default="client", required=True, multi=False, hide=False, choice=["client", "current", "server"],
                     description_ja="スコープを指定します。`client` はクライアント側、`server` はサーバー側です。`current` は実行時ディレクトリです。",
                     description_en="Specify the scope. `client` refers to the client side, and `server` refers to the server side. `current` refers to the current directory.",),
                dict(opt="upload_file", type=Options.T_FILE, default=None, required=False, multi=False, hide=False, choice=None, fileio="in",
                     description_ja="クライアントのアップロード元パスを指定します。",
                     description_en="Specify the source path of the client.",
                     test_true={"server":"tests/dog.jpg"}),
                dict(opt="mkdir", type=Options.T_BOOL, default=False, required=False, multi=False, hide=True, choice=[True, False],
                     description_ja="中間フォルダがない場合作成します。",
                     description_en="If there is no in between folder, create one.",
                     test_true={"server":True}),
                dict(opt="overwrite", type=Options.T_BOOL, default=False, required=False, multi=False, hide=True, choice=[True, False],
                     description_ja="アップロード先に存在していても上書きします。",
                     description_en="Overwrites the file even if it exists at the upload destination."),
                dict(opt="meta", type=Options.T_DICT, default=None, required=False, multi=True, hide=False, choice=None,
                     description_ja="メタデータを指定します。",
                     description_en="Specify the metadata."),
                dict(opt="retry_count", type=Options.T_INT, default=3, required=False, multi=False, hide=True, choice=None,
                     description_ja="Redisサーバーへの再接続回数を指定します。0以下を指定すると永遠に再接続を行います。",
                     description_en="Specifies the number of reconnections to the Redis server.If less than 0 is specified, reconnection is forever."),
                dict(opt="retry_interval", type=Options.T_INT, default=5, required=False, multi=False, hide=True, choice=None,
                     description_ja="Redisサーバーに再接続までの秒数を指定します。",
                     description_en="Specifies the number of seconds before reconnecting to the Redis server."),
                dict(opt="timeout", type=Options.T_INT, default="15", required=False, multi=False, hide=True, choice=None,
                     description_ja="サーバーの応答が返ってくるまでの最大待ち時間を指定。",
                     description_en="Specify the maximum waiting time until the server responds."),
            ]
        )

    @limiter.apprun_check_limit
    @validator.apprun_check
    def apprun(self, logger:logging.Logger, args:argparse.Namespace, tm:float, pf:List[Dict[str, float]]=[]) -> Tuple[int, Dict[str, Any], Any]:
        """
        この機能の実行を行います

        Args:
            logger (logging.Logger): ロガー
            args (argparse.Namespace): 引数
            tm (float): 実行開始時間
            pf (List[Dict[str, float]]): 呼出元のパフォーマンス情報

        Returns:
            Tuple[int, Dict[str, Any], Any]: 終了コード, 結果, オブジェクト
        """
        cl = client.Client(logger, redis_host=args.host, redis_port=args.port, redis_password=args.password, svname=args.svname)

        client_data = Path(str(args.client_data).replace('"','')) if args.client_data is not None else None
        upload_file = unicodedata.normalize('NFC', args.upload_file) if args.upload_file is not None else None
        upload_file = Path(str(upload_file).replace('"','')) if upload_file is not None else None
        if common.get_common_value('webcall', False) and upload_file is not None:
            if upload_file.is_absolute():
                msg = dict(warn=f"Absolute paths are not allowed for --upload_file in webcall: {upload_file}")
                return self.RESP_WARN, msg, cl
            if client_data is not None:
                is_safe, error_msg = validator.Validator.validate_safe_path(client_data, str(upload_file))
                if not is_safe:
                    msg = dict(warn=error_msg)
                    return self.RESP_WARN, msg, cl
                upload_file = (client_data / upload_file)
        fwpaths = [str(p).replace('"','') for p in args.fwpath] if args.fwpath is not None else ["/"]
        rjpaths = [str(p).replace('"','') for p in args.rjpath] if args.rjpath is not None else []
        lmpaths = [str(p).replace('"','') for p in args.lmpath] if args.lmpath is not None else []
        ret = cl.file_upload(str(args.svpath).replace('"',''), upload_file, scope=args.scope, client_data=client_data,
                             fwpaths=fwpaths, rjpaths=rjpaths, lmpaths=sorted(lmpaths, reverse=True),
                             meta_chk=self.meta_chk, meta=args.meta, mkdir=args.mkdir, overwrite=args.overwrite,
                             retry_count=args.retry_count, retry_interval=args.retry_interval, timeout=args.timeout)
        if 'success' not in ret:
            return self.RESP_WARN, ret, cl
        if type(ret.get('success', None)) is str:
            ret['success'] = dict(data=ret['success'])
        return self.RESP_SUCCESS, ret, cl

    def output_schema(self) -> type:
        class Data(resdata.Data):
            data: Union[str, Path, None] = pydantic.Field(default=None, description="アップロードしたファイルのパスを含むメッセージ")
        class Result(resdata.Result):
            success: Union[Data, None] = pydantic.Field(default=None, description="成功した場合の結果")
        return Result

    def is_cluster_redirect(self):
        """
        クラスター宛のメッセージの場合、メッセージを転送するかどうかを返します

        Returns:
            bool: メッセージを転送する場合はTrue
        """
        return False

    @limiter.svrun_check_limit
    def svrun(self, data_dir:Path, logger:logging.Logger, redis_cli:redis_client.RedisClient, msg:List[str],
              sessions:Dict[str, Dict[str, Any]]) -> int:
        """
        この機能のサーバー側の実行を行います

        Args:
            data_dir (Path): データディレクトリ
            logger (logging.Logger): ロガー
            redis_cli (redis_client.RedisClient): Redisクライアント
            msg (List[str]): 受信メッセージ
            sessions (Dict[str, Dict[str, Any]]): セッション情報
        
        Returns:
            int: 終了コード
        """
        payload = json.loads(convert.b64str2str(msg[2]))
        svpath = payload.get("svpath")
        file_name = payload.get("file_name")
        file_data = convert.b64str2bytes(payload.get("file_data"))
        mkdir = payload.get("mkdir")==True or payload.get("mkdir") == 'True'
        overwrite = payload.get("overwrite", False)=='True' or payload.get("overwrite", False) is True
        fwpaths = payload.get("fwpaths")
        rjpaths = payload.get("rjpaths")
        meta_chk = payload.get("meta_chk")
        meta = payload.get("meta", None)
        st = self.file_upload(msg[1], svpath, file_name, file_data, mkdir, overwrite,
                              fwpaths, rjpaths, meta_chk, meta, data_dir, logger, redis_cli, sessions)
        return st

    def apprun_registrations(self, data_dir, logger, args, msg):
        svpath = args.svpath if hasattr(args, 'svpath') else ''
        svpath = str(svpath).replace('"','').replace('\\','/').replace('//','/')
        svpath = svpath if not svpath.endswith('/') else svpath[:-1]
        lmpath = args.lmpath if hasattr(args, 'lmpath') and isinstance(args.lmpath, list) and args.lmpath else []
        if not hasattr(self, '_apprun_registrations_cache'):
            self._apprun_registrations_cache = cache.MemoryCache()
        for p in lmpath:
            if not isinstance(p, str): continue
            if not svpath.startswith(p if not p.endswith('/') else p[:-1]): continue
            p = p if not p.startswith('/') else p[1:]
            path = data_dir / p
            # キャッシュがあればそれを使用
            cached = self._apprun_registrations_cache.get(str(path))
            if cached is not None:
                return cached
            ret = self._apprun_registrations(path, logger, args, msg)
            self._apprun_registrations_cache.set(str(path), ret, 15)
            return ret
        # キャッシュがあればそれを使用
        cached = self._apprun_registrations_cache.get(str(data_dir))
        if cached is not None:
            return cached
        ret = self._apprun_registrations(data_dir, logger, args, msg)
        self._apprun_registrations_cache.set(str(data_dir), ret, 15)
        return ret

    def _apprun_registrations(self, data_dir, logger, args, msg):
        #total_size = sum(f.stat().st_size for f in data_dir.rglob('*') if f.is_file())
        total_size = 0
        try:
            if not os.path.exists(data_dir):
                return 0
            for entry in os.scandir(data_dir):
                if entry.name.endswith('.lock'):
                    continue
                if entry.is_file(follow_symlinks=False):
                    total_size += entry.stat().st_size
                elif entry.is_dir(follow_symlinks=False):
                    total_size += self._apprun_registrations(entry.path, logger, args, msg)
        except Exception as e:
            logger.warning(f"Failed to calculate total size: {e}", exc_info=True)
        return total_size

    def svrun_registrations(self, data_dir, logger, opt, msg):
        svpath = opt.get('svpath', '')
        svpath = str(svpath).replace('"','').replace('\\','/').replace('//','/')
        svpath = svpath if not svpath.endswith('/') else svpath[:-1]
        lmpaths = opt.get('lmpaths', [])
        lmpaths = lmpaths if lmpaths and isinstance(lmpaths, list) else []
        if not hasattr(self, '_svrun_registrations_cache'):
            self._svrun_registrations_cache = cache.MemoryCache()
        for p in lmpaths:
            if not isinstance(p, str): continue
            if not svpath.startswith(p if not p.endswith('/') else p[:-1]): continue
            p = p if not p.startswith('/') else p[1:]
            path = data_dir / p
            # キャッシュがあればそれを使用
            cached = self._svrun_registrations_cache.get(str(path))
            if cached is not None:
                return cached
            ret = self._svrun_registrations(data_dir / p, logger, opt, msg)
            self._svrun_registrations_cache.set(str(path), ret, 15)
            return ret
        cached = self._svrun_registrations_cache.get(str(data_dir))
        if cached is not None:
            return cached
        ret = self._svrun_registrations(data_dir, logger, opt, msg)
        self._svrun_registrations_cache.set(str(data_dir), ret, 15)
        return ret

    def _svrun_registrations(self, data_dir, logger, opt, msg):
        total_size = 0
        try:
            if not os.path.exists(data_dir):
                return 0
            for entry in os.scandir(data_dir):
                if entry.name.endswith('.lock'):
                    continue
                if entry.is_file(follow_symlinks=False):
                    total_size += entry.stat().st_size
                elif entry.is_dir(follow_symlinks=False):
                    total_size += self._svrun_registrations(entry.path, logger, opt, msg)
        except Exception as e:
            logger.warning(f"Failed to calculate total size: {e}", exc_info=True)
        return total_size

    def file_upload(self, reskey:str, current_path:str, file_name:str, file_data:bytes, mkdir:bool, overwrite:bool,
                    fwpaths:List[str], rjpaths:List[str], meta_chk:bool, meta:Dict[str, Any],
                    data_dir:Path, logger:logging.Logger, redis_cli:redis_client.RedisClient, sessions:Dict[str, Dict[str, Any]]) -> int:
        """
        ファイルをアップロードする

        Args:
            reskey (str): レスポンスキー
            current_path (str): ファイルパス
            file_name (str): ファイル名
            file_data (bytes): ファイルデータ
            mkdir (bool): ディレクトリを作成するかどうか
            overwrite (bool): 上書きするかどうか
            fwpaths (List[str]): 範囲内パスのリスト
            rjpaths (List[str]): 範囲外パスのリスト
            meta_chk (bool): .metaディレクトリのチェックを行うかどうか
            meta (Dict[str, Any]): メタデータ
            data_dir (Path): データディレクトリ
            logger (logging.Logger): ロガー
            redis_cli (redis_client.RedisClient): Redisクライアント
            sessions (Dict[str, Dict[str, Any]]): セッション情報

        Returns:
            int: レスポンスコード
        """
        try:
            f = filer.Filer(data_dir, logger)
            rescode, msg = f.file_upload(current_path, file_name, file_data, mkdir, overwrite, fwpaths, rjpaths, meta_chk, meta)
            redis_cli.rpush(reskey, msg)
            return rescode
        except Exception as e:
            logger.warning(f"Failed to upload file: {e}", exc_info=True)
            redis_cli.rpush(reskey, dict(warn=f"Failed to upload file: {e}"))
            return self.RESP_WARN
