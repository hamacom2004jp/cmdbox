from cmdbox.app import common, client, feature, filer
from cmdbox.app.commons import convert, limiter, redis_client, resdata, validator
from cmdbox.app.options import Options
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import logging
import json
import pydantic


class ClientFileDownload(feature.OneshotEdgeFeature, validator.Validator, limiter.LimitedFeature):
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
        return 'file_download'
    
    def get_option(self):
        """
        この機能のオプションを返します

        Returns:
            Dict[str, Any]: オプション
        """
        return dict(
            use_redis=self.USE_REDIS_MEIGHT, nouse_webmode=False, use_agent=True,
            description_ja="サーバー側のデータフォルダ配下のファイルをダウンロードします。",
            description_en="Download a file under the data folder on the server.",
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
                     test_true={"server":"/file_server",
                                "client":"/file_client",
                                "current":"/file_current"}),
                dict(opt="fwpath", type=Options.T_FILE, default=None, required=True, multi=True, hide=False, choice=None, web="mask",
                     description_ja="指定したパスが範囲外であるかどうかを判定するパスを指定します。このパスの配下でない場合エラーにします。",
                     description_en="Specify the path to determine whether the specified path is out of bounds. If it is not under this path, it will result in an error.",),
                dict(opt="rjpath", type=Options.T_FILE, default=None, required=False, multi=True, hide=False, choice=None, web="mask",
                     description_ja="指定したパスが要求されたパスにマッチする場合、アクセスが拒否されます。正規表現として解釈します。",
                     description_en="If the specified path matches the requested path, access will be denied. Interpreted as a regular expression."),
                dict(opt="etag", type=Options.T_STR, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="ETagを指定します。サーバー側でファイルのETagと一致する場合、ファイルコンテンツはダウンロードされずに空が返されます。",
                     description_en="Specify the ETag. If the ETag matches the file's ETag on the server, the file content will not be downloaded and an empty response will be returned."),
                dict(opt="scope", type=Options.T_STR, default="client", required=True, multi=False, hide=False, choice=["client", "current", "server"],
                     description_ja="スコープを指定します。`client` はクライアント側、`server` はサーバー側です。`current` は実行時ディレクトリです。",
                     description_en="Specify the scope. `client` refers to the client side, and `server` refers to the server side. `current` refers to the current directory.",),
                dict(opt="rpath", type=Options.T_STR, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="リクエストパスを指定します。この値は何もせずそのままレスポンスに含めて返されます。",
                     description_en="Specifies the request path. This value is returned in the response without any modification."),
                dict(opt="download_file", type=Options.T_FILE, default=None, required=False, multi=False, hide=False, choice=None, fileio="out",
                     description_ja="クライアントの保存先パスを指定します。",
                     description_en="Specify the destination path of the client.",
                     test_true={"server":"upload/dog.jpg"}),
                dict(opt="img_thumbnail", type=Options.T_FLOAT, default=0.0, required=False, multi=False, hide=True, choice=None,
                     description_ja="対象が画像だった場合のサムネイルのピクセル単位のサイズを指定します。",
                     description_en="Specifies the size in pixels of the thumbnail if the subject is an image."),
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
        if args.etag is not None and args.download_file is not None:
            msg = dict(warn=f"Cannot specify both --etag and --download_file options.")
            return self.RESP_WARN, msg, None
        cl = client.Client(logger, redis_host=args.host, redis_port=args.port, redis_password=args.password, svname=args.svname)

        client_data = Path(str(args.client_data).replace('"','')) if args.client_data is not None else None
        download_file = Path(str(args.download_file).replace('"','')) if args.download_file is not None else None
        if common.get_common_value('webcall', False) and download_file is not None:
            if download_file.is_absolute():
                msg = dict(warn=f"Absolute paths are not allowed for --download_file in webcall: {download_file}")
                return self.RESP_WARN, msg, cl
            if client_data is not None:
                is_safe, error_msg = validator.Validator.validate_safe_path(client_data, str(download_file))
                if not is_safe:
                    msg = dict(warn=error_msg)
                    return self.RESP_WARN, msg, cl
                download_file = (client_data / download_file)
        fwpaths = [str(p).replace('"','') for p in args.fwpath] if args.fwpath is not None else ["/"]
        rjpaths = [str(p).replace('"','') for p in args.rjpath] if args.rjpath is not None else []
        ret = cl.file_download(str(args.svpath).replace('"',''), download_file, scope=args.scope, client_data=client_data,
                               fwpaths=fwpaths, rjpaths=rjpaths,
                               meta_chk=self.meta_chk, meta=args.meta,
                               etag=args.etag, rpath=args.rpath, img_thumbnail=args.img_thumbnail,
                               retry_count=args.retry_count, retry_interval=args.retry_interval, timeout=args.timeout)
        if 'success' not in ret:
            return self.RESP_WARN, ret, cl
        return self.RESP_SUCCESS, ret, cl

    def output_schema(self) -> type:
        class Data(resdata.Data):
            name: Union[str, None] = pydantic.Field(default=None, description="名前")
            data: Union[str, None] = pydantic.Field(default=None, description="処理結果のデータ")
            mime_type: Union[str, None] = pydantic.Field(default=None, description="MIMEタイプ")
            etag: Union[str, None] = pydantic.Field(default=None, description="ETag")
            not_modified: Union[bool, None] = pydantic.Field(default=None, description="未更新フラグ")
            meta: Union[Dict[str, Any], None] = pydantic.Field(default=None, description="メタデータ")
            rpath: Union[str, Path, None] = pydantic.Field(default=None, description="リクエストパス")
            svpath: Union[str, Path, None] = pydantic.Field(default=None, description="サーバーパス")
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
        fwpaths = payload.get("fwpaths")
        rjpaths = payload.get("rjpaths")
        meta_chk = payload.get("meta_chk")
        meta = payload.get("meta")
        etag = payload.get("etag")
        img_thumbnail = payload.get("img_thumbnail", 0.0)
        if img_thumbnail == 'None':
            img_thumbnail = 0.0
        else:
            img_thumbnail = float(img_thumbnail)
        st = self.file_download(msg[1], svpath, img_thumbnail, fwpaths, rjpaths, meta_chk, meta,
                                etag, data_dir, logger, redis_cli, sessions)
        return st

    def file_download(self, reskey:str, current_path:str, img_thumbnail:float,
                      fwpaths:List[str], rjpaths:List[str],
                      meta_chk:bool, meta:Dict[str, Any], etag:str,
                      data_dir:Path, logger:logging.Logger, redis_cli:redis_client.RedisClient, sessions:Dict[str, Dict[str, Any]]) -> int:
        """
        ファイルをダウンロードする

        Args:
            reskey (str): レスポンスキー
            current_path (str): ファイルパス
            fwpaths (List[str]): 範囲内かどうかを示すパスのリスト
            rjpaths (List[str]): 範囲外かどうかを示すパスのリスト
            meta_chk (bool): .metaディレクトリのチェックを行うかどうか
            meta (Dict[str, Any]): メタデータ
            img_thumbnail (float, optional): サムネイルサイズ. Defaults to 0.0.
            etag (str, optional): ETag. Defaults to None.
            data_dir (Path): データディレクトリ
            logger (logging.Logger): ロガー
            redis_cli (redis_client.RedisClient): Redisクライアント
            sessions (Dict[str, Dict[str, Any]]): セッション情報

        Returns:
            int: レスポンスコード
        """
        try:
            f = filer.Filer(data_dir, logger)
            rescode, msg = f.file_download(current_path, img_thumbnail, fwpaths=fwpaths, rjpaths=rjpaths, meta_chk=meta_chk, meta=meta, etag=etag)
            redis_cli.rpush(reskey, msg)
            return rescode
        except Exception as e:
            logger.warning(f"Failed to download file: {e}", exc_info=True)
            redis_cli.rpush(reskey, dict(warn=f"Failed to download file: {e}"))
            return self.RESP_WARN


