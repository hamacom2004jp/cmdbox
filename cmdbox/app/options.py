from cmdbox.app import common, feature, web
from cmdbox.app.commons import module
from fastapi import Request, WebSocket
from fastapi.routing import APIRoute
from datetime import datetime
from pathlib import Path
from starlette.routing import Route
from starlette.datastructures import FormData
from typing import List, Dict, Any 
import argparse
import functools
import logging
import os
import re
import shlex
import uuid


class Options:
    T_INT = 'int'
    T_FLOAT = 'float'
    T_BOOL = 'bool'
    T_STR = 'str'
    T_DATE = 'date'
    T_DATETIME = 'datetime'
    T_DICT = 'dict'
    T_TEXT = 'text'
    T_RTEXT = 'rtext'
    T_FILE = 'file'
    T_DIR = 'dir'
    T_PASSWD = 'passwd'
    T_MLIST = 'mlist'

    def __setattr__(self, name:str, value):
        if name.startswith("T_") and name in self.__dict__:
            raise ValueError(f'Cannot set attribute. ({name})')
        self.__dict__[name] = value

    _instance = None

    @staticmethod
    def getInstance(appcls=None, ver=None):
        if Options._instance is None:
            Options._instance = Options(appcls=appcls, ver=ver)
        return Options._instance

    def __init__(self, appcls=None, ver=None):
        self.appcls = appcls
        self.ver = ver
        self.default_logger = common.default_logger(False, ver=self.ver, webcall=True)
        self.features_yml_data = None
        self.features_loaded = dict()
        self.aliases_loaded_cli = False
        self.aliases_loaded_web = False
        self.audit_loaded = False
        self.agentrule_loaded = False
        self._package_names = []
        self.default_host:str = os.environ.get('REDIS_HOST', 'localhost')
        self.default_port:int = int(os.environ.get('REDIS_PORT', '6379'))
        self.default_pass:str = os.environ.get('REDIS_PASSWORD', 'password')
        self.default_svname:str = os.environ.get('SVNAME', ver.__appid__)
        self.init_options()

    def get_mode_keys(self) -> List[str]:
        return [key for key,val in self._options["mode"].items() if type(val) == dict]

    def get_modes(self) -> List[Dict[str, str]]:
        """
        起動モードの選択肢を取得します。
        Returns:
            List[Dict[str, str]]: 起動モードの選択肢
        """
        return [''] + [{key:val} for key,val in self._options["mode"].items() if type(val) == dict]

    def get_cmd_keys(self, mode:str) -> List[str]:
        if mode not in self._options["cmd"]:
            return []
        return [key for key,val in self._options["cmd"][mode].items() if type(val) == dict]

    def get_cmds(self, mode:str) -> List[Dict[str, str]]:
        """
        コマンドの選択肢を取得します。
        Args:
            mode: 起動モード
        Returns:
            List[Dict[str, str]]: コマンドの選択肢
        """
        if mode not in self._options["cmd"]:
            return ['Please select mode.']
        ret = [{key:val} for key,val in self._options["cmd"][mode].items() if type(val) == dict]
        if len(ret) > 0:
            return [''] + ret
        return ['Please select mode.']

    def get_cmd_attr(self, mode:str, cmd:str, attr:str) -> Any:
        """
        コマンドの属性を取得します。
        Args:
            mode: 起動モード
            cmd: コマンド
            attr: 属性
        Returns:
            Any: 属性の値
        """
        if mode not in self._options["cmd"]:
            return [f'Unknown mode. ({mode})']
        if cmd is None or cmd == "" or cmd not in self._options["cmd"][mode]:
            return []
        if attr not in self._options["cmd"][mode][cmd]:
            return None
        return self._options["cmd"][mode][cmd][attr]

    def get_cmd_feature(self, mode:str, cmd:str) -> Any:
        """
        コマンドのフューチャーを取得します。
        Args:
            mode: 起動モード
            cmd: コマンド
        Returns:
            feature.Feature: フューチャー
        """
        return self.get_cmd_attr(mode, cmd, 'feature')

    def get_svcmd_feature(self, svcmd:str) -> Any:
        """
        サーバー側のコマンドのフューチャーを取得します。

        Args:
            svcmd: サーバー側のコマンド
        Returns:
            feature.Feature: フューチャー
        """
        if svcmd is None or svcmd == "":
            return None
        if svcmd not in self._options["svcmd"]:
            return None
        return self._options["svcmd"][svcmd]

    def get_cmd_choices(self, mode:str, cmd:str, webmode:bool=False, opt:Dict[str, Any]={}, skip_choice_fn:bool=False) -> List[Dict[str, Any]]:
        """
        コマンドのオプション一覧を取得します。
        Args:
            mode: 起動モード
            cmd: コマンド
            webmode (bool, optional): Webモードからの呼び出し. Defaults to False
            opt (Dict[str, Any], optional): オプション値. Defaults to {}
            skip_choice_fn (bool, optional): choice_fnの実行をスキップする場合True. Defaults to False
        Returns:
            List[Dict[str, Any]]: オプションの選択肢
        """
        opts = self.get_cmd_attr(mode, cmd, "choice")
        ret = []
        for o in opts:
            if type(o) is dict:
                o = o.copy()
            if not skip_choice_fn and 'choice_fn' in o and o['choice_fn'] is not None:
                o['choice'] = o['choice_fn'](o, webmode, opt)
            if not webmode or type(o) is not dict:
                ret.append(o)
                continue
            if 'web' in o and o['web'] == 'mask':
                o['default'] = '********'
            ret.append(o)
        return ret

    def get_cmd_opt(self, mode:str, cmd:str, opt:str, webmode:bool=False, skip_choice_fn:bool=False) -> Dict[str, Any]:
        """
        コマンドのオプションを取得します。
        Args:
            mode: 起動モード
            cmd: コマンド
            opt: オプション
            webmode (bool, optional): Webモードからの呼び出し. Defaults to False
        Returns:
            Dict[str, Any]: オプションの値
        """
        opts = self.get_cmd_choices(mode, cmd, webmode, opt={}, skip_choice_fn=skip_choice_fn)
        for o in opts:
            if 'opt' in o and o['opt'] == opt:
                return o
        return None

    def list_options(self, language:str=None, multi_check:bool=True) -> Dict[str, Any]:
        def _list(ret, key, val, multi_check):
            if type(val) != dict or 'type' not in val:
                return
            opt = dict()
            if val['type'] == Options.T_INT:
                opt['type'] = int
                opt['action'] = 'append' if val['multi'] else None
            elif val['type'] == Options.T_FLOAT:
                opt['type'] = float
                opt['action'] = 'append' if val['multi'] else None
            elif val['type'] == Options.T_BOOL:
                opt['type'] = bool
                opt['action'] = 'store_true'
            elif val['type'] == Options.T_DICT:
                opt['type'] = dict
                if not val['multi']:
                    raise ValueError(f'list_options: The multi must be True if type is dict. key={key}, val={val}')
                opt['action'] = 'append'
            elif val['type'] == Options.T_MLIST:
                if val['multi']:
                    raise ValueError(f'list_options: The multi must be False if type is mlist. key={key}, val={val}')
                opt['type'] = str
                opt['action'] = 'append'
            else:
                opt['type'] = str
                opt['action'] = 'append' if val['multi'] else None
            o = [f'-{val["short"]}'] if "short" in val else []
            o += [f'--{key}']
            opt['help'] = val['description_en'] if not common.is_japan(language=language) else val['description_ja']
            opt['default'] = val['default']
            if val['multi'] and val['default'] is not None and multi_check:
                raise ValueError(f'list_options: The default value must be None if multi is True. key={key}, val={val}')
            opt['opts'] = o
            if val['choice'] is not None:
                opt['choices'] = []
                for c in val['choice']:
                    if type(c) == dict:
                        opt['choices'] += [c['opt']]
                    elif c is not None and c != "":
                        opt['choices'] += [c]
            else:
                opt['choices'] = None
            if 'choice_edit' in val:
                opt['choice_edit'] = val['choice_edit']
            ret[key] = opt
        ret = dict()
        for k, v in self._options.items():
            _list(ret, k, v, multi_check)
        #for mode in self._options["mode"]['choice']:
        for _, cmd in self._options["cmd"].items():
            if type(cmd) is not dict:
                continue
            for _, opt in cmd.items():
                if type(opt) is not dict:
                    continue
                for o in opt["choice"]:
                    if type(o) is not dict:
                        continue
                    _list(ret, o['opt'], o, multi_check)
        return ret

    def mk_opt_list(self, opt:dict, webmode:bool=False) -> List[str]:
        opt_schema = self.get_cmd_choices(opt['mode'], opt['cmd'], webmode, opt, skip_choice_fn=True)
        opt_list = ['-m', opt['mode'], '-c', opt['cmd']]
        file_dict = dict()
        for key, val in opt.items():
            if key in ['capture_stdout', 'capture_maxsize']:
                continue
            schema = [schema for schema in opt_schema if type(schema) is dict and schema['opt'] == key]
            if len(schema) == 0 or val == '':
                continue
            if schema[0]['type'] == Options.T_BOOL:
                if val is True or str(val).lower() == 'true':
                    opt_list.append(f"--{key}")
                continue
            if type(val) == list:
                for v in val:
                    if v is None or v == '':
                        continue
                    opt_list.append(f"--{key}")
                    opt_list.append(shlex.quote(str(v)))
            elif type(val) == dict:
                for k,v in val.items():
                    if k is None or k == '' or v is None or v == '':
                        continue
                    opt_list.append(f"--{key}")
                    opt_list.append(f'{shlex.quote(str(k))}={shlex.quote(str(v))}')
            elif val is not None and val != '':
                opt_list.append(f"--{key}")
                opt_list.append(shlex.quote(str(val)))
            if 'fileio' in schema[0] and schema[0]['fileio'] == 'in' and type(val) != str:
                file_dict[key] = val
        return opt_list, file_dict

    def init_options(self):
        self._options = dict()
        self._options["mode"] = dict(
            opt="mode", short="m", type=Options.T_STR, default=None, required=True, multi=False, hide=True, choice=[],
            description_ja="起動モードを指定します。",
            description_en="Specify the startup mode.",)
        self._options["cmd"] = dict(
            opt="cmd", short="c", type=Options.T_STR, default=None, required=True, multi=False, hide=True, choice=[],
            description_ja="コマンドを指定します。",
            description_en="Specify the command.",)
        self._options["version"] = dict(
            opt="version", short="v", type=Options.T_BOOL, default=None, required=False, multi=False, hide=True, choice=None,
            description_ja="バージョン表示",
            description_en="Display version")
        self._options["useopt"] = dict(
            opt="useopt", short="u", type=Options.T_STR, default=None, required=False, multi=False, hide=True, choice=None,
            description_ja="オプションが保存されているファイルを指定します。",
            description_en="Specify the file where the options are saved.")
        self._options["saveopt"] = dict(
            opt="saveopt", short="s", type=Options.T_BOOL, default=None, required=False, multi=False, hide=True, choice=[True, False],
            description_ja="指定しているオプションを `-u` で指定したファイルに保存します。",
            description_en="Save the specified options to the file specified by `-u`.")
        self._options["debug"] = dict(
            opt="debug", short="d", type=Options.T_BOOL, default=False, required=False, multi=False, hide=True, choice=[True, False], web="readonly",
            description_ja="デバックモードで起動します。",
            description_en="Starts in debug mode.")
        self._options["format"] = dict(
            opt="format", short="f", type=Options.T_BOOL, default=None, required=False, multi=False, hide=True, choice=None,
            description_ja="処理結果を見やすい形式で出力します。指定しない場合json形式で出力します。",
            description_en="Output the processing result in an easy-to-read format. If not specified, output in json format.",)
        self._options["tag"] = dict(
            opt="tag", short="t", type=Options.T_STR, default=None, required=False, multi=True, hide=True, choice=None,
            description_ja="このコマンドのタグを指定します。",
            description_en="Specify the tag for this command.")
        self._options["host"] = dict(
            opt="host", type=Options.T_STR, default=self.default_host, required=True, multi=False, hide=True, choice=None, web="mask",
            description_ja="Redisサーバーのサービスホストを指定します。",
            description_en="Specify the service host of the Redis server.")
        self._options["port"] = dict(
            opt="port", type=Options.T_STR, default=self.default_port, required=True, multi=False, hide=True, choice=None, web="mask",
            description_ja="Redisサーバーのサービスポートを指定します。",
            description_en="Specify the service port of the Redis server.")
        self._options["password"] = dict(
            opt="password", type=Options.T_PASSWD, default=self.default_pass, required=True, multi=False, hide=True, choice=None, web="mask",
            description_ja=f"Redisサーバーのアクセスパスワード(任意)を指定します。省略時は `{self.default_pass}` を使用します。",
            description_en=f"Specify the access password of the Redis server (optional). If omitted, `{self.default_pass}` is used.")
        self._options["svname"] = dict(
            opt="svname", type=Options.T_STR, default=self.default_svname, required=True, multi=False, hide=True, choice=None, web="readonly",
            description_ja=f"サーバーのサービス名を指定します。省略時は `{self.default_svname}` を使用します。",
            description_en=f"Specify the service name of the inference server. If omitted, `{self.default_svname}` is used.")
        self._options["retry_count"] = dict(
            opt="retry_count", type=Options.T_INT, default=3, required=False, multi=False, hide=True, choice=None,
            description_ja="Redisサーバーへの再接続回数を指定します。0以下を指定すると永遠に再接続を行います。",
            description_en="Specifies the number of reconnections to the Redis server.If less than 0 is specified, reconnection is forever.")
        self._options["retry_interval"] = dict(
            opt="retry_interval", type=Options.T_INT, default=5, required=False, multi=False, hide=True, choice=None,
            description_ja="Redisサーバーに再接続までの秒数を指定します。",
            description_en="Specifies the number of seconds before reconnecting to the Redis server.")
        self._options["timeout"] = dict(
            opt="timeout", type=Options.T_INT, default=60, required=False, multi=False, hide=True, choice=None,
            description_ja="サーバーの応答が返ってくるまでの最大待ち時間を指定。",
            description_en="Specify the maximum waiting time until the server responds.")
        self._options["client_data"] = dict(
            opt="client_data", type=Options.T_DIR, default=None, required=False, multi=False, hide=True, choice=None, web="mask",
            description_ja="クライアント側のデータフォルダのパスを指定します。",
            description_en="Specify the path to the client-side data folder.")
        self._options["clmsg_id"] = dict(
            opt="clmsg_id", type=Options.T_STR, default=None, required=False, multi=False, hide=True, choice=None,
            description_ja="クライアントのメッセージIDを指定します。省略した場合はuuid4で生成されます。",
            description_en="Specifies the message ID of the client. If omitted, uuid4 will be generated.")
        self._options["language"] = dict(
            opt="language", type=Options.T_STR, default="ja_JP", required=False, multi=False, hide=True, choice=["ja_JP", "en_US"],
            description_ja="コマンド実行時の言語を指定します。",
            description_en="Specify the language at the time of command execution.")
        self._options["description"] = dict(
            opt="description", type=Options.T_TEXT, default=None, required=False, multi=False, hide=True, choice=None,
            description_ja="このコマンド登録の説明文を指定します。Agentがこのコマンドの用途を理解するのに使用します。",
            description_en="Specifies a description of this command registration, used to help the Agent understand the use of this command.")
        self._options["debug_attach"] = dict(
            opt="debug_attach", short="debug_attach", type=Options.T_BOOL, default=False, required=False, multi=False, hide=True, choice=[True, False],
            description_ja="デバックプロセスへのアタッチを有効にするかどうかを指定します。",
            description_en="Specify whether to enable attaching to the debug process.")
        self._options["debug_attach_port"] = dict(
            opt="debug_attach_port", short="debug_attach_port", type=Options.T_INT, default=5678, required=False, multi=False, hide=True, choice=None,
            description_ja="デバックプロセスにアタッチするポート番号を指定します。",
            description_en="Specify the port number to attach to the debug process.")
        self._options["logsv"] = dict(
            opt="logsv", type=Options.T_BOOL, default=False, required=False, multi=False, hide=True, choice=[False, True],
            description_ja="logsvを有効にします。logsvは複数のプロセスがログファイルへの書き込みを同期するための機能です。すでにlogsvが有効なプロセスがある場合は無視されます。",
            description_en="Enables logsv. Logsv is a feature that synchronizes log file writing among multiple processes. If there is already an active process with logsv enabled, it will be ignored.")
        self._options["output_raw"] = dict(
            opt="output_raw", type=Options.T_BOOL, default=False, required=False, multi=False, hide=True, choice=[False, True],
            description_ja="処理が成功した場合に、処理結果をbase64デコードした状態で標準出力します。複数の結果が含まれる場合は最初の一つだけ出力します。",
            description_en="If the operation is successful, the result is output to standard output in base64-decoded form. If multiple results are returned, only the first one is output.")
        self._options["output_json"] = dict(
            opt="output_json", short="o", type=Options.T_FILE, default=None, required=False, multi=False, hide=True, choice=None, fileio="out",
            description_ja="使用不可：処理結果jsonの保存先ファイルを指定。",
            description_en="Unavailable: Specify the destination file for saving the processing result json.")
        self._options["output_json_append"] = dict(
            opt="output_json_append", short="a", type=Options.T_BOOL, default=False, required=False, multi=False, hide=True, choice=[True, False],
            description_ja="使用不可：処理結果jsonファイルを追記保存します。",
            description_en="Unavailable: Save the processing result json file by appending.")
        self._options["output_no_validate"] = dict(
            opt="output_no_validate", type=Options.T_BOOL, default=False, required=False, multi=False, hide=True, choice=[True, False],
            description_ja="処理結果のバリデーションを無効にします。",
            description_en="Disable validation of the processing result.")
        self._options["capture_stdout"] = dict(
            opt="capture_stdout", type=Options.T_BOOL, default=False, required=False, multi=False, hide=True, choice=[True, False],
            description_ja="使用不可：GUIモードでのみ使用可能です。コマンド実行時の標準出力をキャプチャーし、実行結果画面に表示します。",
            description_en="Unavailable: Available only in GUI mode. Captures standard output during command execution and displays it on the execution result screen.")
        self._options["capture_maxsize"] = dict(
            opt="capture_maxsize", type=Options.T_INT, default=feature.Feature.DEFAULT_CAPTURE_MAXSIZE, required=False, multi=False, hide=True, choice=None,
            description_ja="使用不可：GUIモードでのみ使用可能です。コマンド実行時の標準出力の最大キャプチャーサイズを指定します。",
            description_en="Unavailable: Available only in GUI mode. Specifies the maximum capture size of standard output when executing commands.")
        self._options["cache_clear"] = dict(
            opt="cache_clear", type=Options.T_BOOL, default=False, required=False, multi=False, hide=True, choice=[True, False], web="mask",
            description_ja="キャッシュをクリアする場合は指定します。",
            description_en="Specify if the cache should be cleared.")
        self._options["cache_timeout"] = dict(
            opt="cache_timeout", type=Options.T_INT, default=60, required=False, multi=False, hide=True, choice=None, web="mask",
            description_ja="キャッシュの有効期限（秒）を指定します。",
            description_en="Specify the cache timeout in seconds.")
        self._options["save_mode"] = dict(
            opt="save_mode", type=Options.T_STR, default=None, required=False, multi=False, hide=True, choice=['','add','update'], web="readonly",
            description_ja="保存モードを指定します。 `add` は新規追加、`update` は既存のオプションを更新します。省略した場合はコマンド標準の処理を行います。",
            description_en="Specify the save mode. `add` adds a new option, and `update` updates an existing option. If omitted, the command performs its default action.")
        self._options["signin_user"] = dict(
            opt="signin_user", type=Options.T_STR, default=None, required=False, multi=False, hide=True, choice=None, web="mask",
            description_ja="サインインユーザーを指定します。",
            description_en="Specify the signed-in user.")
        self._options["signin_groups"] = dict(
            opt="signin_groups", type=Options.T_STR, default=None, required=False, multi=True, hide=True, choice=None, web="mask",
            description_ja="サインインユーザーの所属グループを指定します。",
            description_en="Specify the groups to which the signed-in user belongs.")
        self._options["allow_groups"] = dict(
            opt="allow_groups", type=Options.T_STR, default=None, required=False, multi=True, hide=True, choice=None, web="fixed",
            description_ja="コマンドレットの実行を許可するグループを指定します。",
            description_en="Specify the groups that are allowed to run the command-let.")
        self._options["tenant_id"] = dict(
            opt="tenant_id", type=Options.T_STR, default=None, required=False, multi=False, hide=True, choice=None, web="fixed",
            description_ja="テナントIDを指定します。",
            description_en="Specify the tenant ID.")

    def init_debugoption(self):
        for key, mode in self._options["cmd"].items():
            if type(mode) is not dict:
                continue
            mode['opt'] = key
            for k, c in mode.items():
                if type(c) is not dict:
                    continue
                c["opt"] = k
                if "host" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["host"])
                if "port" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["port"])
                if "password" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["password"])
                if "svname" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["svname"])
                if "retry_count" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["retry_count"])
                if "retry_interval" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["retry_interval"])
                if "timeout" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["timeout"])

                if "debug" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["debug"])
                if "tag" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["tag"])
                if "client_data" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["client_data"])
                if "clmsg_id" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["clmsg_id"])
                if "language" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["language"])
                if "description" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["description"])

                if "output_raw" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["output_raw"])
                if "output_json" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["output_json"])
                if "output_json_append" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["output_json_append"])
                if "output_no_validate" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["output_no_validate"])
                if "capture_stdout" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["capture_stdout"])
                if "capture_maxsize" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["capture_maxsize"])
                if "cache_clear" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["cache_clear"])
                if "cache_timeout" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["cache_timeout"])
                if "save_mode" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["save_mode"])
                if "signin_user" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["signin_user"])
                if "signin_groups" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["signin_groups"])
                if "allow_groups" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["allow_groups"])
                if "tenant_id" not in [_o['opt'] for _o in c["choice"]]:
                    c["choice"].append(self._options["tenant_id"])

                if c["opt"] not in [_o['opt'] for _o in self._options["cmd"]["choice"]]:
                    self._options["cmd"]["choice"] += [c]
            self._options["mode"][key] = mode
            self._options["mode"]["choice"] += [mode]

    def load_svcmd(self, package_name:str, prefix:str="cmdbox_", excludes:list=[], appcls=None, ver=None, language:str=None, logger:logging.Logger=None, isloaded:bool=True):
        """
        指定されたパッケージの指定された接頭語を持つモジュールを読み込みます。

        Args:
            package_name (str): パッケージ名
            prefix (str): 接頭語
            excludes (list): 除外するモジュール名のリスト
            appcls (Any): アプリケーションクラス
            ver (Any): バージョンモジュール
            language (str): 言語
            logger (logging.Logger): ロガー
            isloaded (bool): 読み込み済みかどうか
        """
        if "svcmd" not in self._options:
            self._options["svcmd"] = dict()
        if package_name in self._package_names:
            if logger is not None and logger.level == logging.DEBUG:
                logger.debug(f"Package '{package_name}' is already loaded. skip loading features.")
            return
        for mode, f in module.load_features(package_name, prefix, excludes, ref_options=self, appcls=appcls, ver=ver, language=language).items():
            if mode not in self._options["cmd"]:
                self._options["cmd"][mode] = dict()
            for cmd, opt in f.items():
                self._options["cmd"][mode][cmd] = opt
                fobj:feature.Feature = opt['feature']
                if not isloaded and logger is not None and logger.level == logging.DEBUG:
                    logger.debug(f"loaded features: mode={mode}, cmd={cmd}, {fobj}")
                svcmd = fobj.get_svcmd()
                if svcmd is not None:
                    self._options["svcmd"][svcmd] = fobj
                jadge = self.check_agentrule(mode, cmd, logger)
                if jadge == 'deny': opt['use_agent'] = False
                if jadge == 'allow': opt['use_agent'] = True
                if 'use_agent' not in opt: opt['use_agent'] = False
        self._package_names.append(package_name)
        self.init_debugoption()
    
    def is_features_loaded(self, ftype:str) -> bool:
        """
        指定されたフィーチャータイプが読み込まれているかどうかを返します。

        Args:
            ftype (str): フィーチャータイプ
        Returns:
            bool: 読み込まれているかどうか
        """
        return ftype in self.features_loaded and self.features_loaded[ftype]

    def _load_features_yml(self, tenant_id:str, ver, logger:logging.Logger=None):
        # cmdboxを拡張したアプリをカスタマイズするときのfeatures.ymlを読み込む
        features_yml = Path(f'.{ver.__appid__}') / 'features.yml'
        if tenant_id:
            features_yml = Path(f'.{ver.__appid__}') / tenant_id / 'features.yml'
        if not features_yml.exists() or not features_yml.is_file():
            # cmdboxを拡張したアプリの組み込みfeatures.ymlを読み込む
            features_yml = Path(ver.__file__).parent / 'extensions' / 'features.yml'
        #if not features_yml.exists() or not features_yml.is_file():
        #    features_yml = Path('.samples/features.yml')
        if features_yml.exists() and features_yml.is_file():
            if self.features_yml_data is None:
                self.features_yml_data = yml = common.load_yml(features_yml, nolock=True)
                if logger.level == logging.DEBUG:
                    logger.debug(f"load features.yml: {features_yml}, data: {yml}")
            else:
                yml = self.features_yml_data
            if 'license' in yml:
                del yml['license']
            return yml
        return None

    def load_features_file(self, ftype:str, func, tenant_id:str, appcls, ver, language, logger:logging.Logger=None):
        """
        フィーチャーファイル（features.yml）を読み込みます。

        Args:
            ftype (str): フィーチャータイプ。cli又はweb
            tenant_id (str): テナントID
            func (Any): フィーチャーの処理関数
            appcls (Any): アプリケーションクラス
            ver (Any): バージョンモジュール
            language (str): 言語設定
            logger (logging.Logger): ロガー
        """
        # 読込み済みかどうかの判定
        if self.is_features_loaded(ftype):
            return
        yml = self._load_features_yml(tenant_id, ver, logger)
        if yml is None: return
        if 'features' not in yml:
            raise Exception('features.yml is invalid. (The root element must be "features".)')
        if ftype not in yml['features']:
            raise Exception(f'features.yml is invalid. (There is no “{ftype}” in the “features” element.)')
        if yml['features'][ftype] is None:
            return
        if type(yml['features'][ftype]) is not list:
            raise Exception(f'features.yml is invalid. (The “features.{ftype} element must be a list. {ftype}={yml["features"][ftype]})')
        for data in yml['features'][ftype]:
            if type(data) is not dict:
                raise Exception(f'features.yml is invalid. (The “features.{ftype}” element must be a list element must be a dictionary. data={data})')
            if 'package' not in data:
                raise Exception(f'features.yml is invalid. (The “package” element must be in the dictionary of the list element of the “features.{ftype}” element. data={data})')
            if 'prefix' not in data:
                raise Exception(f'features.yml is invalid. (The prefix element must be in the dictionary of the list element of the “features.{ftype}” element. data={data})')
            if data['package'] is None or data['package'] == "":
                continue
            if data['prefix'] is None or data['prefix'] == "":
                continue
            exclude_modules = []
            if 'exclude_modules' in data:
                if type(data['exclude_modules']) is not list:
                    raise Exception(f'features.yml is invalid. (The “exclude_modules” element must be a list element. data={data})')
                exclude_modules = data['exclude_modules']
            func(data['package'], data['prefix'], exclude_modules, appcls, ver, language, logger, self.is_features_loaded(ftype))
            self.features_loaded[ftype] = True

    def load_features_args(self, args_dict:Dict[str, Any], language:str=None, multi_check:bool=True):
        yml = self.features_yml_data
        if yml is None:
            return
        if 'args' not in yml or 'cli' not in yml['args']:
            return

        opts = self.list_options(language=language, multi_check=multi_check)
        def _cast(self, key, val):
            for opt in opts.values():
                if f"--{key}" in opt['opts']:
                    if opt['type'] == int:
                        return int(val)
                    elif opt['type'] == float:
                        return float(val)
                    elif opt['type'] == bool:
                        return True
                    else:
                        return eval(val)
            return None

        for rule in yml['args']['cli']:
            if type(rule) is not dict:
                raise Exception(f'features.yml is invalid. (The “args.cli” element must be a list element must be a dictionary. rule={rule})')
            if 'rule' not in rule:
                raise Exception(f'features.yml is invalid. (The “rule” element must be in the dictionary of the list element of the “args.cli” element. rule={rule})')
            if rule['rule'] is None:
                continue
            if 'default' not in rule and 'coercion' not in rule:
                raise Exception(f'features.yml is invalid. (The “default” or “coercion” element must be in the dictionary of the list element of the “args.cli” element. rule={rule})')
            if len([rk for rk in rule['rule'] if rk not in args_dict or rule['rule'][rk] != args_dict[rk]]) > 0:
                continue
            if 'default' in rule and rule['default'] is not None:
                for dk, dv in rule['default'].items():
                    if dk not in args_dict or args_dict[dk] is None:
                        if type(dv) == list:
                            args_dict[dk] = [_cast(self, dk, v) for v in dv]
                        else:
                            args_dict[dk] = _cast(self, dk, dv)
            if 'coercion' in rule and rule['coercion'] is not None:
                for ck, cv in rule['coercion'].items():
                    if type(cv) == list:
                        args_dict[ck] = [_cast(self, ck, v) for v in cv]
                    else:
                        args_dict[ck] = _cast(self, ck, cv)

    def load_features_aliases_cli(self, logger:logging.Logger):
        yml = self.features_yml_data
        if yml is None: return
        if self.aliases_loaded_cli: return
        if 'aliases' not in yml or 'cli' not in yml['aliases']:
            return

        opt_cmd = self._options["cmd"].copy()
        for rule in yml['aliases']['cli']:
            if type(rule) is not dict:
                raise Exception(f'features.yml is invalid. (The aliases.cli” element must be a list element must be a dictionary. rule={rule})')
            if 'source' not in rule:
                raise Exception(f'features.yml is invalid. (The source element must be in the dictionary of the list element of the aliases.cli” element. rule={rule})')
            if 'target' not in rule:
                raise Exception(f'features.yml is invalid. (The target element must be in the dictionary of the list element of the aliases.cli” element. rule={rule})')
            if rule['source'] is None or rule['target'] is None:
                if logger.level == logging.DEBUG:
                    logger.debug(f'Skip cli rule in features.yml. (The source or target element is None. rule={rule})')
                continue
            if type(rule['source']) is not dict:
                raise Exception(f'features.yml is invalid. (The aliases.cli.source” element must be a dictionary element must. rule={rule})')
            if type(rule['target']) is not dict:
                raise Exception(f'features.yml is invalid. (The aliases.cli.target element must be a dictionary element must. rule={rule})')
            if 'mode' not in rule['source'] or 'cmd' not in rule['source']:
                raise Exception(f'features.yml is invalid. (The aliases.cli.source element must have "mode" and "cmd" specified. rule={rule})')
            if 'mode' not in rule['target'] or 'cmd' not in rule['target']:
                raise Exception(f'features.yml is invalid. (The aliases.cli.target element must have "mode" and "cmd" specified. rule={rule})')
            if rule['source']['mode'] is None or rule['source']['cmd'] is None:
                if logger.level == logging.DEBUG:
                    logger.debug(f'Skip cli rule in features.yml. (The source mode or cmd element is None. rule={rule})')
                continue
            if rule['target']['mode'] is None or rule['target']['cmd'] is None:
                if logger.level == logging.DEBUG:
                    logger.debug(f'Skip cli rule in features.yml. (The target mode or cmd element is None. rule={rule})')
                continue
            tgt_move = True if 'move' in rule['target'] and rule['target']['move'] else False
            reg_src_cmd = re.compile(rule['source']['cmd'])
            for mk, mv in opt_cmd.items():
                if type(mv) is not dict: continue
                if mk != rule['source']['mode']: continue
                src_mode = mk
                tgt_mode = rule['target']['mode']
                self._options["cmd"][tgt_mode] = dict() if tgt_mode not in self._options["cmd"] else self._options["cmd"][tgt_mode]
                self._options["mode"][tgt_mode] = dict() if tgt_mode not in self._options["mode"] else self._options["mode"][tgt_mode]
                find = False
                for ck, cv in mv.copy().items():
                    if type(cv) is not dict: continue
                    ck_match:re.Match = reg_src_cmd.search(ck)
                    if ck_match is None: continue
                    find = True
                    src_cmd = ck
                    tgt_cmd = rule['target']['cmd'].format(*([ck_match.string]+list(ck_match.groups())))
                    cv = cv.copy()
                    cv['opt'] = tgt_cmd
                    # cmd/[target mode]/[target cmd]に追加
                    self._options["cmd"][tgt_mode][tgt_cmd] = cv
                    # mode/[target mode]/[target cmd]に追加
                    self._options["mode"][tgt_mode][tgt_cmd] = cv
                    # mode/choiceにtarget modeがない場合は追加
                    found_mode_choice = False
                    for i, me in enumerate(self._options["mode"]["choice"]):
                        if me['opt'] == tgt_mode:
                            me[tgt_cmd] = cv.copy()
                            found_mode_choice = True
                        # 移動の場合は元を削除
                        if tgt_move and me['opt'] == src_mode and src_cmd in me:
                            del me[src_cmd]
                    if not found_mode_choice:
                        self._options["mode"]["choice"].append({'opt':tgt_mode, tgt_cmd:cv})
                    # cmd/choiceにtarget cmdがない場合は追加
                    found_cmd_choice = False
                    for i, ce in enumerate(self._options["cmd"]["choice"]):
                        if ce['opt'] == tgt_cmd:
                            self._options["cmd"]["choice"][i] = cv
                            found_cmd_choice = True
                        # 移動の場合は元を削除(この処理をするとモード違いの同名コマンドが使えなくなるのでコメントアウト)
                        #if tgt_move and ce['opt'] == src_cmd:
                        #    self._options["cmd"]["choice"].remove(ce)
                    if not found_cmd_choice:
                        self._options["cmd"]["choice"].append(cv)
                    # 移動の場合は元を削除
                    if tgt_move:
                        if logger.level == logging.DEBUG:
                            logger.debug(f'move command: src=({src_mode},{src_cmd}) -> tgt=({tgt_mode},{tgt_cmd})')
                        if src_cmd in self._options["cmd"][src_mode]:
                            del self._options["cmd"][src_mode][src_cmd]
                    else:
                        if logger.level == logging.DEBUG:
                            logger.debug(f'copy command: src=({src_mode},{src_cmd}) -> tgt=({tgt_mode},{tgt_cmd})')
                if not find:
                    logger.warning(f'Skip cli rule in features.yml. (Command matching the rule not found. rule={rule})')
                if len(self._options["cmd"][src_mode]) == 1:
                    del self._options["cmd"][src_mode]
                if len(self._options["mode"][src_mode]) == 1:
                    del self._options["mode"][src_mode]
        self.aliases_loaded_cli = True

    def load_features_aliases_web(self, routes:List[Route], logger:logging.Logger):
        yml = self.features_yml_data
        if yml is None: return
        if self.aliases_loaded_web: return
        if routes is None or type(routes) is not list or len(routes) == 0:
            raise Exception(f'routes is invalid. (The routes must be a list element.) routes={routes}')
        if 'aliases' not in yml or 'web' not in yml['aliases']:
            return

        for rule in yml['aliases']['web']:
            if type(rule) is not dict:
                raise Exception(f'features.yml is invalid. (The aliases.web element must be a list element must be a dictionary. rule={rule})')
            if 'source' not in rule:
                raise Exception(f'features.yml is invalid. (The source element must be in the dictionary of the list element of the aliases.web element. rule={rule})')
            if 'target' not in rule:
                raise Exception(f'features.yml is invalid. (The target element must be in the dictionary of the list element of the aliases.web element. rule={rule})')
            if rule['source'] is None or rule['target'] is None:
                if logger.level == logging.DEBUG:
                    logger.debug(f'Skip web rule in features.yml. (The source or target element is None. rule={rule})')
                continue
            if type(rule['source']) is not dict:
                raise Exception(f'features.yml is invalid. (The aliases.web.source” element must be a dictionary element must. rule={rule})')
            if type(rule['target']) is not dict:
                raise Exception(f'features.yml is invalid. (The aliases.web.target element must be a dictionary element must. rule={rule})')
            if 'path' not in rule['source']:
                raise Exception(f'features.yml is invalid. (The aliases.web.source element must have "path" specified. rule={rule})')
            if 'path' not in rule['target']:
                raise Exception(f'features.yml is invalid. (The aliases.web.target element must have "path" specified. rule={rule})')
            if rule['source']['path'] is None:
                if logger.level == logging.DEBUG:
                    logger.debug(f'Skip web rule in features.yml. (The source path element is None. rule={rule})')
                continue
            if rule['target']['path'] is None:
                if logger.level == logging.DEBUG:
                    logger.debug(f'Skip web rule in features.yml. (The target path element is None. rule={rule})')
                continue
            tgt_move = True if 'move' in rule['target'] and rule['target']['move'] else False
            reg_src_path = re.compile(rule['source']['path'])
            find = False
            for route in routes.copy():
                if not isinstance(route, APIRoute):
                    continue
                route_path = route.path
                path_match:re.Match = reg_src_path.search(route_path)
                if path_match is None: continue
                find = True
                tgt_Path = rule['target']['path'].format(*([path_match.string]+list(path_match.groups())))
                tgt_route = APIRoute(tgt_Path, route.endpoint, methods=route.methods, name=route.name,
                                  include_in_schema=route.include_in_schema)
                routes.append(tgt_route)
                if tgt_move:
                    if logger.level == logging.DEBUG:
                        logger.debug(f'move route: src=({route_path}) -> tgt=({tgt_Path})')
                    routes.remove(route)
                else:
                    if logger.level == logging.DEBUG:
                        logger.debug(f'copy route: src=({route_path}) -> tgt=({tgt_Path})')
            if not find:
                logger.warning(f'Skip web rule in features.yml. (Command matching the rule not found. rule={rule})')
        self.aliases_loaded_web = True

    def load_features_audit(self, logger:logging.Logger):
        yml = self.features_yml_data
        if yml is None: return
        if self.audit_loaded: return
        if 'audit' not in yml: return
        if 'enabled' not in yml['audit']:
            raise Exception('features.yml is invalid. (The audit element must have "enabled" specified.)')
        if not yml['audit']['enabled']: return
        # フューチャーのoptions
        if 'options' not in yml['audit']:
            raise Exception('features.yml is invalid. (The audit element must have "options" specified.)')
        audit_base_args = yml['audit']['options'].copy()
        self.audit_write_args = audit_base_args.copy()
        self.audit_search_args = audit_base_args.copy()
        # writeフューチャー
        if 'write' not in yml['audit']:
            raise Exception('features.yml is invalid. (The audit element must have "write" specified.)')
        if 'mode' not in yml['audit']['write']:
            raise Exception('features.yml is invalid. (The audit.write element must have "mode" specified.)')
        if 'cmd' not in yml['audit']['write']:
            raise Exception('features.yml is invalid. (The audit.write element must have "cmd" specified.)')
        self.audit_write:feature.Feature = self.get_cmd_feature(
            yml['audit']['write']['mode'], yml['audit']['write']['cmd'])
        self.audit_write_args.update(yml['audit']['write'])
        # searchフューチャー
        if 'search' not in yml['audit']:
            raise Exception('features.yml is invalid. (The audit element must have "search" specified.)')
        if 'mode' not in yml['audit']['search']:
            raise Exception('features.yml is invalid. (The audit.search element must have "mode" specified.)')
        if 'cmd' not in yml['audit']['search']:
            raise Exception('features.yml is invalid. (The audit.search element must have "cmd" specified.)')
        self.audit_search:feature.Feature = self.get_cmd_feature(
            yml['audit']['search']['mode'], yml['audit']['search']['cmd'])
        self.audit_search_args.update(yml['audit']['search'])
        self.audit_loaded = True

    def load_features_agentrule(self, logger:logging.Logger):
        yml = self.features_yml_data
        if yml is None: return
        if self.agentrule_loaded: return
        if 'agentrule' not in yml: return
        if 'policy' not in yml['agentrule']:
            raise Exception('features.yml is invalid. (The agentrule element must have "policy" specified.)')
        if yml['agentrule']['policy'] not in ['allow', 'deny', 'default']:
            raise Exception('features.yml is invalid. (The policy element must specify allow, deny, or default.)')
        if 'rules' not in yml['agentrule']:
            raise Exception('features.yml is invalid. (The agentrule element must have "rules" specified.)')
        for rule in yml['agentrule']['rules']:
            if 'mode' not in rule:
                rule['mode'] = None
            if 'cmds' not in rule:
                rule['cmds'] = []
            if rule['mode'] is None and len(rule['cmds']) > 0:
                raise Exception('features.yml is invalid. (When “cmds” is specified, “mode” must be specified.)')
            if 'rule' not in rule:
                raise Exception('features.yml is invalid. (The agentrule.rules element must have "rule" specified.)')
        self.agentrule_loaded = True

    def check_agentrule(self, mode:str, cmd:str, logger:logging.Logger) -> str:
        """
        エージェントが使用してよいコマンドかどうかをチェックします

        Args:
            mode (str): モード
            cmd (str): コマンド

        Returns:
            str: 認可されたかどうか ('allow', 'deny', or 'default')
        """
        if not self.agentrule_loaded:
            return 'deny'
        # コマンドチェック
        jadge = self.features_yml_data['agentrule']['policy']
        for rule in self.features_yml_data['agentrule']['rules']:
            if rule['mode'] is not None:
                if rule['mode'] != mode:
                    continue
                if len([c for c in rule['cmds'] if cmd == c]) <= 0:
                    continue
            jadge = rule['rule']
        if logger.level == logging.DEBUG:
            logger.debug(f"agent rule: mode={mode}, cmd={cmd}: {jadge}")
        return jadge

    AT_USER = 'user'
    AT_ADMIN = 'admin'
    AT_SYSTEM = 'system'
    AT_AUTH = 'auth'
    AT_EVENT = 'event'
    AUDITS = [AT_USER, AT_ADMIN, AT_SYSTEM, AT_AUTH, AT_EVENT]

    @staticmethod
    def audit(body:Dict[str, Any]=None, audit_type:str=None, tags:List[str]=None, src:str=None) -> int:
        """
        監査ログを書き込む関数を返します。
        デコレーターとして使用することができます。

        Args:
            body (Dict[str, Any]): 監査ログの内容
            audit_type (str): 監査の種類
            tags (List[str]): メッセージのタグ
            src (str): メッセージの発生源

        Returns:
            int: レスポンスコード
        """
        self = Options.getInstance()
        if body is None:
            body = dict()
        if body is not None and type(body) is not dict:
            raise Exception('body is invalid. (The body must be a dictionary element.)')
        if audit_type is not None and audit_type not in Options.AUDITS:
            raise Exception(f'audit_type is invalid. (The audit_type must be one of the following: {Options.AUDITS})')
        tags = tags if tags is not None else []
        if tags is not None and type(tags) is not list:
            raise Exception('clmsg_tag is invalid. (The clmsg_tag must be a list element.)')
        def _audit_write(func):
            @functools.wraps(func)
            def _wrapper(*args, **kwargs):
                self.audit_exec(*args, body=body, audit_type=audit_type, tags=tags, src=src, **kwargs)
                ret = func(*args, **kwargs)
                return ret
            return _wrapper
        return _audit_write

    def audit_exec(self, *args, body:Dict[str, Any]=None, audit_type:str=None, tags:List[str]=None, src:str=None, title:str=None, user:str=None, **kwargs) -> Dict[str, Any]:
        """
        監査ログを書き込みます。

        Args:
            args (Any): 呼び出し元で使用している引数
            body (Dict[str, Any]): 監査ログの内容
            audit_type (str): 監査の種類
            tags (List[str]): メッセージのタグ
            src (str): メッセージの発生源
            title (str): メッセージのタイトル
            user (str): メッセージを発生させたユーザー名
            kwargs (Any): 呼び出し元で使用しているキーワード引数
        """
        if not hasattr(self, 'audit_write_args') or self.audit_write_args is None:
            return
        yml = self.features_yml_data
        if yml is None or 'audit' not in yml or 'enabled' not in yml['audit'] or not yml['audit']['enabled']:
            return
        if not hasattr(self, 'audit_write') or self.audit_write is None:
            raise Exception('audit write feature is not found.')
        clmsg_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S') + common.get_tzoffset_str()
        opt = self.audit_write_args.copy()
        opt['audit_type'] = audit_type
        opt['clmsg_id'] = str(uuid.uuid4())
        opt['clmsg_date'] = clmsg_date
        opt['clmsg_src'] = opt['clmsg_src'] if 'clmsg_src' in opt else None
        opt['clmsg_title'] = opt['clmsg_title'] if 'clmsg_title' in opt else None
        opt['clmsg_user'] = user
        opt['clmsg_tag'] = tags
        opt['format'] = False if opt.get('format') is None else opt['format']
        opt['output_json'] = None if opt.get('output_json') is None else opt['output_json']
        opt['output_json_append'] = False if opt.get('output_json_append') is None else opt['output_json_append']
        opt['host'] = 'localhost' if opt.get('host') is None else opt['host']
        opt['port'] = 6379 if opt.get('port') is None else opt['port']
        opt['password'] = 'password' if opt.get('password') is None else opt['password']
        opt['svname'] = 'server' if opt.get('svname') is None else opt['svname']
        opt['retry_count'] = 1 if opt.get('retry_count') is None else opt['retry_count']
        opt['retry_interval'] = 1 if opt.get('retry_interval') is None else opt['retry_interval']
        opt['timeout'] = 5 if opt.get('timeout') is None else opt['timeout']
        opt['pg_enabled'] = False if opt.get('pg_enabled') is None else opt['pg_enabled']
        opt['pg_host'] = 'localhost' if opt.get('pg_host') is None else opt['pg_host']
        opt['pg_port'] = 5432 if opt.get('pg_port') is None else opt['pg_port']
        opt['pg_user'] = 'postgres' if opt.get('pg_user') is None else opt['pg_user']
        opt['pg_password'] = 'postgres' if opt.get('pg_password') is None else opt['pg_password']
        opt['pg_dbname'] = 'audit' if opt.get('pg_dbname') is None else opt['pg_dbname']
        opt['retention_period_days'] = 365 if opt.get('retention_period_days') is None else opt['retention_period_days']
        opt['buffered_interval'] = 30 if opt.get('buffered_interval') is None else opt['buffered_interval']
        opt['exclude_audit_type'] = [] if not opt.get('exclude_audit_type',[]) else opt['exclude_audit_type']
        opt['exclude_clmsg_src'] = [] if not opt.get('exclude_clmsg_src',[]) else opt['exclude_clmsg_src']
        opt['exclude_clmsg_title'] = [] if not opt.get('exclude_clmsg_title',[]) else opt['exclude_clmsg_title']
        opt['exclude_clmsg_tag'] = [] if not opt.get('exclude_clmsg_tag',[]) else opt['exclude_clmsg_tag']
        logger = self.default_logger
        if isinstance(body, FormData):
            body = dict(**body)
        clmsg_body = body.copy() if body is not None else dict()
        func_feature = None
        audited_by = True
        for arg in list(args) + list(kwargs.values()):
            if isinstance(arg, logging.Logger): logger = arg
            elif isinstance(arg, argparse.Namespace):
                mode = arg.mode if hasattr(arg, 'mode') else None
                cmd = arg.cmd if hasattr(arg, 'cmd') else None
                if mode is not None and cmd is not None:
                    cmd_tag = f"{mode}_{cmd}"
                    if not opt.get('clmsg_tag',[]): opt['clmsg_tag'] = []
                    if cmd_tag not in opt['clmsg_tag']:
                        opt['clmsg_tag'].append(cmd_tag)
                    opt_schema = self.get_cmd_choices(mode, cmd, True, opt, skip_choice_fn=True)
                    for key, val in arg.__dict__.items():
                        if key in ['capture_stdout', 'capture_maxsize']:
                            continue
                        schema = [schema for schema in opt_schema if type(schema) is dict and schema['opt'] == key]
                        if len(schema) == 0 or val == '' or val is None:
                            continue
                        if 'web' in schema[0] and schema[0]['type'] == self.T_PASSWD:
                            clmsg_body[key] = '********'
                        if 'web' in schema[0] and schema[0]['web'] == 'mask':
                            clmsg_body[key] = '********'
                        else:
                            clmsg_body[key] = common.to_str(val, 100)
                        opt[key] = val
                if hasattr(arg, 'redis_host'): opt['host'] = arg.redis_host
                if hasattr(arg, 'redis_port'): opt['port'] = arg.redis_port
                if hasattr(arg, 'redis_password'): opt['password'] = arg.redis_password
                if hasattr(arg, 'svname'): opt['svname'] = arg.svname
                if hasattr(arg, 'clmsg_id'): opt['clmsg_id'] = arg.clmsg_id
                if hasattr(arg, 'client_only'): opt['client_only'] = arg.client_only
            elif isinstance(arg, web.Web):
                opt['host'] = arg.redis_host
                opt['port'] = arg.redis_port
                opt['password'] = arg.redis_password
                opt['svname'] = arg.svname
                opt['client_only'] = arg.client_only
            elif isinstance(arg, feature.Feature):
                func_feature = arg
                opt['clmsg_src'] = func_feature.__class__.__name__
            elif isinstance(arg, Request) or isinstance(arg, WebSocket):
                if 'signin' in arg.session and arg.session['signin'] is not None and 'name' in arg.session['signin']:
                    opt['clmsg_user'] = arg.session['signin']['name']
                    if opt['audit_type'] is None:
                        opt['audit_type'] = Options.AT_ADMIN if 'admin' in arg.session['signin']['groups'] else Options.AT_USER
                    opt['clmsg_id'] = arg.session['signin']['clmsg_id'] if 'clmsg_id' in arg.session['signin'] else opt['clmsg_id']
                    arg.session['signin']['clmsg_id'] = opt['clmsg_id']
                opt['clmsg_src'] = arg.url.path
        opt['clmsg_body'] = clmsg_body
        opt['audit_type'] = opt['audit_type'] if opt['audit_type'] else Options.AT_EVENT
        if src is not None and src != "":
            opt['clmsg_src'] = src
        if title is not None and title != "":
            opt['clmsg_title'] = title
        audit_write_args = argparse.Namespace(**{k:common.chopdq(v) for k,v in opt.items()})
        if func_feature is None or func_feature is not None and func_feature.audited_by(logger, audit_write_args):
            common.exec_sync(self.audit_write.apprun, logger, audit_write_args, tm=0.0, pf=[])
        ret = self.audit_write_args.copy()
        del ret['mode']
        del ret['cmd']
        ret['pg_enabled'] = opt.get('pg_enabled')
        ret['pg_host'] = opt.get('pg_host')
        ret['pg_port'] = opt.get('pg_port')
        ret['pg_user'] = opt.get('pg_user')
        ret['pg_password'] = opt.get('pg_password')
        ret['pg_dbname'] = opt.get('pg_dbname')
        ret['retention_period_days'] = opt.get('retention_period_days')
        ret['buffered_interval'] = opt.get('buffered_interval')
        return ret