from cmdbox.app import common, client, feature
from cmdbox.app.commons import cache, convert, redis_client, resdata, validator
from cmdbox.app.options import Options
from cmdbox.app.features.cli import cmdbox_tts_say
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import logging
import pydantic


class TtsList(feature.UnsupportEdgeFeature, validator.Validator):

    def get_mode(self) -> Union[str, List[str]]:
        """
        この機能のモードを返します

        Returns:
            Union[str, List[str]]: モード
        """
        return 'tts'

    def get_cmd(self):
        """
        この機能のコマンドを返します

        Returns:
            str: コマンド
        """
        return 'list'
    
    def get_option(self):
        """
        この機能のオプションを返します

        Returns:
            Dict[str, Any]: オプション
        """
        return dict(
            use_redis=self.USE_REDIS_MEIGHT, nouse_webmode=False, use_agent=True,
            description_ja="Text-to-Speech(TTS)エンジンのリストを取得します。",
            description_en="Lists the Text-to-Speech (TTS) engines.",
            choice=[
                dict(opt="tts_engine", type=Options.T_STR, default="voicevox", required=True, multi=False, hide=False,
                     choice=["", "voicevox"],
                     description_ja="使用するTTSエンジンを指定します。",
                     description_en="Specify the TTS engine to use."),
            ]
        )

    @cache.async_apprun_cache
    @validator.async_apprun_check
    async def apprun(self, logger:logging.Logger, args:argparse.Namespace, tm:float, pf:List[Dict[str, float]]=[]) -> Tuple[int, Dict[str, Any], Any]:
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
        tts_engine_b64 = convert.str2b64str(args.tts_engine)
        cl = client.Client(logger, redis_host=args.host, redis_port=args.port, redis_password=args.password, svname=args.svname)
        ret = await cl.redis_cli.asend_cmd(self.get_svcmd(), [tts_engine_b64],
                                           retry_count=args.retry_count, retry_interval=args.retry_interval, timeout=args.timeout, nowait=False)
        if 'success' not in ret:
            return self.RESP_WARN, ret, None
        return self.RESP_SUCCESS, ret, None

    def output_schema(self) -> type:
        class TtsRecord(resdata.Base):
            engine: Union[str, None] = pydantic.Field(default=None, description="TTSエンジン名")
            model: Union[str, None] = pydantic.Field(default=None, description="モデル名")
            character: Union[str, None] = pydantic.Field(default=None, description="キャラクター名")
            style: Union[str, None] = pydantic.Field(default=None, description="スタイル名")
        class Data(resdata.Data):
            data: Union[List[TtsRecord], None] = pydantic.Field(default=None, description="処理結果のデータ")
        class Result(resdata.Result):
            error: Union[str, None] = pydantic.Field(default=None, description="エラーが発生した場合の結果")
            success: Union[Data, None] = pydantic.Field(default=None, description="成功した場合の結果")
        return Result

    def is_cluster_redirect(self):
        """
        クラスター宛のメッセージの場合、メッセージを転送するかどうかを返します

        Returns:
            bool: メッセージを転送する場合はTrue
        """
        return False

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
        tts_engine = convert.b64str2str(msg[2])
        try:
            if tts_engine == 'voicevox':
                from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
                result = []
                for key, val in cmdbox_tts_say.TtsSay.VOICEVOX_STYLE.items():
                    result.append(dict(
                        engine='voicevox',
                        model=val['select'],
                        character=val['ch'],
                        style=val['md']
                    ))
                ret = dict(success=result)
                redis_cli.rpush(msg[1], ret)
        except ModuleNotFoundError as e:
            logger.error(f"TTS List svrun module not found error: {e}")
            ret = dict(error=f"VoiceVox engine is not installed. Please install it using the '{self.ver.__appid__} -m tts -c install' command.")
            redis_cli.rpush(msg[1], ret)
            return self.RESP_WARN
        except Exception as e:
            logger.error(f"TTS List svrun error: {e}")
            ret = dict(error=str(e))
            redis_cli.rpush(msg[1], ret)
            return self.RESP_WARN
        return self.RESP_SUCCESS
