from cmdbox.app import common, client, feature
from cmdbox.app.commons import convert, redis_client, resdata, validator
from cmdbox.app.options import Options
from cmdbox.app.features.cli import cmdbox_limiter_list
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import logging
import json
import pydantic


class LimiterGroupSave(feature.OneshotResultEdgeFeature, validator.Validator):
    def __init__(self, appcls, ver, language=None):
        super().__init__(appcls, ver, language)
        self.limiter_list = cmdbox_limiter_list.LimiterList(appcls, ver, language)

    def get_mode(self) -> Union[str, List[str]]:
        return 'limiter'

    def get_cmd(self) -> str:
        return 'group_save'

    def get_option(self) -> Dict[str, Any]:
        return dict(
            use_redis=self.USE_REDIS_TRUE, nouse_webmode=False, use_agent=False,
            description_ja="cmdbox_limiter_saveで作成した制限設定をまとめるグループ設定を追加/保存します。",
            description_en="Adds or saves a group configuration that bundles limiter settings created by cmdbox_limiter_save.",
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
                dict(opt="lmtgrp_name", type=Options.T_STR, default=None, required=True, multi=False, hide=False, choice=None,
                     description_ja="保存するリミッターグループ設定の識別名を指定します。",
                     description_en="Specify the identifier name of the limiter group configuration to save."),
                dict(opt="limiter_names", type=Options.T_STR, default=None, required=True, multi=True, hide=False, choice=[],
                     choice_fn=self.choice_limiters,
                     description_ja="グループに含めるリミッター設定名を指定します。複数指定できます。",
                     description_en="Specify limiter configuration names to include in the group. Multiple values can be specified."),
                dict(opt="scope", type=Options.T_STR, default="server", required=True, multi=False, hide=False, choice=["client", "current", "server"],
                     description_ja="スコープを指定します。`client` はクライアント側、`server` はサーバー側です。`current` は実行時ディレクトリです。",
                     description_en="Specify the scope. `client` refers to the client side, and `server` refers to the server side. `current` refers to the current directory."),
            ]
        )

    def choice_limiters(self, o: Dict[str, Any], webmode: bool, opt: Dict[str, Any]) -> Any:
        logger = common.default_logger(False, ver=self.ver, webcall=webmode)
        args = argparse.Namespace(**opt)
        st, res, _ = common.exec_sync(self.limiter_list.apprun, logger, args, 0.0, [])
        if st != self.RESP_SUCCESS:
            return []
        ret = [k.get('name') for k in res.get('success', {}).get('data', [])]
        return [''] + ret

    @validator.async_apprun_check
    async def apprun(self, logger: logging.Logger, args: argparse.Namespace, tm: float, pf: List[Dict[str, float]] = []) -> Tuple[int, Dict[str, Any], Any]:
        if args.scope not in ['client', 'server']:
            result = dict(warn="Limiters are supported only in the “client” and “server” scopes.")
            logger.warning("Limiters are supported only in the “client” and “server” scopes.")
            return self.RESP_WARN, result, None

        limiter_names = args.limiter_names if isinstance(args.limiter_names, list) else [args.limiter_names]
        limiter_names = [name for name in limiter_names if name]
        if len(limiter_names) == 0:
            result = dict(warn="limiter_names is required.")
            logger.warning("limiter_names is required.")
            return self.RESP_WARN, result, None
        # このlimiterグループが既に使用されていないかチェック
        limiter_list:feature.Feature = Options.getInstance(self.appcls, self.ver).get_cmd_feature('limiter', 'list')
        st, res, _ = common.exec_sync(limiter_list.apprun, logger, args, 0.0, [])
        if st != self.RESP_SUCCESS:
            result = dict(warn="Failed to list limiters.")
            logger.warning(result['warn'])
            return self.RESP_WARN, result, None
        used_limiters = res.get('success', {}).get('data', [])
        for used_limiter in used_limiters:
            if args.lmtgrp_name == used_limiter.get('adding_lmtgrp'):
                result = dict(warn=f"The limiter '{args.lmtgrp_name}' is already in use by '{used_limiter.get('name')}'")
                logger.warning(result['warn'])
                return self.RESP_WARN, result, None
        # 指定されたlimiterの設定と条件が違うものが無いかチェック
        limiter_names = list(dict.fromkeys(limiter_names))
        limiter_load:feature.Feature = Options.getInstance(self.appcls, self.ver).get_cmd_feature('limiter', 'load')
        first_data = None
        for limiter_name in limiter_names:
            args_limiter_load = argparse.Namespace(**{**vars(args), 'limiter_name': limiter_name})
            st, res, _ = common.exec_sync(limiter_load.apprun, logger, args_limiter_load, 0.0, [])
            if st != self.RESP_SUCCESS:
                result = dict(warn=f"Failed to load limiter '{limiter_name}'.")
                logger.warning(result['warn'])
                return self.RESP_WARN, result, None
            limiter_data = res.get('success', {}).get('data', {})
            if not limiter_data:
                result = dict(warn=f"Limiter '{limiter_name}' has no data.")
                logger.warning(result['warn'])
                return self.RESP_WARN, result, None
            if first_data is None:
                first_limiter_name = limiter_name
                first_data = limiter_data
                continue
            # reset_datetime
            if first_data.get('reset_datetime') != limiter_data.get('reset_datetime'):
                result = dict(warn=f"The `reset_datetime` value for the limiter “{limiter_name}” does not match that of “{first_limiter_name}”.")
                logger.warning(result['warn'])
                return self.RESP_WARN, result, None
            # reset_period_unit
            if first_data.get('reset_period_unit') != limiter_data.get('reset_period_unit'):
                result = dict(warn=f"The `reset_period_unit` value for the limiter “{limiter_name}” does not match that of “{first_limiter_name}”.")
                logger.warning(result['warn'])
                return self.RESP_WARN, result, None
            # reset_period_qty
            if first_data.get('reset_period_qty') != limiter_data.get('reset_period_qty'):
                result = dict(warn=f"The `reset_period_qty` value for the limiter “{limiter_name}” does not match that of “{first_limiter_name}”.")
                logger.warning(result['warn'])
                return self.RESP_WARN, result, None
            # history_end
            if first_data.get('history_end') != limiter_data.get('history_end'):
                result = dict(warn=f"The `history_end` value for the limiter “{limiter_name}” does not match that of “{first_limiter_name}”.")
                logger.warning(result['warn'])
                return self.RESP_WARN, result, None
            # exec_period_start
            if first_data.get('exec_period_start') != limiter_data.get('exec_period_start'):
                result = dict(warn=f"The `exec_period_start` value for the limiter “{limiter_name}” does not match that of “{first_limiter_name}”.")
                logger.warning(result['warn'])
                return self.RESP_WARN, result, None
            # exec_period_end
            if first_data.get('exec_period_end') != limiter_data.get('exec_period_end'):
                result = dict(warn=f"The `exec_period_end` value for the limiter “{limiter_name}” does not match that of “{first_limiter_name}”.")
                logger.warning(result['warn'])
                return self.RESP_WARN, result, None
            # limiter_start 
            if first_data.get('limiter_start') != limiter_data.get('limiter_start'):
                result = dict(warn=f"The `limiter_start` value for the limiter “{limiter_name}” does not match that of “{first_limiter_name}”.")
                logger.warning(result['warn'])
                return self.RESP_WARN, result, None
            # limiter_end
            if first_data.get('limiter_end') != limiter_data.get('limiter_end'):
                result = dict(warn=f"The `limiter_end` value for the limiter “{limiter_name}” does not match that of “{first_limiter_name}”.")
                logger.warning(result['warn'])
                return self.RESP_WARN, result, None

        configure = dict(
            scope=args.scope,
            lmtgrp_name=args.lmtgrp_name,
            limiter_names=limiter_names,
            save_mode=args.save_mode if hasattr(args, 'save_mode') else None,
        )

        if args.scope == 'client':
            client_data = args.client_data if hasattr(args, 'client_data') else None
            if not client_data:
                result = dict(warn="client_data is required when scope is 'client'.")
                logger.warning("client_data is required when scope is 'client'.")
                return self.RESP_WARN, result, None
            data_dir = Path(client_data)
            limiter_dir = data_dir / ".limiter"
            missing_limiters = [name for name in limiter_names if not (limiter_dir / f"limiter-{name}.json").exists()]
            if missing_limiters:
                result = dict(warn=f"Referenced limiter configurations not found: {', '.join(missing_limiters)}")
                logger.warning(result['warn'])
                return self.RESP_WARN, result, None

            configure_path = limiter_dir / f"lmtgrp-{args.lmtgrp_name}.json"
            configure_path.parent.mkdir(parents=True, exist_ok=True)
            chk, msg = self.check_save_mode(args.lmtgrp_name, configure, configure_path)
            if not chk:
                return self.RESP_WARN, msg, None
            common.save_file(configure_path, lambda f: json.dump(configure, f, indent=4), encoding='utf-8', nolock=False)
            out = dict(success=f"Limiter group configuration saved to '{str(configure_path)}'.")
            return self.RESP_SUCCESS, out, None

        configure_b64 = convert.str2b64str(common.to_str(configure))
        cl = client.Client(logger, redis_host=args.host, redis_port=args.port, redis_password=args.password, svname=args.svname)
        ret = await cl.redis_cli.asend_cmd(self.get_svcmd(), [configure_b64],
                                           retry_count=args.retry_count, retry_interval=args.retry_interval, timeout=args.timeout, nowait=False)
        if 'success' not in ret:
            return self.RESP_WARN, ret, cl
        return self.RESP_SUCCESS, ret, cl

    def output_schema(self) -> type:
        class Data(resdata.Data):
            data: Union[str, None] = pydantic.Field(default=None, description="処理結果のデータ")
        class Result(resdata.Result):
            success: Union[Data, None] = pydantic.Field(default=None, description="成功した場合の結果")
        return Result

    def is_cluster_redirect(self):
        return False

    def svrun(self, data_dir: Path, logger: logging.Logger, redis_cli: redis_client.RedisClient, msg: List[str],
              sessions: Dict[str, Dict[str, Any]]) -> int:
        reskey = msg[1]
        try:
            configure = json.loads(convert.b64str2str(msg[2]))
            lmtgrp_name = configure.get('lmtgrp_name')
            limiter_names = configure.get('limiter_names')

            if not lmtgrp_name:
                out = dict(warn="lmtgrp_name is required.")
                redis_cli.rpush(reskey, out)
                return self.RESP_WARN
            if not isinstance(limiter_names, list) or len(limiter_names) == 0:
                out = dict(warn="limiter_names is required.")
                redis_cli.rpush(reskey, out)
                return self.RESP_WARN

            limiter_dir = data_dir / ".limiter"
            missing_limiters = [name for name in limiter_names if not (limiter_dir / f"limiter-{name}.json").exists()]
            if missing_limiters:
                out = dict(warn=f"Referenced limiter configurations not found: {', '.join(missing_limiters)}")
                redis_cli.rpush(reskey, out)
                return self.RESP_WARN

            configure_path = limiter_dir / f"lmtgrp-{lmtgrp_name}.json"
            configure_path.parent.mkdir(parents=True, exist_ok=True)
            chk, msg = self.check_save_mode(lmtgrp_name, configure, configure_path)
            if not chk:
                redis_cli.rpush(reskey, msg)
                return self.RESP_WARN

            common.save_file(configure_path, lambda f: json.dump(configure, f, indent=4), encoding='utf-8', nolock=False)
            out = dict(success=f"Limiter group configuration saved to '{str(configure_path)}'.")
            redis_cli.rpush(reskey, out)
            return self.RESP_SUCCESS

        except Exception as e:
            out = dict(warn=f"{self.get_mode()}_{self.get_cmd()}: {e}")
            logger.warning(f"{self.get_mode()}_{self.get_cmd()}: {e}", exc_info=True)
            redis_cli.rpush(reskey, out)
            return self.RESP_WARN