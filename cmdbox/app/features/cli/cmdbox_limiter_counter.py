from cmdbox.app import common, client, feature
from cmdbox.app.commons import convert, limiter, redis_client, resdata, validator
from cmdbox.app.features.cli import cmdbox_limiter_load
from cmdbox.app.options import Options
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import logging
import json
import pydantic


class LimiterCounter(feature.OneshotResultEdgeFeature, validator.Validator):
    def __init__(self, appcls: str, ver: str, language: str):
        super().__init__(appcls=appcls, ver=ver, language=language)
        self.limiter_load = cmdbox_limiter_load.LimiterLoad(appcls=appcls, ver=ver, language=language)

    def get_mode(self) -> Union[str, List[str]]:
        return 'limiter'

    def get_cmd(self) -> str:
        return 'counter'

    def get_option(self) -> Dict[str, Any]:
        return dict(
            use_redis=self.USE_REDIS_TRUE, nouse_webmode=False, use_agent=False,
            description_ja="制限設定のカウンターを取得します。",
            description_en="Gets the counter for a limiter configuration.",
            choice=[
                dict(opt="host", type=Options.T_STR, default=self.default_host, required=True, multi=False, hide=True, choice=None, web="mask",
                     description_ja="Redisサーバーのサービスホストを指定します。",
                     description_en="Specify the service host of the Redis server."),
                dict(opt="port", type=Options.T_INT, default=self.default_port, required=True, multi=False, hide=True, choice=None, web="mask",
                     description_ja="Redisサーバーのサービスポートを指定します。",
                     description_en="Specify the service port of the Redis server."),
                dict(opt="password", type=Options.T_PASSWD, default=self.default_pass, required=True, multi=False, hide=True, choice=None, web="mask",
                     description_ja=f"Redisサーバーのアクセスパスワード(任意)を指定します。省略時は `{self.default_pass}` を使用します。",
                     description_en=f"Specify the access password of the Redis server (optional). If omitted, `{self.default_pass}` is used."),
                dict(opt="svname", type=Options.T_STR, default=self.default_svname, required=True, multi=False, hide=True, choice=None, web="readonly",
                     description_ja="サーバーのサービス名を指定します。省略時は `server` を使用します。",
                     description_en="Specify the service name of the inference server. If omitted, `server` is used."),
                dict(opt="retry_count", type=Options.T_INT, default=3, required=False, multi=False, hide=True, choice=None,
                     description_ja="Redisサーバーへの再接続回数を指定します。0以下を指定すると永遠に再接続を行います。",
                     description_en="Specifies the number of reconnections to the Redis server. If less than 0 is specified, reconnection is forever."),
                dict(opt="retry_interval", type=Options.T_INT, default=5, required=False, multi=False, hide=True, choice=None,
                     description_ja="Redisサーバーに再接続までの秒数を指定します。",
                     description_en="Specifies the number of seconds before reconnecting to the Redis server."),
                dict(opt="timeout", type=Options.T_INT, default="60", required=False, multi=False, hide=True, choice=None,
                     description_ja="サーバーの応答が返ってくるまでの最大待ち時間を指定します。",
                     description_en="Specify the maximum waiting time until the server responds."),
                dict(opt="limiter_name", type=Options.T_STR, default=None, required=True, multi=False, hide=False, choice=None,
                     description_ja="カウンターを取得する制限設定の識別名を指定します。",
                     description_en="Specify the identifier name of the limiter configuration to get the counter for."),
                dict(opt="scope", type=Options.T_STR, default="server", required=True, multi=False, hide=False, choice=["client", "current", "server"],
                     description_ja="スコープを指定します。`client` はクライアント側、`server` はサーバー側です。`current` は実行時ディレクトリです。",
                     description_en="Specify the scope. `client` refers to the client side, and `server` refers to the server side. `current` refers to the current directory.",),
                dict(opt="load_history", type=Options.T_BOOL, default=False, required=False, multi=False, hide=False, choice=[True, False],
                     description_ja="履歴も取得するかどうかを指定します。Trueを指定すると、履歴も取得します。",
                     description_en="Specify whether to retrieve the history as well. If you set this to True, the history will also be retrieved."),
                dict(opt="reflesh_counter", type=Options.T_BOOL, default=False, required=False, multi=False, hide=False, choice=[True, False],
                     description_ja="カウンタを最新化するかどうかを指定します。Trueを指定すると、カウンタが最新化されます。",
                     description_en="Specifies whether to update the counter. If set to True, the counter is updated."),
                dict(opt="adding_limiter_counter", type=Options.T_BOOL, default=False, required=False, multi=False, hide=False, choice=[True, False],
                     description_ja="adding_limiter設定のカウンタも合算するかどうかを指定します。Trueを指定すると、カウンタが合算されます。",
                     description_en="Specifies whether to include the counters of the adding_limiter settings. If set to True, the counters are included."),
            ]
        )

    @validator.async_apprun_check
    async def apprun(self, logger: logging.Logger, args: argparse.Namespace, tm: float, pf: List[Dict[str, float]] = []) -> Tuple[int, Dict[str, Any], Any]:
        scope = args.scope if hasattr(args, 'scope') else 'server'

        if scope not in ['client', 'server']:
            result = dict(warn="Limiters are supported only in the 'client' and 'server' scopes.")
            logger.warning("Limiters are supported only in the 'client' and 'server' scopes.")
            common.print_format(result, args.format, tm, pf=pf)
            return self.RESP_WARN, result, None

        if scope == 'client':
            client_data = args.client_data if hasattr(args, 'client_data') else None
            if not client_data:
                result = dict(warn="client_data is required when scope is 'client'.")
                logger.warning("client_data is required when scope is 'client'.")
                common.print_format(result, args.format, tm, pf=pf)
                return self.RESP_WARN, result, None
            client_data = Path(client_data)
            redis_cli = redis_client.RedisClient(logger, host=args.host, port=args.port, password=args.password, svname=args.svname)
            lmt = limiter.Limiter.getInstance(redis_client=redis_cli)
            configs = lmt.load_configs(client_data, scope=scope)
            for config in configs:
                if config.get('limiter_name') == args.limiter_name:
                    break
            else:
                result = dict(warn=f"Limiter config '{args.limiter_name}' not found.")
                logger.warning(f"Limiter config '{args.limiter_name}' not found.")
                common.print_format(result, args.format, tm, pf=pf)
                return self.RESP_WARN, result, None
            if args.reflesh_counter:
                self._reflesh_counter(lmt, client_data, args.limiter_name, scope=scope, logger=logger, args=args)
            counter = lmt.load_counter(client_data, args.limiter_name, scope=scope)
            counter = self._adding_counter(args.limiter_name, config, counter, configs,
                                           client_data, scope, redis_cli)
            out = dict(success=dict(data=counter))
            common.print_format(out, args.format, tm, pf=pf)
            return self.RESP_SUCCESS, out, None

        # scope == 'server'
        payload = dict(limiter_name=args.limiter_name, load_history=args.load_history, reflesh_counter=args.reflesh_counter)
        payload_b64 = convert.str2b64str(common.to_str(payload))
        cl = client.Client(logger, redis_host=args.host, redis_port=args.port, redis_password=args.password, svname=args.svname)
        ret = await cl.redis_cli.asend_cmd(self.get_svcmd(), [payload_b64],
                                           retry_count=args.retry_count, retry_interval=args.retry_interval, timeout=args.timeout, nowait=False)
        common.print_format(ret, args.format, tm, pf=pf)
        if 'success' not in ret:
            return self.RESP_WARN, ret, cl
        return self.RESP_SUCCESS, ret, cl

    def output_schema(self) -> type:
        class Counter(resdata.Base):
            limiter_name: Union[str, None] = pydantic.Field(default=None, description="制限設定の識別名")
            total_count: Union[int, None] = pydantic.Field(default=None, description="実行回数")
            total_time: Union[float, None] = pydantic.Field(default=None, description="実行総時間（秒）")
            total_input: Union[int, None] = pydantic.Field(default=None, description="入力総バイト数")
            total_process: Union[int, None] = pydantic.Field(default=None, description="処理総バイト数")
            total_output: Union[int, None] = pydantic.Field(default=None, description="出力総バイト数")
            total_credits: Union[int, None] = pydantic.Field(default=None, description="コマンドの最大クレジット数")
            total_registrations: Union[int, None] = pydantic.Field(default=None, description="登録総数")
            last_reset: Union[str, None] = pydantic.Field(default=None, description="最終リセット日時")
            last_update: Union[str, None] = pydantic.Field(default=None, description="最終更新日時")
        class Data(resdata.Data):
            data: Union[Counter, List[Counter], None] = pydantic.Field(default=None, description="処理結果のデータ")
        class Result(resdata.Result):
            success: Union[Data, None] = pydantic.Field(default=None, description="成功した場合の結果")
        return Result

    def is_cluster_redirect(self):
        return False

    def _reflesh_counter(self, lmt: limiter.Limiter, data_dir: Path, limiter_name: str, scope: str, logger: logging.Logger, args: argparse.Namespace):
        config = self.limiter_load._load_limiter_config(data_dir, limiter_name)
        _options = Options.getInstance(self.appcls, ver=self.ver)
        feat:limiter.LimitedFeature = _options.get_cmd_feature(config.get('target_mode'), config.get('target_cmd'))
        target_option = config.get('target_option', {})
        target_option = target_option if isinstance(target_option, dict) else {}
        command_options = dict(mode=config.get('target_mode'), cmd=config.get('target_cmd'), **target_option)
        args = argparse.Namespace(**vars(args), **target_option)
        if scope == 'client':
            registration = feat.apprun_registrations(data_dir=data_dir, logger=logger, args=args, msg={})
        elif scope == 'server':
            registration = feat.svrun_registrations(data_dir=data_dir, logger=logger, opt=args.__dict__, msg={})
        else:
            registration = 0
        lmt.update(feat=feat, deny_limiter_names=[], data_dir=data_dir, logger=logger, command_options=command_options,
                    count=0, exec_time=0.0, input_bytes=0, process_bytes=0, output_bytes=0, credits=0,
                    registrations=registration, scope=scope)

    def _safe_int(self, val: Any) -> int:
        try:
            return int(val)
        except (ValueError, TypeError):
            return 0

    def _safe_float(self, val: Any) -> float:
        try:
            return float(val)
        except (ValueError, TypeError):
            return 0.0

    def _adding_counter(self, limiter_name:str, config:Dict[str, Any], counter:Dict[str, Any], configs:List[Dict[str, Any]],
                        data_dir: Path, scope: str, redis_cli:redis_client.RedisClient) -> Dict[str, Any]:
        """
        加算対象のリミッターのカウンターを集計し、aggregate_counterに反映します。

        Args:
            limiter_name (str): 現在のリミッターの名前
            config (Dict[str, Any]): 現在のリミッターの設定
            counter (Dict[str, Any]): 現在のリミッターのカウンター
            configs (List[Dict[str, Any]]): 全リミッターの設定リスト
            data_dir (Path): データディレクトリのパス
            scope (str): スコープ
            redis_cli (redis_client.RedisClient): Redisクライアントインスタンス

        Returns:
            Dict[str, Any]: 集計後のカウンター
        """
        lmt = limiter.Limiter.getInstance(redis_client=redis_cli)
        aggregate_counter = dict(counter)
        adding_limiters = config.get('adding_limiter')
        if adding_limiters:
            if not isinstance(adding_limiters, list):
                adding_limiters = [adding_limiters]
            configs_by_name = {c.get('limiter_name'): c for c in configs if c.get('limiter_name')}
            for adding_name in adding_limiters:
                if not adding_name or adding_name == limiter_name:
                    continue
                adding_counter = lmt.load_counter(data_dir, adding_name, scope=scope)
                adding_config = configs_by_name.get(adding_name)
                if adding_config and lmt.needs_reset(adding_config, adding_counter):
                    adding_counter = lmt.reset_counter(adding_name)
                for key in lmt.COUNTER_VALKEYS:
                    if key == 'total_time':
                        aggregate_counter[key] = self._safe_float(aggregate_counter.get(key, 0.0)) + self._safe_float(adding_counter.get(key, 0.0))
                    else:
                        aggregate_counter[key] = self._safe_int(aggregate_counter.get(key, 0)) + self._safe_int(adding_counter.get(key, 0))

        aggregate_counter['total_registrations'] = self._safe_int(counter.get('total_registrations', 0))
        if adding_limiters:
            for adding_name in adding_limiters:
                if not adding_name or adding_name == limiter_name:
                    continue
                adding_counter = lmt.load_counter(data_dir, adding_name, scope=scope)
                aggregate_counter['total_registrations'] = self._safe_int(aggregate_counter['total_registrations']) + self._safe_int(adding_counter.get('total_registrations', 0))
        return aggregate_counter

    def _load_limiter_counter(self, data_dir: Path, limiter_name: str, redis_cli: redis_client.RedisClient, logger: logging.Logger,
                              scope: str = 'server', load_history: bool = False) -> Dict[str, Any]:
        """Load limiter counter (internal helper method)"""
        try:
            lmt = limiter.Limiter.getInstance(redis_client=redis_cli, flush_interval=60, reload_interval=60)
            return lmt.load_counter(data_dir, limiter_name, scope=scope, load_history=load_history)
        except Exception as e:
            logger.warning(f"Failed to load counter for limiter '{limiter_name}': {e}")
            return {}

    def svrun(self, data_dir: Path, logger: logging.Logger, redis_cli: redis_client.RedisClient, msg: List[str],
              sessions: Dict[str, Dict[str, Any]]) -> int:
        reskey = msg[1]
        try:
            payload = json.loads(convert.b64str2str(msg[2]))
            limiter_name = payload.get('limiter_name')
            load_history = payload.get('load_history', False)
            reflesh_counter = payload.get('reflesh_counter', False)
            if not limiter_name:
                result = dict(warn="limiter_name is required.")
                redis_cli.rpush(reskey, result)
                return self.RESP_WARN

            lmt = limiter.Limiter.getInstance(redis_client=redis_cli, flush_interval=60, reload_interval=60)
            if reflesh_counter:
                self._reflesh_counter(lmt, data_dir, limiter_name, scope='server',
                                      logger=logger, args=argparse.Namespace())

            configs = lmt.load_configs(data_dir, scope='server')
            for config in configs:
                if config.get('limiter_name') == limiter_name:
                    break
            else:
                result = dict(warn=f"Limiter config '{limiter_name}' not found.")
                redis_cli.rpush(reskey, result)
                return self.RESP_WARN
            counter = self._load_limiter_counter(data_dir, limiter_name, redis_cli, logger, scope='server', load_history=load_history)
            counter = self._adding_counter(limiter_name, config, counter, configs,
                                           data_dir, scope='server', redis_cli=redis_cli)
            result = dict(success=dict(data=counter))
            redis_cli.rpush(reskey, result)
            return self.RESP_SUCCESS

        except Exception as e:
            result = dict(warn=f"{self.get_mode()}_{self.get_cmd()}: {e}")
            logger.warning(f"{self.get_mode()}_{self.get_cmd()}: {e}", exc_info=True)
            redis_cli.rpush(reskey, result)
            return self.RESP_WARN
