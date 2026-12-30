from cryptography.fernet import Fernet
from fastapi.responses import RedirectResponse
from importlib import resources
from pathlib import Path
from rich.console import Console
from tabulate import tabulate
from typing import List, Tuple, Dict, Any, Union
import argparse
import asyncio
import datetime
import functools
import logging
import logging.config
import locale
import hashlib
import io
import inspect
import json
import numpy as np
import os
import random
import shutil
import string
import re
import requests
import subprocess
import tempfile
import time
import yaml
import sys
import threading
import types
import uuid
import warnings


def deprecated(message="この関数は非推奨です。"):
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            warnings.warn(
                f"{func.__name__} は非推奨です: {message}",
                category=DeprecationWarning,
                stacklevel=2
            )
            return func(*args, **kwargs)
        return wrapper
    return decorator

def gen_uuid() -> str:
    """
    UUIDを生成します。

    Returns:
        str: 生成したUUID
    """
    return str(uuid.uuid4())

def mklogdir(data:Path) -> Path:
    """
    ログディレクトリを作成します。

    Args:
        logdir (Path, optional): ログディレクトリのパス. Defaults to Path.cwd()/'log'.

    Returns:
        作成したログディレ作成したログディレクトリのパス
    """
    logdir = Path(data) / '.logs' if data is not None else HOME_DIR / '.logs'
    if not logdir.exists():
        return mkdirs(logdir)
    return logdir

def load_yml(yml_path:Path, nolock=True) -> dict:
    """
    YAMLファイルを読み込みます。

    Args:
        yml_path (Path): YAMLファイルのパス
        nolock (bool, optional): 排他ロックを行わない場合はTrue. Defaults to True.

    Returns:
        dict: 読み込んだYAMLファイルの内容
    """
    def _r(f):
        return yaml.safe_load(f)
    return load_file(yml_path, _r, nolock=nolock)

def save_yml(yml_path:Path, data:dict, nolock=True) -> None:
    """
    YAMLファイルに書き込みます。

    Args:
        yml_path (Path): YAMLファイルのパス
        data (dict): 書き込むデータ
        nolock (bool, optional): 排他ロックを行わない場合はTrue. Defaults to True.
    """
    def _w(f):
        yaml.dump(data, f, default_flow_style=False, sort_keys=False)
    save_file(yml_path, _w, nolock=nolock)

def load_file(file_path:Path, func, mode='r', encoding='utf-8', nolock=True, retry_count:int=5, retry_wait:float=1.0) -> Any:
    """
    ファイルを読み込みます。読み込み時に排他ロックします。

    Args:
        file_path (Path): ファイルのパス
        func: 読み込んだデータを処理する関数
        mode (str, optional): ファイルモード. Defaults to 'r'.
        encoding (str, optional): エンコーディング. Defaults to 'utf-8'.
        nolock (bool, optional): 排他ロックを行わない場合はTrue. Defaults to True.
        retry_count (int, optional): PermissionError発生時のリトライ回数. Defaults to 5.
        retry_wait (float, optional): PermissionError発生時の待機秒数. Defaults to 1.0.
    """
    def _load(file_path, func, mode, encoding):
        if 'b' in mode:
            with open(file_path, mode) as f:
                return func(f)
        else:
            with open(file_path, mode, encoding=encoding) as f:
                return func(f)
    if nolock:
        return _load(file_path, func, mode, encoding)
    lock_file = f'{file_path}.lock'
    last_error = None
    for attempt in range(retry_count):
        try:
            with open(lock_file, 'w') as fd:
                try:
                    if sys.platform == 'win32':
                        import msvcrt
                        msvcrt.locking(fd.fileno(), msvcrt.LK_LOCK, 0)
                    else:
                        import fcntl
                        fcntl.lockf(fd, fcntl.LOCK_EX)
                    return _load(file_path, func, mode, encoding)
                finally:
                    if sys.platform == 'win32':
                        msvcrt.locking(fd.fileno(), msvcrt.LK_UNLCK, 0)
                    else:
                        fcntl.lockf(fd, fcntl.LOCK_UN)
        except PermissionError as e:
            last_error = e
            if attempt >= retry_count - 1:
                raise
            time.sleep(retry_wait)
        finally:
            try:
                os.remove(lock_file)
            except:
                pass
    if last_error is not None:
        raise last_error

def save_file(file_path:Path, func, mode='w', encoding='utf-8', nolock=True, meta:Dict[str, Any]=None, retry_count:int=5, retry_wait:float=1.0) -> None:
    """
    ファイルに書き込みます。書き込み時に排他ロックします。

    Args:
        file_path (Path): ファイルのパス
        func: 書き込む関数
        mode (str, optional): ファイルモード. Defaults to 'w'.
        encoding (str, optional): エンコーディング. Defaults to 'utf-8'.
        nolock (bool, optional): 排他ロックを行わない場合はTrue. Defaults to True.
        meta (Dict[str, Any], optional): メタデータ. Defaults to None.
        retry_count (int, optional): PermissionError発生時のリトライ回数. Defaults to 5.
        retry_wait (float, optional): PermissionError発生時の待機秒数. Defaults to 1.0.
    """
    def _save(file_path, func, mode, encoding, meta):
        if 'b' in mode:
            with open(file_path, mode) as f:
                func(f)
        else:
            with open(file_path, mode, encoding=encoding) as f:
                func(f)
        save_meta(file_path, meta, encoding=encoding)
    if nolock:
        _save(file_path, func, mode, encoding, meta)
        return
    lock_file = f'{file_path}.lock'
    last_error = None
    for attempt in range(retry_count):
        try:
            with open(lock_file, 'w') as fd:
                try:
                    if sys.platform == 'win32':
                        import msvcrt
                        msvcrt.locking(fd.fileno(), msvcrt.LK_LOCK, 0)
                    else:
                        import fcntl
                        fcntl.lockf(fd, fcntl.LOCK_EX)
                    _save(file_path, func, mode, encoding, meta)
                    return
                finally:
                    if sys.platform == 'win32':
                        msvcrt.locking(fd.fileno(), msvcrt.LK_UNLCK, 0)
                    else:
                        fcntl.lockf(fd, fcntl.LOCK_UN)
        except PermissionError as e:
            last_error = e
            if attempt >= retry_count - 1:
                raise
            time.sleep(retry_wait)
        finally:
            try:
                os.remove(lock_file)
            except:
                pass
    if last_error is not None:
        raise last_error

def save_meta(file_path:Path, meta:Dict[str, Any], encoding='utf-8', format:str='%Y/%m/%d %H:%M:%S') -> Dict[str, Any]:
    """
    メタデータを保存します。

    Args:
        file_path (Path): ファイルのパス
        meta (Dict[str, Any]): メタデータ
        encoding (str, optional): エンコーディング. Defaults to 'utf-8'.
        format (str, optional): 日時フォーマット. Defaults to '%Y/%m/%d %H:%M:%S'.
    Returns:
        Dict[str, Any]: 保存したメタデータ
    """
    if meta is None or type(meta) is not dict or len(meta) == 0:
        return {}
    meta_dir = Path(file_path).parent / '.meta'
    if meta_dir.is_file():
        os.remove(meta_dir)
    meta_dir.mkdir(parents=True, exist_ok=True)
    meta_file = meta_dir / f'{Path(file_path).name}.json'
    old_meta = load_meta(file_path, encoding=encoding, format=format)
    with open(meta_file, 'w', encoding=encoding) as f:
        meta = {k: v for k, v in {**old_meta, **meta}.items() if v}
        json.dump(meta, f)
        return meta

def load_meta(file_path:Path, encoding='utf-8', format:str='%Y/%m/%d %H:%M:%S') -> Dict[str, Any]:
    """
    メタデータを読み込みます。

    Args:
        file_path (Path): ファイルのパス
        encoding (str, optional): エンコーディング. Defaults to 'utf-8'.
        format (str, optional): 日時フォーマット. Defaults to '%Y/%m/%d %H:%M:%S'.

    Returns:
        Dict[str, Any]: 読み込んだメタデータ
    """
    meta_dir = Path(file_path).parent / '.meta'
    if meta_dir.is_file():
        os.remove(meta_dir)
    meta_file = meta_dir / f'{Path(file_path).name}.json'
    if not meta_file.exists():
        return {}
    with open(meta_file, 'r', encoding=encoding) as f:
        ret = json.load(f)
        format_dtvalue(ret, format)
        return ret

def format_dtvalue(d:Union[dict, str], format:str='%Y/%m/%d %H:%M:%S') -> None:
    """
    isoformatの文字列の値をフォーマットします。
    dictの値がdictの場合は再帰的に処理します。

    Args:
        d (Union[dict, str]): フォーマットする辞書またはisoformatの文字列
    """
    if isinstance(d, str):
        try:
            # datetime型に変換してからフォーマットする
            dt = datetime.datetime.fromisoformat(d)
            return dt.strftime(format)
        except (ValueError, TypeError):
            # datetimeじゃなかったら何もしない
            return d
    elif isinstance(d, dict):
        for k, v in d.items():
            d[k] = format_dtvalue(v, format)

def remove_meta(file_path:Path) -> None:
    """
    メタデータを削除します。

    Args:
        file_path (Path): ファイルのパス
    """
    meta_dir = Path(file_path).parent / '.meta'
    if meta_dir.is_file():
        os.remove(meta_dir)
    meta_file = meta_dir / f'{Path(file_path).name}.json'
    if meta_file.exists():
        os.remove(meta_file)
    if meta_dir.is_dir() and not any(meta_dir.iterdir()):
        meta_dir.rmdir()

class CommonValue:
    _map = dict()

def set_common_value(key:str, value:Any) -> None:
    """
    共通の値を設定します。

    Args:
        key (str): キー
        value (Any): 値
    """
    CommonValue._map[key] = value

def get_common_value(key:str, default:Any=None) -> Any:
    """
    共通の値を取得します。

    Args:
        key (str): キー
        default (Any, optional): デフォルト値. Defaults to None.

    Returns:
        Any: 取得した値。存在しない場合はdefault値を返します。
    """
    return CommonValue._map.get(key, default)

def reset_logger(name:str, stderr:bool=False, fmt:str='[%(asctime)s] %(levelname)s - %(message)s', datefmt:str='%Y-%m-%d %H:%M:%S', level:int=logging.INFO) -> None:
    """
    指定されたロガーのハンドラをクリアし、新しいハンドラを追加します。
    Args:
        name (str): ロガーの名前
        stderr (bool, optional): 標準エラー出力を使用するかどうか. Defaults to False.
        fmt (str, optional): ログフォーマット. Defaults to '[%(asctime)s] %(levelname)s - %(message)s'.
        datefmt (str, optional): 日時フォーマット. Defaults to '%Y-%m-%d %H:%M:%S'.
        level (int, optional): ログレベル. Defaults to logging.INFO.
    """
    logger = logging.getLogger(name)
    #colorful = [h for h in logger.handlers if isinstance(h, loghandler.ColorfulStreamHandler) or isinstance(h, RichHandler)]
    logger.handlers.clear()
    logger.propagate = False
    logger.setLevel(level)
    logger.addHandler(create_log_handler(stderr, fmt, datefmt, level, colorful=True))
    if get_common_value('webcall', False):
        # webcallの場合はStreamHandlerを削除
        for handler in logger.handlers:
            hc = handler.__class__
            if issubclass(hc, logging.StreamHandler) and not issubclass(hc, logging.FileHandler):
                logger.removeHandler(handler)

def create_log_handler(stderr:bool=False, fmt:str='[%(asctime)s] %(levelname)s - %(message)s', datefmt:str='%Y-%m-%d %H:%M:%S', level:int=logging.INFO, colorful:bool=True) -> logging.Handler:
    """
    ログハンドラを生成します。

    Args:
        stderr (bool, optional): 標準エラー出力を使用するかどうか. Defaults to False.
        fmt (str, optional): ログフォーマット. Defaults to '[%(asctime)s] %(levelname)s - %(message)s'.
        datefmt (str, optional): 日時フォーマット. Defaults to '%Y-%m-%d %H:%M:%S'.
        level (int, optional): ログレベル. Defaults to logging.INFO.
        colorful (bool, optional): カラフルなログを使用するかどうか. Defaults to True.
    Returns:
        logging.Handler: ログハンドラ
    """
    formatter = logging.Formatter(fmt, datefmt)
    #handler = RichHandler(console=Console(stderr=stderr), show_path=False, omit_repeated_times=False,
    #                      tracebacks_word_wrap=False, log_time_format='[%Y-%m-%d %H:%M]')
    if colorful:
        handler = loghandler.ColorfulStreamHandler(sys.stdout if not stderr else sys.stderr)
    else:
        handler = logging.StreamHandler(sys.stdout if not stderr else sys.stderr)
    handler.setFormatter(formatter)
    handler.setLevel(level)
    return handler

def create_console(stderr:bool=False, file=None) -> Console:
    """
    コンソールを生成します。

    Args:
        stderr (bool, optional): 標準エラー出力を使用するかどうか. Defaults to False.
        file (file, optional): 出力先のファイル. Defaults to None.
    Returns:
        Console: コンソール
    """
    #console = Console(soft_wrap=True, height=True, highlighter=loghandler.LogLevelHighlighter(), theme=loghandler.theme,
    #                  stderr=stderr, file=file)
    console = Console(height=False, highlighter=loghandler.LogLevelHighlighter(), theme=loghandler.theme,
                      soft_wrap=False, stderr=stderr, file=file, log_time=True, log_path=False, log_time_format='[%Y-%m-%d %H:%M:%S]')
    #console = Console(soft_wrap=True, stderr=stderr, file=file, log_time=True, log_path=False, log_time_format='[%Y-%m-%d %H:%M:%S]')
    return console

def console_log(console:Console, message:Any, highlight:bool=True, **kwargs) -> None:
    """
    コンソールにログを出力します。

    Args:
        console (Console): コンソール
        message (Any): 出力するメッセージ
        **kwargs: その他のキーワード引数
    """
    dtstr = datetime.datetime.now().strftime('[%Y-%m-%d %H:%M:%S]')
    console.print(f"{dtstr} {message}", highlight=highlight, crop=False, soft_wrap=True, **kwargs)

def set_debug(logger:logging.Logger, debug:bool=False) -> None:
    """
    ロガーのデバッグモードを設定します。

    Args:
        logger (logging.Logger): ロガー
        debug (bool, optional): デバッグモード. Defaults to False.
    """
    if debug:
        logger.setLevel(logging.DEBUG)
        for handler in logger.handlers:
            handler.setLevel(logging.DEBUG)
        logger.info("Use debug mode logging.")
    else:
        pass
    #    logger.setLevel(logging.INFO)
    #    for handler in logger.handlers:
    #        handler.setLevel(logging.INFO)

def safe_fname(fname:str) -> str:
    """
    ファイル名に使えない文字を置換します。

    Args:
        fname (str): ファイル名

    Returns:
        str: 置換後のファイル名
    """
    #fname = re.sub('[_]', '-_-',str(fname))
    return re.sub(r'[\s:;\\/,\.\?\#\$\%\^\&\!\@\*\~\|\<\>\(\)\{\}\[\]\'\"\`]', '_',str(fname))

def check_fname(fname:str) -> bool:
    """
    ファイル名に使えない文字が含まれているかどうかをチェックします。

    Args:
        fname (str): ファイル名

    Returns:
        bool: Trueの場合は使えない文字が含まれている
    """
    return re.search(r'[\s:;\\/,\.\?\#\$\%\^\&\!\@\*\~\|\<\>\(\)\{\}\[\]\'\"\`]',str(fname)) is not None

def mkdirs(dir_path:Path):
    """
    ディレクトリを中間パスも含めて作成します。

    Args:
        dir_path (Path): 作成するディレクトリのパス

    Returns:
        Path: 作成したディレクトリのパス
    """
    if not dir_path.exists():
        dir_path.mkdir(parents=True, exist_ok=True)
    if not dir_path.is_dir():
        raise BaseException(f"Don't make diredtory.({str(dir_path)})")
    return dir_path

def rmdirs(dir_path:Path, ignore_errors:bool=True):
    """
    ディレクトリをサブディレクトリ含めて削除します。

    Args:
        dir_path (Path): 削除するディレクトリのパス
    """
    shutil.rmtree(dir_path, ignore_errors=ignore_errors)

def random_string(size:int=16, chars=string.ascii_uppercase + string.digits) -> str:
    """
    ランダムな文字列を生成します。

    Args:
        size (int, optional): 文字列の長さ. Defaults to 16.
        chars ([type], optional): 使用する文字. Defaults to string.ascii_uppercase + string.digits.

    Returns:
        str: 生成された文字列
    """
    return ''.join(random.choices(chars, k=size))

def print_format(data:dict, format:bool, tm:float, output_json:str=None, output_json_append:bool=False, stdout:bool=True,
                 tablefmt:str='github', pf:List[Dict[str, float]]=[]):
    """
    データを指定されたフォーマットで出力します。

    Args:
        data (dict): 出力するデータ
        format (bool): フォーマットするかどうか
        tm (float): 処理時間
        output_json (str, optional): 使用不可：JSON形式で出力するファイルパス. Defaults to None.
        output_json_append (bool, optional): 使用不可：JSON形式で出力するファイルパス. Defaults to False.
        stdout (bool, optional): 標準出力に出力するかどうか. Defaults to True.
        tablefmt (str, optional): テーブルのフォーマット. Defaults to 'github'.
        pf (List[Dict[str, float]], optional): パフォーマンス情報. Defaults to [].
    Returns:
        str: 生成された文字列
    """
    is_data_dict = isinstance(data, dict)
    in_data_success = is_data_dict and 'success' in data
    is_success_dict = in_data_success and isinstance(data['success'], dict)
    is_data_list = isinstance(data, list)
    if is_success_dict and "performance" in data["success"] and isinstance(data["success"]["performance"], list) and pf is not None:
        data["success"]["performance"] += pf
    txt = ''
    if format:
        if is_success_dict:
            _data = data['success']['data'] if 'data' in data['success'] else data['success']
            if isinstance(_data, list):
                txt = tabulate(_data, headers='keys', tablefmt=tablefmt)
            elif isinstance(_data, dict):
                txt = tabulate([_data], headers='keys', tablefmt=tablefmt)
            else:
                txt = str(_data)
        elif is_data_list:
            txt = tabulate(data, headers='keys', tablefmt=tablefmt)
        else:
            txt = tabulate([data], headers='keys', tablefmt=tablefmt)
        if stdout:
            try:
                print(txt)
                print(f"{perf_counter() - tm:.03f}s.")
            except BrokenPipeError:
                pass
    else:
        update_performance("total", tm, data)
        try:
            if is_data_dict or is_data_list:
                txt = json.dumps(data, default=default_json_enc, ensure_ascii=False)
            else:
                txt = data
        except:
            txt = data
        if stdout:
            try:
                print(txt)
            except BrokenPipeError:
                pass
    # 脆弱性にあたるので使用不可とする
    """
    if output_json is not None:
        try:
            def _w(f):
                json.dump(data, f, default=default_json_enc, ensure_ascii=False)
                print('', file=f)
            save_file(Path(output_json), _w, mode='a' if output_json_append else 'w', nolock=True)
        except Exception as e:
            pass
    """
    return txt


from cmdbox import version
from cmdbox.app import feature, options
from cmdbox.app.commons import convert, module, loghandler


HOME_DIR = Path(os.path.expanduser("~"))
def copy_sample(data:Path, ver=version, tenant_id:str=None):
    """
    サンプルデータをコピーします。

    Args:
        data (Path): データディレクトリ
        ver (version, optional): バージョン. Defaults to version
        tenant_id (str, optional): テナントID. Defaults to None
    """
    # サンプルデータをコピー
    dst_sample = Path(data) / '.samples' if data is not None else HOME_DIR / '.samples'
    src = Path(ver.__file__).parent / 'extensions'
    src_sample = src / 'sample_project'
    def copy(src:str, dst:str):
        p = Path(dst)
        if not p.exists():
            shutil.copy2(src, dst)
    if src_sample.exists() and not dst_sample.exists():
        shutil.copytree(src_sample, dst_sample, dirs_exist_ok=True, copy_function=copy)
    # 設定ファイルをコピー
    dst_config = Path(data) / f'.{ver.__appid__}' if data is not None else HOME_DIR / f'.{ver.__appid__}'
    if tenant_id:
        dst_config = dst_config / tenant_id
    dst_config.mkdir(parents=True, exist_ok=True)
    if not (dst_config / 'features.yml').exists():
        yml = load_yml(src / 'features.yml', nolock=True)
        if 'license' in yml:
            del yml['license']
        save_yml(dst_config / 'features.yml', yml, nolock=False)
    if not (dst_config / 'user_list.yml').exists():
        shutil.copy2(src / 'user_list.yml', dst_config / 'user_list.yml')
    # 初期データをコピー
    dst_initdata = Path(data) / f'.{ver.__appid__}_initdata' if data is not None else HOME_DIR / f'.{ver.__appid__}_initdata'
    src_initdata = src / f'{ver.__appid__}_initdata'
    if src_initdata.exists() and not dst_initdata.exists():
        shutil.copytree(src_initdata, dst_initdata, dirs_exist_ok=True, copy_function=copy)

def default_logger(debug:bool=False, ver=version, webcall:bool=False) -> logging.Logger:
    """
    デフォルトのロガーを生成します。

    Args:
        debug (bool, optional): デバッグモード. Defaults to False.
        ver (version, optional): バージョン. Defaults to version.
        webcall (bool, optional): WebAPIからの呼出しの場合はTrue. setHandlerを削除します。. Defaults to False.

    Returns:
        logging.Logger: ロガー
    """
    if ver is None:
        ver = version
    logger = logging.getLogger(ver.__appid__)
    set_common_value('webcall', webcall)
    if not webcall:
        handler = create_log_handler()
        handler.setLevel(logging.DEBUG if debug else logging.INFO)
        logger.addHandler(handler)
    logger.setLevel(logging.DEBUG if debug else logging.INFO)
    logger.propagate = False
    return logger

def load_config(mode:str, debug:bool=False, data=HOME_DIR, webcall:bool=False, ver=version) -> Tuple[logging.Logger, dict]:
    """
    指定されたモードのロガーと設定を読み込みます。

    Args:
        mode (str): モード名
        debug (bool, optional): デバッグモード. Defaults to False
        data (Path, optional): データディレクトリ. Defaults to HOME_DIR.
        webcall (bool, optional): WebAPIからの呼出しの場合はTrue. setHandlerを削除します。. Defaults to False.
        appid (str, optional): アプリケーションID. Defaults to version.__appid__.

    Returns:
        logger (logging.Logger): ロガー
        config (dict): 設定
    """
    data = Path(data) if data is not None else HOME_DIR
    log_conf_path = Path(f"logconf_{mode}.yml")
    log_name = mode
    if not log_conf_path.exists():
        log_conf_path = Path(f"logconf_{ver.__appid__}.yml")
        log_name = ver.__appid__
    if not log_conf_path.exists():
        log_conf_path = Path(ver.__file__).parent / f"logconf_{mode}.yml"
        log_name = mode
    if not log_conf_path.exists():
        log_conf_path = Path(ver.__file__).parent / f"logconf_{ver.__appid__}.yml"
        log_name = mode
    if not log_conf_path.exists():
        log_conf_path = Path(version.__file__).parent / f"logconf_{mode}.yml"
        log_name = mode
    if not log_conf_path.exists():
        log_conf_path = Path(version.__file__).parent / f"logconf_{ver.__appid__}.yml"
        log_name = mode
    log_config = load_yml(log_conf_path, nolock=True)
    std_key = None
    set_common_value('webcall', webcall)
    for k, h in log_config['handlers'].items():
        if 'filename' in h:
            h['filename'] = data / h['filename']
            mkdirs(h['filename'].parent)
        if 'class' in h:
            hc = module.class_for_name(h['class'])
            if issubclass(hc, logging.StreamHandler) and not issubclass(hc, logging.FileHandler):
                std_key = k
    #if webcall and std_key is not None:
    #    for k, l in log_config['loggers'].items():
    #        if 'handlers' in l and std_key in l['handlers']:
    #            l['handlers'].remove(std_key)
    if 'loggers' not in log_config:
        raise BaseException(f"Loggers not found at log_conf_path={log_conf_path}")
    if log_name not in log_config['loggers']:
        if ver.__appid__ not in log_config['loggers']:
            raise BaseException(f"Loggers not found.({ver.__appid__}) at log_conf_path={log_conf_path}")
        log_name = ver.__appid__
    log_config['disable_existing_loggers'] = False # これを入れないとdictConfigで既存のロガーが無効になる
    logging.config.dictConfig(log_config)
    logger = logging.getLogger(log_name)
    set_debug(logger, debug)
    return logger, {}

def default_json_enc(o) -> Any:
    if isinstance(o, Path):
        return str(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, np.float32):
        return float(o)
    if isinstance(o, np.int64):
        return int(o)
    if isinstance(o, np.int32):
        return int(o)
    if isinstance(o, np.intc):
        return int(o)
    if isinstance(o, Path):
        return str(o)
    if isinstance(o, tempfile._TemporaryFileWrapper):
        return str(o)
    if isinstance(o, datetime.datetime):
        if o.tzinfo is datetime.timezone.utc:
            return o.strftime('%Y-%m-%dT%H:%M:%S')
        return o.strftime('%Y-%m-%dT%H:%M:%S%z')
    if isinstance(o, feature.Feature):
        return 'object'
    if isinstance(o, types.MethodType):
        return 'method'
    raise TypeError(f"Type {type(o)} not serializable")

def saveopt(opt:dict, opt_path:Path, webmode:bool=False) -> None:
    """
    コマンドラインオプションをJSON形式でファイルに保存します。

    Args:
        opt (dict): コマンドラインオプション
        opt_path (Path): 保存先のファイルパス
        webmode (bool, optional): Webモードからの呼び出し. Defaults to False.
    """
    if opt_path is None:
        return
    if webmode and 'mode' in opt and 'cmd' in opt:
        refs = options.Options.getInstance().get_cmd_choices(opt['mode'], opt['cmd'],
                                                             webmode, opt, skip_choice_fn=True)
        lopts = loadopt(opt_path)
        for r in refs:
            if 'opt' not in r or 'web' not in r:
                continue
            if r['web'] in ['mask', 'readonly']:
                k = r['opt']
                d = r['default'] if 'default' in r else None
                opt[k] = d if k not in lopts else lopts.get(k, d)
    def _w(f):
        json.dump(opt, f, indent=4, default=default_json_enc)
    save_file(opt_path, _w, nolock=False)

def saveuser(user_data:dict, user_path:Path) -> None:
    """
    ユーザーファイルを保存します。

    Args:
        user_data (dict): ユーザーファイル
        user_path (Path): 保存先のファイルパス
    """
    saveopt(user_data, user_path)

def loadopt(opt_path:str, webmode:bool=False) -> dict:
    """
    JSON形式のファイルからコマンドラインオプションを読み込みます。

    Args:
        opt_path (str): 読み込むファイルパス
        webmode (bool, optional): Webモードからの呼び出し. Defaults to False

    Returns:
        dict: 読み込んだコマンドラインオプション
    """
    if opt_path is None or not Path(opt_path).exists():
        return dict()
    with open(opt_path, encoding='utf-8') as f:
        opt = json.load(f)
        if webmode:
            if 'mode' not in opt or 'cmd' not in opt:
                return opt
            refs = options.Options.getInstance().get_cmd_choices(opt['mode'], opt['cmd'],
                                                                 webmode, opt, skip_choice_fn=True)
            for r in refs:
                if 'opt' not in r:
                    continue
                if 'web' in r and r['web'] == 'mask':
                    opt[r['opt']] = '********'
        return opt

def loaduser(user_path:str) -> dict:
    """
    JSON形式のユーザーファイルを読み込みます。

    Args:
        user_path (str): ユーザーファイルのパス

    Returns:
        dict: 読み込んだユーザーファイル
    """
    return loadopt(user_path)

def getopt(opt:dict, key:str, preval=None, defval=None, withset=False) -> any:
    """
    コマンドラインオプションから指定されたキーの値を取得します。

    Args:
        opt (dict): 読み込んだコマンドラインオプション
        key (str): キー
        preval (Any, optional): 引数で指定されたコマンドラインオプション. Defaults to None.
        defval (Any, optional): デフォルト値. Defaults to None.
        withset (bool, optional): optに引数のコマンドラインオプションを設定するかどうか. Defaults to False.

    Returns:
        Any: 取得した値
    """
    if preval is not None:
        v = preval
        if isinstance(preval, dict):
            v = preval.get(key, None)
        if (v is None or not v) and key in opt:
            v = opt[key]
        elif (v is None or not v) and v != 0:
            v = defval
        if withset:
            opt[key] = v
        return v
    if key in opt:
        return opt[key]
    else:
        if withset:
            opt[key] = defval
        return defval

def to_str(o, slise=-1):
    ret = ""
    if type(o) == dict:
        ret = json.dumps(o, default=default_json_enc)
    elif type(o) == list and len(o) > 0 and type(o[0]) == dict:
        ret = json.dumps(o, default=default_json_enc)
    elif type(o) == RedirectResponse:
        ret = o.headers.get('location', str(o))
    else:
        ret = str(o)
    if slise < 0:
        return ret
    ret = ret[0:slise]
    return len(ret) > 100 and ret + '...' or ret

def download_file(url:str, save_path:Path) -> Path:
    """
    ファイルをダウンロードします。

    Args:
        url (str): ダウンロードするファイルのURL
        save_path (Path): 保存先のファイルパス

    Returns:
        Path: 保存したファイルのパス
    """
    r = requests.get(url, stream=True)
    def _w(f):
        f.write(r.content)
    save_file(Path(save_path), _w, nolock=False)
    return save_path

def newenv(container:str, ver:Any) -> Dict[str, str]:
    """
    コンテナの環境変数を生成します。
    Args:
        container (str): コンテナ名
        ver (Any): バージョン情報
    Returns:
        Dict[str, str]: 環境変数の辞書
    """
    try:
        ref_text = resources.read_text(f'{ver.__appid__}.docker.{container}', 'docker-compose.yml')
        ref_yml = yaml.safe_load(io.StringIO(ref_text))
        return dict(CWD=os.getcwd()+'/',
                    CONTAINER=container,
                    IMAGENAME=ref_yml['services'][container]['image'])
    except:
        return dict(CWD=os.getcwd()+'/',
                    CONTAINER=container,
                    IMAGENAME='')

def cmd(cmd:str, logger:logging.Logger, slise:int=100, newenv:Dict=None) -> Tuple[int, str, str]:
    """
    コマンドを実行します。

    Args:
        cmd (str): 実行するコマンド
        logger (logging.Logger): ロガー
        slise (int, optional): 出力文字列の最大長. Defaults to 100
        newenv (dict): 上書きしたい環境変数

    Returns:
        Tuple[int, str, str]: コマンドの戻り値と出力とコマンド
    """
    env = os.environ.copy()
    if newenv is not None:
        for k, v in newenv.items():
            env[k] = v
    if logger.level == logging.DEBUG:
        logger.debug(f"cmd={cmd}, newenv={newenv}")
    proc = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    output = None
    while proc.returncode is None:
        out = proc.stdout.readline()
        if out == b'' and proc.poll() is not None:
            break
        for enc in ['utf-8', 'cp932', 'utf-16', 'utf-16-le', 'utf-16-be']:
            try:
                output = out.decode(enc).rstrip()
                #if platform.system() == 'Windows' or strip:
                #    output = output.rstrip()
                if logger.level == logging.DEBUG:
                    output_str = to_str(output, slise=slise)
                    logger.debug(f"output: {output_str}")
                break
            except UnicodeDecodeError:
                pass
    #proc.stdout.read()

    return proc.returncode, output, cmd

def hash_password(password:str, hash:str) -> str:
    """
    パスワードをハッシュ化します。

    Args:
        password (str): パスワード
        hash (str): ハッシュアルゴリズム

    Returns:
        str: ハッシュ化されたパスワード
    """
    h = hashlib.new(hash)
    h.update(password.encode('utf-8'))
    passwd = h.hexdigest()
    return passwd

def encrypt(message:str, password:str) -> str:
    """
    メッセージを暗号化します。

    Args:
        message (str): メッセージ
        password (str): パスワード

    Returns:
        str: 暗号化されたメッセージ
    """
    pass32 = convert.str2b64str(hash_password(password, 'md5'))
    fernet = Fernet(bytes(pass32, encoding='utf-8'))
    enc_message = fernet.encrypt(bytes(message, encoding='utf-8'))
    return convert.bytes2b64str(enc_message)

def decrypt(enc_message:str, password:str) -> str:
    """
    メッセージを復号化します。

    Args:
        enc_message (str): 暗号化されたメッセージ
        password (str): パスワード

    Returns:
        str: 復号化されたメッセージ。失敗した場合はNone
    """
    try:
        pass32 = convert.str2b64str(hash_password(password, 'md5'))
        fernet = Fernet(bytes(pass32, encoding='utf-8'))
        enc_message = convert.b64str2bytes(enc_message)
        message = fernet.decrypt(enc_message)
        return message.decode(encoding='utf-8')
    except:
        return None

def chopdq(target:str):
    """"
    "で囲まれた文字列を取り除きます。
    targetにNoneが指定された場合はNoneを返します。

    Args:
        target (str): 対象文字列
    
    Returns:
        str: 取り除かれた文字列
    """
    if target is None:
        return None
    if not isinstance(target, str):
        return target
    return target[1:-1] if target.startswith('"') and target.endswith('"') else target

def is_japan(*, language:str=None, opt:Dict[str, Any]=None, args:argparse.Namespace=None) -> bool:
    """
    日本語環境かどうかを判定します

    Args:
        language (str, optional): 言語コード. Defaults to None.
        opt (Dict[str, Any], optional): コマンドラインオプション. Defaults to None.
        args (argparse.Namespace, optional): コマンドライン引数. Defaults to None.

    Returns:
        bool: 日本語環境ならTrue、そうでなければFalse
    """
    lang = language
    if lang is None and opt is not None and 'language' in opt:
        lang = opt.get('language', None)
    if lang is None and args is not None and hasattr(args, 'language'):
        lang = getattr(args, 'language', None)
    language, _ = locale.getlocale() if lang is None else (lang, None)
    is_japan = language.find('Japan') >= 0 or language.find('ja_JP') >= 0
    return is_japan

def is_event_loop_running() -> bool:
    """
    イベントループが実行中かどうかを取得します。

    Returns:
        bool: イベントループが実行中の場合はTrue
    """
    try:
        asyncio.get_running_loop()
        return True
    except RuntimeError:
        return False

def perf_counter() -> float:
    """
    パフォーマンス計測用のタイムスタンプを取得します。

    Returns:
        float: タイムスタンプ
    """
    return time.perf_counter()

def update_performance(key:str, tm:float, res_json:Dict[str, Any]) -> None:
    if type(res_json) is not dict or "success" not in res_json: return
    if type(res_json["success"]) is not dict:
        res_json["success"] = dict(data=res_json["success"])
    if "performance" not in res_json["success"]:
        pf = res_json["success"]["performance"] = []
    else:
        pf = res_json["success"]["performance"]
    pf.append(dict(key=key, val=f"{perf_counter() - tm:.3f} s"))

def result_format(res_json:dict, logger:logging.Logger, pf:List[Any]=[]) -> dict:
    """
    Redisサーバーからの応答をフォーマットする

    Args:
        res_json (dict): Redisサーバーからの応答
        logger (Logger): ロガー
        pf (List[Any], optional): パフォーマンス情報. Defaults to [].

    Returns:
        dict: フォーマットされた応答
    """
    if not isinstance(res_json, dict):
        return res_json
    msg_json = res_json.copy()
    if "output_image" in msg_json:
        msg_json["output_image"] = "binary"
    if "error" in res_json:
        logger.warning(to_str(msg_json))
    if "warn" in res_json:
        logger.warning(to_str(msg_json))
    if "success" in res_json:
        #if logger.level == logging.DEBUG:
        #    msg_str = to_str(msg_json, slise=100)
        #    logger.debug(f"redis_client._res_cmd: msg={msg_str}")
        if type(res_json["success"]) is not dict:
            res_json["success"] = dict(data=res_json["success"])
        if "performance" not in res_json["success"]:
            res_json["success"]["performance"] = pf
        else:
            _tmp_dict = dict()
            for i in res_json["success"]["performance"] + pf:
                key = i["key"] if "key" in i else None
                if key is None: continue
                if key in _tmp_dict:
                    _tmp_dict[key].update(i)
                else:
                    _tmp_dict[key] = i
            res_json["success"]["performance"] = list(_tmp_dict.values())
    return res_json

def exec_sync_func(func, *args, **kwargs) -> Any:
    """
    指定された関数を同期的に実行します。関数が非同期関数であれば、内部でイベントループを実行して結果を取得します。

    Args:
        func (function): 実行する関数
        *args: 関数に渡す位置引数
        **kwargs: 関数に渡すキーワード引数

    Returns:
        Any: 関数の実行結果
    """
    if inspect.iscoroutinefunction(func):
        def _run(func, ctx, *args, **kwargs):
            ctx.append(asyncio.run(func(*args, **kwargs)))
        ctx = []
        try:
            asyncio.get_running_loop()
            event_loop_running = True
        except RuntimeError:
            event_loop_running = False
        if not event_loop_running:
            res = asyncio.run(func(*args, **kwargs))
            return res
        th = threading.Thread(target=_run, args=(func, ctx, *args), kwargs=kwargs)
        th.start()
        th.join()
        res = ctx[0] if ctx else None
        return res
    return func(*args, **kwargs)

def exec_sync(apprun, logger:logging.Logger, args:argparse.Namespace, tm:float, pf:List[Dict[str, float]], webcall:bool=False) -> Tuple[int, Dict[str, Any], Any]:
    """"
    指定された関数が非同期関数であっても同期的に実行します。

    Args:
        apprun (function): 関数
        logger (logging.Logger): ロガー
        args (argparse.Namespace): コマンドライン引数
        tm (float): 処理時間
        pf (List[Dict[str, float]]): パフォーマンス情報
        webcall (bool, optional): WebAPIからの呼出しの場合はTrue. Defaults to False.

    Returns:
        Tuple[int, Dict[str, Any], Any]: 戻り値のタプル。0は成功、1は失敗、2はキャンセル
    """
    apprun_tm = perf_counter()
    if inspect.iscoroutinefunction(apprun):
        def _run(apprun, ctx, err, logger, args, scope, tm, pf):
            signin.set_request_scope(scope)
            try:
                ctx.append(asyncio.run(apprun(logger, args, tm, pf)))
            except Exception as e:
                err.append(e)
        ctx = []
        err = []
        from cmdbox.app.auth import signin
        scope = signin.get_request_scope()
        try:
            asyncio.get_running_loop()
            event_loop_running = True
        except RuntimeError:
            event_loop_running = False
        if not webcall and not event_loop_running:
            st, res, o = asyncio.run(apprun(logger, args, tm, pf))
            res = result_format(res, logger, pf)
            update_performance("apprun", apprun_tm, res)
            return st, res, o
        th = threading.Thread(target=_run, args=(apprun, ctx, err, logger, args, scope, tm, pf))
        th.start()
        th.join()
        if err:
            return 1, dict(warn=str(err[0])), None
        if not ctx:
            return 1, dict(warn="Failed to execute async apprun."), None
        st, res, o = ctx[0]
        res = result_format(res, logger, pf)
        update_performance("apprun", apprun_tm, res)
        return st, res, o
    st, res, o = apprun(logger, args, tm, pf)
    res = result_format(res, logger, pf)
    update_performance("apprun", apprun_tm, res)
    return st, res, o

def exec_svrun_sync(svrun, data_dir, logger:logging.Logger, redis_cli, msg, sessions) -> int:
    """"
    指定された関数が非同期関数であっても同期的に実行します。

    Args:
        svrun (function): 関数
        data_dir (Path): データディレクトリ
        logger (logging.Logger): ロガー
        redis_cli: Redisクライアント
        msg: メッセージ
        sessions: セッション情報

    Returns:
        int: 戻り値のタプル。0は成功、1は失敗、2はキャンセル
    """
    if inspect.iscoroutinefunction(svrun):
        if not is_event_loop_running():
            return asyncio.run(svrun(data_dir, logger, redis_cli, msg, sessions))
        loop = asyncio.get_running_loop()
        task = loop.create_task(svrun(data_dir, logger, redis_cli, msg, sessions))
        return loop.run_until_complete(task)
        """
        def _run(svrun, ctx, data_dir, logger, redis_cli, msg, sessions):
            ctx.append(asyncio.run(svrun(data_dir, logger, redis_cli, msg, sessions)))
        ctx = []
        th = threading.Thread(target=_run, args=(svrun, ctx, data_dir, logger, redis_cli, msg, sessions))
        th.start()
        th.join()
        result = ctx[0] if ctx else None
        return result
        """
    return svrun(data_dir, logger, redis_cli, msg, sessions)

def get_tzoffset_str() -> str:
    """
    タイムゾーンのオフセットを取得します

    Returns:
        str: タイムゾーンのオフセット
    """
    # 現在のタイムゾーンのオフセットを取得
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    now_local = now_utc.astimezone()
    offset = now_local.utcoffset()
    # timedelta オブジェクトから '+/-HH:MM' 形式の文字列を生成
    total_seconds = int(offset.total_seconds())
    hours = abs(total_seconds) // 3600
    minutes = (abs(total_seconds) % 3600) // 60
    sign = "+" if total_seconds >= 0 else "-"
    return f"{sign}{hours:02}:{minutes:02}"

def datetimestr2filename(dt_str: str) -> str:
    """
    日時文字列をファイル名用のYYYYMMDD_HHMMSS形式に変換
    
    Args:
        dt_str: ISO形式（2024-01-01T00:00:00）またはYYYYMMDD_HHMMSS形式の日時文字列

    Returns:
        YYYYMMDD_HHMMSS形式の文字列
    """
    try:
        dt = datetime.datetime.fromisoformat(dt_str)
        return dt.strftime('%Y%m%d_%H%M%S')
    except (ValueError, TypeError):
        # すでに YYYYMMDD_HHMMSS 形式かもしれない
        return dt_str
