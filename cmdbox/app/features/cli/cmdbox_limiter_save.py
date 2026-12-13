from cmdbox.app import common, client, feature
from cmdbox.app.commons import convert, redis_client, resdata, validator
from cmdbox.app.options import Options
from cmdbox.app.features.cli import (
    cmdbox_limiter_plan_load,
    cmdbox_limiter_list,
    cmdbox_limiter_group_list,
    cmdbox_limiter_group_load
)
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import logging
import json
import pydantic


class LimiterSave(feature.OneshotResultEdgeFeature, validator.Validator):
    def __init__(self, appcls, ver, language=None):
        super().__init__(appcls, ver, language)
        self.limiter_list = cmdbox_limiter_list.LimiterList(appcls, ver, language)
        self.lmtgrp_list = cmdbox_limiter_group_list.LimiterGroupList(appcls, ver, language)
        self.limiter_plan_load = cmdbox_limiter_plan_load.LimiterPlanLoad(appcls, ver, language)
        self.lmtgrp_load = cmdbox_limiter_group_load.LimiterGroupLoad(appcls, ver, language)

    def get_mode(self) -> Union[str, List[str]]:
        return 'limiter'

    def get_cmd(self) -> str:
        return 'save'

    def get_option(self) -> Dict[str, Any]:
        op = Options.getInstance(self.appcls, self.ver)
        return dict(
            use_redis=self.USE_REDIS_TRUE, nouse_webmode=False, use_agent=False,
            description_ja="コマンド実行に対する量的な制限設定を追加/保存します。",
            description_en="Adds or saves quantitative restriction settings for command execution.",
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
                     description_ja="制限設定の識別名を指定します。",
                     description_en="Specify the identifier name of the limiter configuration."),
                dict(opt="limiter_title", type=Options.T_STR, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="制限設定の表示名を指定します。",
                     description_en="Specify the display name of the limiter configuration."),
                dict(opt="scope", type=Options.T_STR, default="server", required=True, multi=False, hide=False, choice=["client", "current", "server"],
                     description_ja="スコープを指定します。`client` はクライアント側、`server` はサーバー側です。`current` は実行時ディレクトリです。",
                     description_en="Specify the scope. `client` refers to the client side, and `server` refers to the server side. `current` refers to the current directory.",),
                dict(opt="target_mode", type=Options.T_STR, default=None, required=True, multi=False, hide=False, choice=None,
                     choice_fn=lambda o, webmode, opt: ['']+op.get_mode_keys(),
                     description_ja="制限を適用する対象コマンドのモード名を指定します。",
                     description_en="Specify the mode name of the target command to apply the restriction. If omitted, all modes are targeted."),
                dict(opt="target_cmd", type=Options.T_STR, default=None, required=True, multi=False, hide=False, choice=[],
                     callcmd="async () => {"
                             + "const res = await get_cmds($(\"[name='target_mode']\").val());"
                             + "const py_load_cmd = await cmdbox.load_cmd($(\"[name='title']\").val());"
                             + "const val = py_load_cmd['target_cmd'];"
                             + "$(\"[name='target_cmd']\").empty();"
                             + "res.map(elm=>{$(\"[name='target_cmd']\").append('<option value=\"'+elm+'\">'+elm+'</option>');});"
                             + "$(\"[name='target_cmd']\").val(val);"
                             + "}",
                     description_ja="制限を適用する対象コマンドのコマンド名を指定します。",
                     description_en="Specify the command name of the target command to apply the restriction. If omitted, all commands are targeted."),
                dict(opt="target_option", type=Options.T_DICT, default=None, required=False, multi=True, hide=False, choice=None,
                     description_ja="制限を適用する対象コマンドの条件をdict形式で指定します。keyにコマンドオプション名、valにオプションの値を指定します。",
                     description_en="Specify the conditions for the commands to which the restrictions apply in dictionary format. Specify the command option name as the key and the option value as the value."),
                dict(opt="max_registrations", type=Options.T_INT, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="登録最大数（又は登録最大サイズ）を指定します。省略時は制限しません。",
                     description_en="Specify the maximum number of registrations (or maximum registration size). If omitted, no limit is applied."),
                dict(opt="max_total_count", type=Options.T_INT, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="コマンドの実行最大回数を指定します。省略時は制限しません。",
                     description_en="Specify the maximum number of command executions. If omitted, no limit is applied."),
                dict(opt="max_total_time", type=Options.T_INT, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="コマンドの実行可能総時間（秒）を指定します。省略時は制限しません。",
                     description_en="Specify the total executable time in seconds for the command. If omitted, no limit is applied."),
                dict(opt="max_total_input", type=Options.T_INT, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="入力の総バイト数の上限を指定します。省略時は制限しません。",
                     description_en="Specify the maximum total number of input bytes. If omitted, no limit is applied."),
                dict(opt="max_total_process", type=Options.T_INT, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="処理の総バイト数の上限を指定します。省略時は制限しません。",
                     description_en="Specify the maximum total number of process bytes. If omitted, no limit is applied."),
                dict(opt="max_total_output", type=Options.T_INT, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="出力の総バイト数の上限を指定します。省略時は制限しません。",
                     description_en="Specify the maximum total number of output bytes. If omitted, no limit is applied."),
                dict(opt="max_total_credits", type=Options.T_INT, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="コマンドの最大クレジット数を指定します。省略時は制限しません。",
                     description_en="Specify the maximum number of credits. If omitted, no limit is applied."),
                dict(opt="service_credits", type=Options.T_INT, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="サービスクレジット数を指定します。",
                     description_en="Specify the number of service credits."),
                dict(opt="limiter_start", type=Options.T_DATETIME, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="この制限の開始日時を指定します（例: 2024-01-01T00:00:00）。省略時は即時有効になります。",
                     description_en="Specify the start datetime of this restriction (e.g. 2024-01-01T00:00:00). If omitted, it takes effect immediately."),
                dict(opt="limiter_end", type=Options.T_DATETIME, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="この制限の終了日時を指定します（例: 2024-12-31T23:59:59）。省略時は即時有効になります。",
                     description_en="Specify the end datetime of this restriction (e.g. 2024-12-31T23:59:59). If omitted, it takes effect immediately."),
                dict(opt="exec_period_start", type=Options.T_DATETIME, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="コマンドの実行可能期間の開始日時を指定します（例: 2024-01-01T00:00:00）。省略時は制限しません。",
                     description_en="Specify the start datetime of the executable period for the command (e.g. 2024-01-01T00:00:00). If omitted, no limit is applied."),
                dict(opt="exec_period_end", type=Options.T_DATETIME, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="コマンドの実行可能期間の終了日時を指定します（例: 2024-12-31T23:59:59）。省略時は制限しません。",
                     description_en="Specify the end datetime of the executable period for the command (e.g. 2024-12-31T23:59:59). If omitted, no limit is applied."),
                dict(opt="reset_datetime", type=Options.T_DATETIME, default=None, required=True, multi=False, hide=False, choice=None,
                     description_ja="この制限の起点となる日時を指定します（例: 2024-06-01T00:00:00）。指定した日時を基準に制限カウンタをリセットします。",
                     description_en="Specify the date and time from which this restriction takes effect (e.g., 2024-06-01T00:00:00). The restriction counter will be reset based on the specified date and time."),
                dict(opt="reset_period_unit", type=Options.T_STR, default=None, required=False, multi=False, hide=False, choice=["hour", "day", "month", "year"],
                     description_ja="リセット単位を指定します。reset_datetimeを起点として、hour, day, month, year から選択します。",
                     description_en="Specify the reset unit based on reset_datetime. Select from hour, day, month, or year."),
                dict(opt="reset_period_qty", type=Options.T_INT, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="リセット間隔の数量を指定します。reset_datetimeを起点としてreset_period_unit単位でこの数量分の間隔ごとにカウンタをリセットします。",
                     description_en="Specify the reset interval quantity. The counter is reset at intervals of this quantity in reset_period_unit units, starting from reset_datetime."),
                dict(opt="max_history_interval", type=Options.T_INT, default=3600*24*31, required=True, multi=False, hide=False,
                     choice=[3600, 3600*24, 3600*24*31, 3600*24*366], choice_edit=True,
                     description_ja="カウンター履歴を保持する最大期間（秒）を指定します。指定した秒数を超えた履歴は削除されます。",
                     description_en="Specify the maximum duration (in seconds) for which counter history will be retained. History older than the specified number of seconds will be deleted."),
                dict(opt="history_end", type=Options.T_DATETIME, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="カウンターの記録を行う最終日時を指定します（例: 2024-12-31T23:59:59）。指定した日時以降はカウンターの更新を行いません。省略時は制限しません。",
                     description_en="Specify the final datetime to record the counter (e.g. 2024-12-31T23:59:59). After this datetime, the counter will not be updated. If omitted, no limit is applied."),
                dict(opt="adding_lmtgrp", type=Options.T_STR, default=None, required=False, multi=False, hide=False, choice=[],
                     choice_fn=self.choice_lmtgrps,
                     description_ja="判定の計算に含めるリミッターグループを指定します。",
                     description_en="Specify the limiter groups to include in the evaluation calculation."),
                #dict(opt="adding_limiter", type=Options.T_STR, default=None, required=False, multi=True, hide=False, choice=[], web="readonly",
                #     choice_fn=self.choice_limiters,
                #     description_ja="判定の計算に含めるリミッター設定名を指定します。",
                #     description_en="Specify the names of the limiter settings to include in the evaluation calculation."),
            ]
        )

    def choice_limiters(self, o:Dict[str, Any], webmode:bool, opt:Dict[str, Any]) -> Any:
        """
        オプションのchoiceを動的に生成する関数

        Args:
            o (Dict[str, Any]): choice_fn関数が呼ばれたコマンドオプションのchoice定義
            webmode (bool): Webモードかどうか
            opt (Dict[str, Any]): このコマンドのすべてのコマンドオプションのchoice定義

        Returns:
            Any: choice情報
        """
        logger = common.default_logger(False, ver=self.ver, webcall=webmode)
        args = argparse.Namespace(**opt)
        st, res, _ = common.exec_sync(self.limiter_list.apprun, logger, args, 0.0, [])
        if st != self.RESP_SUCCESS:
            return []
        ret = [k.get('name') for k in res.get('success', {}).get('data', [])]
        return [''] + ret

    def choice_lmtgrps(self, o:Dict[str, Any], webmode:bool, opt:Dict[str, Any]) -> Any:
        """
        オプションのchoiceを動的に生成する関数

        Args:
            o (Dict[str, Any]): choice_fn関数が呼ばれたコマンドオプションのchoice定義
            webmode (bool): Webモードかどうか
            opt (Dict[str, Any]): このコマンドのすべてのコマンドオプションのchoice定義

        Returns:
            Any: choice情報
        """
        logger = common.default_logger(False, ver=self.ver, webcall=webmode)
        args = argparse.Namespace(**opt)
        st, res, _ = common.exec_sync(self.lmtgrp_list.apprun, logger, args, 0.0, [])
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
        args.adding_limiter = []
        if args.adding_lmtgrp:
            args_lmtgrp_load = argparse.Namespace(**{**vars(args), 'lmtgrp_name': args.adding_lmtgrp})
            st, res, _ = common.exec_sync(self.lmtgrp_load.apprun, logger, args_lmtgrp_load, tm, pf)
            if st != self.RESP_SUCCESS:
                return st, res, None
            args.adding_limiter = res.get('success', {}).get('data', {}).get('limiter_names', [])
        if args.adding_limiter:
            args.adding_limiter = [x for x in args.adding_limiter if x and x != args.limiter_name]
        if args.max_history_interval and args.max_history_interval <= 120:
            result = dict(warn="max_history_interval should be greater than 120 seconds.")
            logger.warning("max_history_interval should be greater than 120 seconds.")
            return self.RESP_WARN, result, None
        reset_period_unit = args.reset_period_unit if hasattr(args, 'reset_period_unit') else None
        reset_period_qty = args.reset_period_qty if hasattr(args, 'reset_period_qty') else None
        if args.max_history_interval and reset_period_unit and reset_period_qty:
            unit_seconds = {'hour': 3600, 'day': 3600 * 24, 'month': 3600 * 24 * 31, 'year': 3600 * 24 * 366}
            period_seconds = unit_seconds.get(reset_period_unit, 0) * int(reset_period_qty)
            if period_seconds > 0 and args.max_history_interval < period_seconds:
                result = dict(warn=f"max_history_interval ({args.max_history_interval}s) must be greater than the reset period ({reset_period_qty} {reset_period_unit} = {period_seconds}s).")
                logger.warning(result['warn'])
                return self.RESP_WARN, result, None

        # Validate reset_datetime and exec_period_start
        reset_datetime = args.reset_datetime if hasattr(args, 'reset_datetime') and args.reset_datetime is not None else None
        exec_period_start = args.exec_period_start if hasattr(args, 'exec_period_start') and args.exec_period_start is not None else None
        if reset_datetime and exec_period_start:
            if str(reset_datetime) > str(exec_period_start):
                result = dict(warn=f"reset_datetime ({reset_datetime}) must be equal to or earlier than exec_period_start ({exec_period_start}).")
                logger.warning(result['warn'])
                return self.RESP_WARN, result, None

        # Validate history_end and exec_period_end
        history_end = args.history_end if hasattr(args, 'history_end') and args.history_end is not None else None
        exec_period_end = args.exec_period_end if hasattr(args, 'exec_period_end') and args.exec_period_end is not None else None
        if history_end and exec_period_end:
            if str(history_end) < str(exec_period_end):
                result = dict(warn=f"history_end ({history_end}) must be equal to or later than exec_period_end ({exec_period_end}).")
                logger.warning(result['warn'])
                return self.RESP_WARN, result, None

        # Validate limiter_start and limiter_end
        limiter_start = args.limiter_start if hasattr(args, 'limiter_start') and args.limiter_start is not None else None
        limiter_end = args.limiter_end if hasattr(args, 'limiter_end') and args.limiter_end is not None else None
        if limiter_start and limiter_end:
            if str(limiter_start) >= str(limiter_end):
                result = dict(warn=f"limiter_start ({limiter_start}) must be earlier than limiter_end ({limiter_end}).")
                logger.warning(result['warn'])
                return self.RESP_WARN, result, None

        configure = dict(
            scope=args.scope,
            limiter_name=args.limiter_name,
            limiter_title=args.limiter_title if hasattr(args, 'limiter_title') else None,
            target_mode=args.target_mode if hasattr(args, 'target_mode') else None,
            target_cmd=args.target_cmd if hasattr(args, 'target_cmd') else None,
            target_option=args.target_option if hasattr(args, 'target_option') else None,
            max_total_count=args.max_total_count if hasattr(args, 'max_total_count') else None,
            max_registrations=args.max_registrations if hasattr(args, 'max_registrations') else None,
            max_total_time=args.max_total_time if hasattr(args, 'max_total_time') else None,
            max_total_input=args.max_total_input if hasattr(args, 'max_total_input') else None,
            max_total_process=args.max_total_process if hasattr(args, 'max_total_process') else None,
            max_total_output=args.max_total_output if hasattr(args, 'max_total_output') else None,
            max_total_credits=args.max_total_credits if hasattr(args, 'max_total_credits') else None,
            service_credits=args.service_credits if hasattr(args, 'service_credits') else None,
            limiter_start=str(args.limiter_start) if hasattr(args, 'limiter_start') and args.limiter_start is not None else None,
            limiter_end=str(args.limiter_end) if hasattr(args, 'limiter_end') and args.limiter_end is not None else None,
            exec_period_start=str(args.exec_period_start) if hasattr(args, 'exec_period_start') and args.exec_period_start is not None else None,
            exec_period_end=str(args.exec_period_end) if hasattr(args, 'exec_period_end') and args.exec_period_end is not None else None,
            reset_datetime=str(args.reset_datetime) if hasattr(args, 'reset_datetime') and args.reset_datetime is not None else None,
            reset_period_unit=args.reset_period_unit if hasattr(args, 'reset_period_unit') else None,
            reset_period_qty=args.reset_period_qty if hasattr(args, 'reset_period_qty') else None,
            max_history_interval=args.max_history_interval if hasattr(args, 'max_history_interval') else None,
            history_end=str(args.history_end) if hasattr(args, 'history_end') and args.history_end is not None else None,
            adding_lmtgrp=args.adding_lmtgrp if hasattr(args, 'adding_lmtgrp') and args.adding_lmtgrp else None,
            adding_limiter=args.adding_limiter if hasattr(args, 'adding_limiter') and args.adding_limiter else None,
            save_mode=args.save_mode if hasattr(args, 'save_mode') else None,
        )

        if args.scope == 'client':
            client_data = args.client_data if hasattr(args, 'client_data') else None
            if not client_data:
                result = dict(warn="client_data is required when scope is 'client'.")
                logger.warning("client_data is required when scope is 'client'.")
                return self.RESP_WARN, result, None
            data_dir = Path(client_data)
            configure_path = data_dir / ".limiter" / f"limiter-{args.limiter_name}.json"
            configure_path.parent.mkdir(parents=True, exist_ok=True)
            chk, msg = self.check_save_mode(args.limiter_name, configure, configure_path)
            if not chk:
                return self.RESP_WARN, msg, None
            common.save_file(configure_path, lambda f: json.dump(configure, f, indent=4), encoding='utf-8', nolock=False)
            out = dict(success=f"Limiter configuration saved to '{str(configure_path)}'.")
            return self.RESP_SUCCESS, out, None

        # scope == 'server'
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

            limiter_name = configure.get('limiter_name')
            if not limiter_name:
                out = dict(warn="limiter_name is required.")
                redis_cli.rpush(reskey, out)
                return self.RESP_WARN

            # Validate adding_limiter: check for self-reference
            adding_limiter = configure.get('adding_limiter')
            if adding_limiter:
                if isinstance(adding_limiter, list) and limiter_name in adding_limiter:
                    out = dict(warn=f"Limiter '{limiter_name}' cannot reference itself in adding_limiter.")
                    redis_cli.rpush(reskey, out)
                    return self.RESP_WARN

            # Validate reset_datetime and exec_period_start
            reset_datetime = configure.get('reset_datetime')
            exec_period_start = configure.get('exec_period_start')
            if reset_datetime and exec_period_start:
                if reset_datetime > exec_period_start:
                    out = dict(warn=f"reset_datetime ({reset_datetime}) must be equal to or earlier than exec_period_start ({exec_period_start}).")
                    redis_cli.rpush(reskey, out)
                    return self.RESP_WARN

            # Validate history_end and exec_period_end
            history_end = configure.get('history_end')
            exec_period_end = configure.get('exec_period_end')
            if history_end and exec_period_end:
                if history_end < exec_period_end:
                    out = dict(warn=f"history_end ({history_end}) must be equal to or later than exec_period_end ({exec_period_end}).")
                    redis_cli.rpush(reskey, out)
                    return self.RESP_WARN

            # Validate limiter_start and limiter_end
            limiter_start = configure.get('limiter_start')
            limiter_end = configure.get('limiter_end')
            if limiter_start and limiter_end:
                if limiter_start >= limiter_end:
                    out = dict(warn=f"limiter_start ({limiter_start}) must be earlier than limiter_end ({limiter_end}).")
                    redis_cli.rpush(reskey, out)
                    return self.RESP_WARN

            # Validate adding_limiter references exist
            adding_limiter = configure.get('adding_limiter')
            if adding_limiter:
                limiter_dir = data_dir / ".limiter"
                if isinstance(adding_limiter, list):
                    for ref_limiter_name in adding_limiter:
                        ref_limiter_path = limiter_dir / f"limiter-{ref_limiter_name}.json"
                        if not ref_limiter_path.exists():
                            out = dict(warn=f"Referenced limiter '{ref_limiter_name}' does not exist.")
                            redis_cli.rpush(reskey, out)
                            return self.RESP_WARN

            configure_path = data_dir / ".limiter" / f"limiter-{limiter_name}.json"
            configure_path.parent.mkdir(parents=True, exist_ok=True)
            chk, msg = self.check_save_mode(limiter_name, configure, configure_path)
            if not chk:
                redis_cli.rpush(reskey, msg)
                return self.RESP_WARN
            # 保存前の設定情報を取得
            org_configure = None
            if configure_path.exists():
                org_configure = common.load_file(configure_path, lambda x: json.load(x), mode='r', encoding='utf-8', nolock=True)
            enable_plan_check = False
            if org_configure:
                def _pc(org_configure, configure, key, enable_plan_check):
                    if enable_plan_check: return True
                    return org_configure.get(key, None) != configure.get(key, None)
                enable_plan_check = _pc(org_configure, configure, 'scope', enable_plan_check)
                enable_plan_check = _pc(org_configure, configure, 'target_mode', enable_plan_check)
                enable_plan_check = _pc(org_configure, configure, 'target_cmd', enable_plan_check)
                enable_plan_check = _pc(org_configure, configure, 'target_option', enable_plan_check)
                #enable_plan_check = _pc(org_configure, configure, 'limiter_start', enable_plan_check)
                #enable_plan_check = _pc(org_configure, configure, 'limiter_end', enable_plan_check)
                #enable_plan_check = _pc(org_configure, configure, 'exec_period_start', enable_plan_check)
                #enable_plan_check = _pc(org_configure, configure, 'exec_period_end', enable_plan_check)
                enable_plan_check = _pc(org_configure, configure, 'reset_datetime', enable_plan_check)
                enable_plan_check = _pc(org_configure, configure, 'reset_period_unit', enable_plan_check)
                enable_plan_check = _pc(org_configure, configure, 'reset_period_qty', enable_plan_check)
                #enable_plan_check = _pc(org_configure, configure, 'max_history_interval', enable_plan_check)
                enable_plan_check = _pc(org_configure, configure, 'history_end', enable_plan_check)
                enable_plan_check = _pc(org_configure, configure, 'adding_limiter', enable_plan_check)

            # プラン設定でこのリミッターが使用されていないか確認
            limiter_dir = data_dir / ".limiter"
            if enable_plan_check and limiter_dir.exists():
                for plan_file in limiter_dir.glob("plan-*.json"):
                    try:
                        plan_name_from_file = plan_file.stem.replace('plan-', '')
                        plan_config = self.limiter_plan_load._load_plan_config(data_dir, plan_name_from_file)
                        # limiters リストをチェック
                        plan_limiters = plan_config.get('limiters', [])
                        if limiter_name in plan_limiters:
                            plan_name = plan_config.get('plan_name', plan_name_from_file)
                            out = dict(warn=f"The modified settings cannot be saved because the limiter '{limiter_name}' is in use by the plan '{plan_name}'.")
                            redis_cli.rpush(reskey, out)
                            return self.RESP_WARN
                        # billing_limiter をチェック
                        billing_limiter = plan_config.get('billing_limiter')
                        if billing_limiter == limiter_name:
                            plan_name = plan_config.get('plan_name', plan_name_from_file)
                            out = dict(warn=f"The modified settings cannot be saved because the limiter '{limiter_name}' is in use by the plan '{plan_name}'.")
                            redis_cli.rpush(reskey, out)
                            return self.RESP_WARN
                    except Exception as parse_err:
                        out = dict(warn=f"Failed to parse plan file {plan_file}: {parse_err}")
                        redis_cli.rpush(reskey, out)
                        return self.RESP_WARN

            common.save_file(configure_path, lambda f: json.dump(configure, f, indent=4), encoding='utf-8', nolock=False)
            out = dict(success=f"Limiter configuration saved to '{str(configure_path)}'.")
            redis_cli.rpush(reskey, out)
            return self.RESP_SUCCESS

        except Exception as e:
            out = dict(warn=f"{self.get_mode()}_{self.get_cmd()}: {e}")
            logger.warning(f"{self.get_mode()}_{self.get_cmd()}: {e}", exc_info=True)
            redis_cli.rpush(reskey, out)
            return self.RESP_WARN
