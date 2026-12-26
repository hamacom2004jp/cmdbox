from cmdbox import version
from cmdbox.app import common, feature, options
from cmdbox.app.commons import cache
from cmdbox.app.license import license
from pathlib import Path
from typing import List
import argparse
import argcomplete
import logging
import os
import queue
import re
import threading
import shlex
import sys


def main(args_list:list=None, webcall:bool=False):
    app = CmdBoxApp.getInstance(appcls=CmdBoxApp, ver=version)
    return app.main(args_list, webcall=webcall)[0]

class CmdBoxApp:
    _instance = None
    @staticmethod
    def getInstance(appcls=None, ver=version, cli_features_packages:List[str]=None, cli_features_prefix:List[str]=None):
        if CmdBoxApp._instance is None:
            _self = appcls.__new__(appcls)
            _self.__init__(appcls=appcls, ver=ver, cli_features_packages=cli_features_packages, cli_features_prefix=cli_features_prefix)
            CmdBoxApp._instance = _self
            os.environ['SETUPTOOLS_USE_DISTUTILS'] = 'stdlib'
        return CmdBoxApp._instance

    def __init__(self, appcls=None, ver=version, cli_features_packages:List[str]=None, cli_features_prefix:List[str]=None):
        """
        コンストラクタ

        Args:
            ver (version, optional): バージョンモジュール. Defaults to version.
            cli_package_name (str, optional): プラグインのパッケージ名. Defaults to None.
            cli_features_prefix (List[str], optional): プラグインのパッケージのモジュール名のプレフィックス. Defaults to None.
        """
        self.appcls = self.__class__ if appcls is None else appcls
        self.ver = ver
        self.options = options.Options.getInstance(self.appcls, self.ver)
        self.cli_features_packages = cli_features_packages
        self.cli_features_prefix = cli_features_prefix
        self.logger_cache = cache.MemoryCache()

    @staticmethod
    def _tenant_path(value, tenant_id:str):
        if not value:
            return value
        path = Path(value)
        return str(path if tenant_id in path.parts else path / tenant_id)

    @staticmethod
    def _tenant_file(value, tenant_id:str):
        if not value:
            return value
        path = Path(value)
        if tenant_id in path.parts:
            return str(path)
        return str(path.parent / tenant_id / path.name)

    @staticmethod
    def _tenant_svname(value, tenant_id:str):
        if not value or str(value).startswith(f"{tenant_id}_"):
            return value
        return f"{tenant_id}_{value}"

    def main(self, args_list:list=None, file_dict:dict=dict(), webcall:bool=False, resqueue:queue.Queue=None):
        """
        コマンドライン引数を処理し、サーバーまたはクライアントを起動し、コマンドを実行する。
        """
        smaintime = common.perf_counter()
        if sys.version_info[0] >= 3 and sys.version_info[1] >= 9:
            parser = argparse.ArgumentParser(prog=self.ver.__appid__, description=self.ver.__logo__ + '\n\n' + self.ver.__description__,
                                            formatter_class=argparse.RawDescriptionHelpFormatter, exit_on_error=False)
        else:
            parser = argparse.ArgumentParser(prog=self.ver.__appid__, description=self.ver.__logo__ + '\n\n' + self.ver.__description__,
                                            formatter_class=argparse.RawDescriptionHelpFormatter)
        if args_list is not None and isinstance(args_list, list):
            # 引数リストの中にシングルクォートやダブルクォートで囲まれた文字列がある場合に処理する
            al = []
            for item in args_list:
                if not isinstance(item, str) or len(item) < 2 or item[0] not in ('"', "'") or item[-1] != item[0]:
                    al.append(item)
                    continue
                try:
                    p = shlex.split(item)
                    if len(p) == 1:
                        al.append(p[0])
                        continue
                except ValueError:
                    pass
                al.append(item)
            args_list = al
        # テナントIDの取得
        tenant_id = tenant_dir = None
        if args_list is not None and '--tenant_id' in args_list:
            tenant_id = args_list[args_list.index('--tenant_id') + 1]
        elif sys.argv is not None and '--tenant_id' in sys.argv:
            tenant_id = sys.argv[sys.argv.index('--tenant_id') + 1]
        if tenant_id:
            if not re.fullmatch(r'[A-Za-z0-9_]+', tenant_id):
                msg = dict(warn=f"Invalid tenant_id: {tenant_id}")
                common.print_format(msg, False, smaintime)
                if resqueue is not None: resqueue.put(msg)
                return feature.Feature.RESP_WARN, msg, None
            tenant_dir = Path.cwd() / f'.{self.ver.__appid__}' / tenant_id
            if not tenant_dir.is_dir():
                msg = dict(warn=f"Tenant directory not found: {tenant_id}")
                common.print_format(msg, False, smaintime)
                if resqueue is not None: resqueue.put(msg)
                return feature.Feature.RESP_WARN, msg, None

        # デバッグモードの判定
        if args_list is not None and '--debug' in args_list:
            self.default_logger = common.default_logger(True, ver=self.ver, webcall=webcall)
        elif sys.argv is not None and '--debug' in sys.argv:
            self.default_logger = common.default_logger(True, ver=self.ver, webcall=webcall)
        else:
            self.default_logger = common.default_logger(False, ver=self.ver, webcall=webcall)
        try:
            if args_list is not None and '--language' in args_list:
                self.default_language = args_list[args_list.index('--language') + 1]
            elif sys.argv is not None and '--language' in sys.argv:
                self.default_language = sys.argv[sys.argv.index('--language') + 1]
            else:
                self.default_language = 'ja_JP' if common.is_japan() else 'en_US'
        except Exception:
            self.default_language = 'en_US'

        # プラグイン読込み
        sfeatureloadtime = common.perf_counter()
        common.copy_sample(Path.cwd(), ver=self.ver, tenant_id=tenant_id)
        self.options._load_features_yml(tenant_id, self.ver, logger=self.default_logger)
        self.options.load_features_agentrule(self.default_logger)
        #self.options.load_svcmd('cmdbox.app.features.cli', prefix="cmdbox_", excludes=[],
        #                        appcls=self.appcls, ver=self.ver, language=self.default_language,
        #                        logger=self.default_logger, isloaded=self.options.is_features_loaded('cli'))
        if self.cli_features_packages is not None:
            if self.cli_features_prefix is None:
                raise ValueError(f"cli_features_prefix is None. cli_features_packages={self.cli_features_packages}")
            if len(self.cli_features_prefix) != len(self.cli_features_packages):
                raise ValueError(f"cli_features_prefix is not match. cli_features_packages={self.cli_features_packages}, cli_features_prefix={self.cli_features_prefix}")
            for i, pn in enumerate(self.cli_features_packages):
                self.options.load_svcmd(pn, prefix=self.cli_features_prefix[i], excludes=[],
                                        appcls=self.appcls, ver=self.ver, language=self.default_language,
                                        logger=self.default_logger)
        self.options.load_features_file('cli', self.options.load_svcmd, tenant_id,
                                        self.appcls, self.ver, self.default_language, logger=self.default_logger)
        self.options.load_features_aliases_cli(self.default_logger)
        self.options.load_features_audit(self.default_logger)
        efeatureloadtime = common.perf_counter()

        # コマンド引数の生成
        sargsparsetime = common.perf_counter()
        opts = self.options.list_options(language=self.default_language)
        for opt in opts.values():
            default = opt["default"] if opt["default"] is not None and opt["default"] != "" else None
            if opt["action"] is None:
                choices = opt["choices"] if opt["choices"] is not None and len(opt["choices"]) > 0 else None
                if "choice_edit" in opt and opt["choice_edit"]:
                    choices = None
                parser.add_argument(*opt["opts"], help=opt["help"], type=opt["type"], default=default, choices=choices)
            else:
                parser.add_argument(*opt["opts"], help=opt["help"], default=default, action=opt["action"])

        argcomplete.autocomplete(parser)
        # mainメソッドの起動時引数がある場合は、その引数を解析する
        try:
            if args_list is not None and len(args_list) > 0:
                args = parser.parse_args(args=args_list)
            else:
                args = parser.parse_args()
        except argparse.ArgumentError as e:
            msg = dict(warn=f"ArgumentError: {e}")
            common.print_format(msg, False, 0, None, False)
            if resqueue is not None: resqueue.put(msg)
            return feature.Feature.RESP_WARN, msg, None
        # 起動時引数で指定されたオプションをファイルから読み込んだオプションで上書きする
        args_dict = vars(args)
        for key, val in file_dict.items():
            args_dict[key] = val
        # useoptオプションで指定されたオプションファイルを読み込む
        opt = common.loadopt(args.useopt)
        # 最終的に使用するオプションにマージする
        for key, val in args_dict.items():
            args_dict[key] = common.getopt(opt, key, preval=args_dict, withset=True)
            # オプションの型が辞書の場合は、文字列から辞書に変換する
            if opts[key]["type"] is dict:
                if isinstance(args_dict[key], list):
                    d = dict()
                    for v in args_dict[key]:
                        kv = v.split('=')
                        d[kv[0]] = kv[1] if len(kv) > 1 else None
                    args_dict[key] = d
        # featuresの初期値を適用する
        self.options.load_features_args(args_dict, language=self.default_language, multi_check=True)
        args = argparse.Namespace(**{k:common.chopdq(v) for k,v in args_dict.items()})
        eargsparsetime = common.perf_counter()

        if args.debug_attach:
            import debugpy
            debugpy.listen(("", args.debug_attach_port))
            self.default_logger.info(f"Waiting for debugger attach on port {args.debug_attach_port}...")
            debugpy.wait_for_client()
            self.default_logger.info("Debugger attached.")

        # ライセンスのインスタンスを取得して初期化＆ライセンス検証を実施する
        lic = license.License.getInstance(self.appcls, self.ver, self.default_language, self.default_logger)
        lic.process()

        ret = dict(success=f"Start command. {args}")
        if args.saveopt:
            if args.useopt is None:
                msg = dict(warn=f"Please specify the --useopt option.")
                common.print_format(msg, args.format, smaintime)
                if resqueue is not None: resqueue.put(msg)
                return feature.Feature.RESP_WARN, msg, None
            common.saveopt(opt, args.useopt)
            ret = dict(success=f"Save options file. {args.useopt}")

        if not hasattr(args, 'data') or args.data is None:
            args.data = str(Path.home() / f".{self.ver.__appid__}")
        # テナントIDが指定されている場合、パスとサービス名をテナント配下へ切り替える
        if tenant_id:
            if hasattr(args, 'svname') and args.svname:
                args.svname = self._tenant_svname(args.svname, tenant_id)
            args.data = self._tenant_path(args.data, tenant_id)
            if hasattr(args, 'client_data') and args.client_data:
                args.client_data = self._tenant_path(args.client_data, tenant_id)
            if hasattr(args, 'signin_file') and args.signin_file:
                args.signin_file = self._tenant_file(args.signin_file, tenant_id)

        common.mklogdir(args.data)

        if args.version:
            v = self.ver.__logo__ + '\n' + self.ver.__description__
            common.print_format(v, False, smaintime)
            return feature.Feature.RESP_SUCCESS, v, None

        if args.mode is None:
            msg = dict(warn=f"mode is None. Please specify the --help option.")
            common.print_format(msg, args.format, smaintime)
            if resqueue is not None: resqueue.put(msg)
            return feature.Feature.RESP_WARN, msg, None

        sloggerinittime = common.perf_counter()
        logger = self.load_config(args, webcall=webcall if args.cmd != 'webcap' else True)
        try:
            eloggerinittime = common.perf_counter()
            #if logger.level == logging.DEBUG:
            #    logger.debug(f"args.mode={args.mode}, args.cmd={args.cmd}")
            #    # 警告出力時にスタックを出力する
            #    import warnings
            #    def custom_warning_handler(message, category, filename, lineno, file=None, line=None):
            #        import traceback
            #        logger.warning(f"Warning: {message}, Category: {category}, File: {filename}, Line: {lineno}", exc_info=True)
            #        traceback.print_stack()
            #    warnings.showwarning = custom_warning_handler

            #scmdexectime = common.perf_counter()
            feat = self.options.get_cmd_feature(args.mode, args.cmd)
            if feat is not None and isinstance(feat, feature.Feature):
                pf = []
                pf.append(dict(key="featureload", val=f"{efeatureloadtime-sfeatureloadtime:.03f}s"))
                pf.append(dict(key="argsparse", val=f"{eargsparsetime-sargsparsetime:.03f}s"))
                pf.append(dict(key="loggerinit", val=f"{eloggerinittime-sloggerinittime:.03f}s"))
                self.options.audit_exec(args, logger, feat, audit_type=options.Options.AT_EVENT)
                args._resqueue = resqueue # コマンド実行結果を格納するキューを引数に追加
                status, ret, obj = common.exec_sync(feat.apprun, logger, args, smaintime, pf, webcall)
                if not webcall:
                    common.print_format(ret, args.format, smaintime, pf=pf)
                return status, ret, obj
            else:
                msg = dict(warn=f"Unkown mode or cmd. mode={args.mode}, cmd={args.cmd}")
                if resqueue is not None: resqueue.put(msg)
                common.print_format(msg, args.format, smaintime)
                return feature.Feature.RESP_WARN, msg, None
        finally:
            # ログの状態をwebcallから戻す
            self.load_config(args, webcall=False)

    def load_config(self, args:argparse.Namespace, webcall:bool=False) -> logging.Logger:
        """
        アプリケーションの設定を読み込みます。
        """
        if self.logger_cache.exists(args.mode):
            return self.logger_cache.get(args.mode)
        logger, _ = common.load_config(args.mode, debug=args.debug, data=args.data, webcall=webcall if args.cmd != 'webcap' else True, ver=self.ver)
        self.logger_cache.set(args.mode, logger, 600)
        if not hasattr(common, 'logsv') and hasattr(args, 'logsv') and args.logsv:
            from cmdbox.app.commons import loghandler
            common.logsv = loghandler.LogRecordTCPServer("logsv", host="localhost", port=9020, debug=args.debug)
            threading.Thread(daemon=True, target=common.logsv.serve_until_stopped, name="logsv").start()

        return logger