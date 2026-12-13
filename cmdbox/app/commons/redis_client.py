from cmdbox.app import common
from cmdbox.app.commons import convert
from PIL import Image
from typing import List, Dict, Any
import asyncio
import datetime
import logging
import json
import redis
import time
import threading
from concurrent.futures import ThreadPoolExecutor


class RedisClient(object):
    _thread_pool = ThreadPoolExecutor(max_workers=10, thread_name_prefix="RedisClient-nowait")

    def __init__(self, logger:logging.Logger, host:str = "localhost", port:int = 6379,
                 password:str = None, svname:str="server", org_svname:str=None):
        """
        Redisクライアントを初期化します。
        
        Args:
            logger (Logger): ロガー
            host (str): Redisのホスト名
            port (int): Redisのポート番号
            password (str): Redisのパスワード
            svname (str): サーバー名
            org_svname (str): 元のサーバー名（suffixが含まれていないsvname）省略した時はsvnameからsuffixを除いたsvnameを使用する
        """
        self.logger = logger
        self.host = host
        self.port = port
        self.password = password
        self.svname = f"sv-{svname}"
        self.org_svname = org_svname if org_svname else svname.rsplit('-', 1)[0]
        self.hbname = f"hb-{svname}"
        self.siname = f"showimg-{svname}"
        self.memname = f"mem-{self.org_svname}"
        self.lmtname = f"lmt-{self.org_svname}"
        self.redis_cli = self.connect()

    def connect(self):
        """
        Redisに接続します。
        """
        return redis.Redis(host=self.host, port=self.port, db=0, password=self.password, protocol=2)
    
    def close(self):
        if self.redis_cli is not None:
            self.redis_cli.close()
            self.redis_cli = None
    
    def rpush(self, name:str, value:dict, pfkey:str='svrun', tm:float=0.0):
        if type(value) is dict or type(value) is list:
            if pfkey and tm > 0:
                common.update_performance(pfkey, tm, value)
            res_str = json.dumps(value, default=common.default_json_enc)
            self.redis_cli.rpush(name, res_str)
            self.last_ressize = len(res_str)
            self.last_resval = value
        elif type(value) is str:
            self.redis_cli.rpush(name, value)
            self.last_ressize = len(value)
            self.last_resval = value
        else:
            self.logger.warning(f"Unsupported type. {type(value)}")
            raise Exception(f"Unsupported type. {type(value)}")

    def exists(self, name:str):
        return self.redis_cli.exists(name)

    def pipeline(self, transaction:bool=True, shard_hint=None):
        return self.redis_cli.pipeline(transaction=transaction, shard_hint=shard_hint)

    def blpop(self, name:str, timeout:float=1.0):
        return self.redis_cli.blpop(name, timeout=timeout)

    def lpop(self, name:str):
        return self.redis_cli.lpop(name)

    def hset(self, name:str, key:str, value):
        self.redis_cli.hset(name, key, str(value))

    def hdel(self, name:str, key:str):
        self.redis_cli.hdel(name, key)

    def delete(self, name:str):
        self.redis_cli.delete(name)
    
    def hexists(self, name:str, key:str):
        return self.redis_cli.hexists(name, key)
    
    def hget(self, name:str, key:str):
        return self.redis_cli.hget(name, key)

    def hgetall(self, name:str):
        return self.redis_cli.hgetall(name)

    def keys(self, pattern:str):
        return self.redis_cli.keys(pattern)

    def get(self, name:str):
        return self.redis_cli.get(name)

    def check_server(self, find_svname:bool=False, retry_count:int=20, retry_interval:int=5, outstatus:bool=False):
        """
        Redisサーバーにpingを送信し、応答があるか確認する

        Args:
            find_svname (bool, optional): サーバー名が存在するか確認する. Defaults to False.
            retry_count (int, optional): リトライ回数. Defaults to 20.
            retry_interval (int, optional): リトライ間隔. Defaults to 5.
            outstatus (bool, optional): ステータスを出力する. Defaults to False.

        Returns:
            bool: 接続成功時はTrue、失敗時はFalse
        """
        if retry_interval <= 0:
            self.logger.warning(f"retry_interval must be greater than 0. retry_interval={retry_interval}", exc_info=True)
            return False

        i = 0
        while i < retry_count or retry_count <= 0:
            try:
                if outstatus:
                    self.logger.info(f"({i+1}/{retry_count if retry_count>0 else '-'}) connecting to the redis server. {self.host}:{self.port}")
                self.redis_cli.ping()
                if find_svname:
                    _hbname = f"{self.hbname}-*" if len(self.hbname.split('-')) < 3 else self.hbname
                    found = self.redis_cli.keys(_hbname)
                    if len(found) <= 0:
                        self.logger.warning(f"Server not found. svname={self.svname.split('-')[1]}")
                        if i >= retry_count and retry_count > 0:
                            return False
                        time.sleep(retry_interval if retry_interval > 0 else 5)
                        i += 1
                        continue
                i = 0
                return True
            except redis.exceptions.ConnectionError as e:
                self.logger.warning(f"fail to ping server. {self.host}:{self.port}, error={e}")
                if i >= retry_count and retry_count > 0:
                    return False
                time.sleep(retry_interval if retry_interval > 0 else 5)
                i += 1
            except KeyboardInterrupt as e:
                return False
        self.logger.warning(f"Server check failed. svname={self.svname.split('-')[1]}")
        return False

    @common.deprecated("send_cmdは非推奨です。asend_cmdを使用してください。")
    def send_cmd(self, cmd:str, params:List[str], retry_count:int=20, retry_interval:int=5,
                 outstatus:bool=False, timeout:int=60, nowait:bool=False):
        """
        コマンドをRedisサーバーに送信し、応答を取得します。
        nowait=Trueの場合は、応答を待たずにスレッドで実行します。
        その場合、応答は受信できません。

        Args:
            cmd (str): コマンド
            params (List[str]): コマンドのパラメータ
            retry_count (int, optional): リトライ回数. Defaults to 20.
            retry_interval (int, optional): リトライ間隔. Defaults to 5.
            outstatus (bool, optional): ステータスを出力する. Defaults to False.
            timeout (int, optional): タイムアウト時間. Defaults to 60.
            nowait (bool, optional): 応答を待たない. Defaults to False.

        Returns:
            dict: Redisサーバーからの応答
        """
        return next(self.send_cmd_sse(cmd, params, retry_count, retry_interval,
                                      outstatus, timeout, nowait, sse=False))

    async def asend_cmd(self, cmd:str, params:List[str], retry_count:int=20, retry_interval:int=5,
                        outstatus:bool=False, timeout:int=60, nowait:bool=False):
        """
        コマンドをRedisサーバーに送信し、応答を取得します。
        nowait=Trueの場合は、応答を待たずにスレッドで実行します。
        その場合、応答は受信できません。

        Args:
            cmd (str): コマンド
            params (List[str]): コマンドのパラメータ
            retry_count (int, optional): リトライ回数. Defaults to 20.
            retry_interval (int, optional): リトライ間隔. Defaults to 5.
            outstatus (bool, optional): ステータスを出力する. Defaults to False.
            timeout (int, optional): タイムアウト時間. Defaults to 60.
            nowait (bool, optional): 応答を待たない. Defaults to False.

        Returns:
            dict: Redisサーバーからの応答
        """
        result = None
        async for result in self.asend_cmd_sse(cmd, params, retry_count, retry_interval,
                                               outstatus, timeout, nowait, sse=False):
            pass
        return result

    @common.deprecated("send_cmd_sseは非推奨です。asend_cmd_sseを使用してください。")
    def send_cmd_sse(self, cmd:str, params:List[str], retry_count:int=20, retry_interval:int=5,
                 outstatus:bool=False, timeout:int=60, nowait:bool=False, sse:bool=True):
        """
        コマンドをRedisサーバーに送信し、応答を取得します。
        nowait=Trueの場合は、応答を待たずにスレッドで実行します。
        その場合、応答は受信できません。

        Args:
            cmd (str): コマンド
            params (List[str]): コマンドのパラメータ
            retry_count (int, optional): リトライ回数. Defaults to 20.
            retry_interval (int, optional): リトライ間隔. Defaults to 5.
            outstatus (bool, optional): ステータスを出力する. Defaults to False.
            timeout (int, optional): タイムアウト時間. Defaults to 60.
            nowait (bool, optional): 応答を待たない. Defaults to False.
            sse (bool, optional): サーバーサイドからの終了メッセージを受けるまで連続してレスポンスを受け取る. Defaults to False.

        Returns:
            dict: Redisサーバーからの応答
        """
        def send(nowait:bool=False, timeout:int=60):
            try:
                if isinstance(timeout, str):
                    timeout = int(timeout)
                if timeout <= 0:
                    raise ValueError(f"timeout must be greater than 0. timeout={timeout}")
                if not self.check_server(find_svname=True, retry_count=retry_count, retry_interval=retry_interval, outstatus=outstatus):
                    yield dict(error=f"Connected server failed or server not found. svname={self.svname.split('-')[1]}", end=True)
                    return
                reskey = common.random_string()
                reskey = f"cl-{reskey}-{int(time.time())}"
                self.redis_cli.rpush(self.svname, f"{cmd} {reskey} {' '.join([str(p) for p in params])}")
                if nowait: return
                stime = time.time()
                while True:
                    ctime = time.time()
                    if ctime - stime > timeout:
                        raise Exception(f"Response timed out.")
                    res = self.redis_cli.lpop(reskey)
                    if res is None or len(res) <= 0:
                        time.sleep(0.001)
                        continue
                    stime = time.time()
                    if sse:
                        msg = self._res_cmd(reskey, res, True)
                        yield msg
                        if 'end' in msg: return
                    else:
                        yield self._res_cmd(reskey, res)
                        return
                raise KeyboardInterrupt(f"Stop command.")
            except KeyboardInterrupt as e:
                self.logger.warning(f"Stop command. cmd={cmd}", exc_info=True)
                yield dict(error=f"Stop command. cmd={cmd}", end=True)
                return
            except Exception as e:
                self.logger.warning(f"fail to execute command. cmd={cmd}, msg={e}", exc_info=True)
                yield dict(error=f"fail to execute command. cmd={cmd}, msg={e}", end=True)
                return
        if not nowait:
            for msg in send(nowait, timeout):
                yield msg
            return
        else:
            def run_send(nowait:bool=False, timeout:int=60):
                for _ in send(nowait, timeout):
                    pass
            thread = threading.Thread(target=run_send, args=(nowait, timeout))
            thread.start()
            yield dict(success=f"Command sent. cmd={cmd}, nowait={nowait}")

    async def asend_cmd_sse(self, cmd:str, params:List[str], retry_count:int=20, retry_interval:int=5,
                 outstatus:bool=False, timeout:int=60, nowait:bool=False, sse:bool=True):
        """
        コマンドをRedisサーバーに送信し、応答を取得します（非同期版）。
        nowait=Trueの場合は、応答を待たずに実行します。
        その場合、応答は受信できません。

        Args:
            cmd (str): コマンド
            params (List[str]): コマンドのパラメータ
            retry_count (int, optional): リトライ回数. Defaults to 20.
            retry_interval (int, optional): リトライ間隔. Defaults to 5.
            outstatus (bool, optional): ステータスを出力する. Defaults to False.
            timeout (int, optional): タイムアウト時間. Defaults to 60.
            nowait (bool, optional): 応答を待たない. Defaults to False.
            sse (bool, optional): サーバーサイドからの終了メッセージを受けるまで連続してレスポンスを受け取る. Defaults to False.

        Returns:
            dict: Redisサーバーからの応答
        """
        # nowait=True の場合、スレッドプール内で同期実行
        # これにより、asyncio.run が event loop を閉じる際にタスクが取り消されることを防ぐ
        if nowait:
            def _send_sync():
                try:
                    if isinstance(timeout, str):
                        timeout_val = int(timeout)
                    else:
                        timeout_val = timeout
                    if timeout_val <= 0:
                        raise ValueError(f"timeout must be greater than 0. timeout={timeout_val}")
                    
                    if not self.check_server(find_svname=True, retry_count=retry_count, 
                                            retry_interval=retry_interval, outstatus=outstatus):
                        self.logger.warning(f"Connected server failed or server not found. svname={self.svname.split('-')[1]}")
                        return
                    
                    reskey = common.random_string()
                    reskey = f"cl-{reskey}-{int(time.time())}"
                    self.redis_cli.rpush(
                        self.svname,
                        f"{cmd} {reskey} {' '.join([str(p) for p in params])}",
                    )
                except Exception as e:
                    self.logger.warning(f"fail to execute command in nowait mode. cmd={cmd}, msg={e}", exc_info=True)
            
            # イベントループとは独立したスレッドで実行
            RedisClient._thread_pool.submit(_send_sync)
            yield dict(success=f"Command sent. cmd={cmd}, nowait={nowait}")
            return
        
        # nowait=False の場合は非同期実行（元の処理）
        async def send(nowait:bool=False, timeout:int=60):
            try:
                if isinstance(timeout, str):
                    timeout = int(timeout)
                if timeout <= 0:
                    raise ValueError(f"timeout must be greater than 0. timeout={timeout}")

                server_ok = await asyncio.to_thread(
                    self.check_server,
                    find_svname=True,
                    retry_count=retry_count,
                    retry_interval=retry_interval,
                    outstatus=outstatus,
                )
                if not server_ok:
                    yield dict(error=f"Connected server failed or server not found. svname={self.svname.split('-')[1]}")
                    return

                reskey = common.random_string()
                reskey = f"cl-{reskey}-{int(time.time())}"
                await asyncio.to_thread(
                    self.redis_cli.rpush,
                    self.svname,
                    f"{cmd} {reskey} {' '.join([str(p) for p in params])}",
                )
                if nowait:
                    return

                stime = time.monotonic()
                while True:
                    if time.monotonic() - stime > timeout:
                        raise Exception(f"Response timed out.")

                    res = await asyncio.to_thread(self.redis_cli.blpop, reskey, 0.1)
                    if res is None or len(res) <= 0:
                        await asyncio.sleep(0.001)
                        continue
                    if self.logger.level == logging.DEBUG:
                        self.logger.debug(f"redis_cli ({(time.monotonic()-stime):.3f}s): {reskey}, {self.svname}, {cmd}")
                    stime = time.monotonic()
                    if sse:
                        msg = await asyncio.to_thread(self._res_cmd, reskey, res, True)
                        yield msg
                        if 'end' in msg:
                            return
                    else:
                        yield await asyncio.to_thread(self._res_cmd, reskey, res, False)
                        return

                raise KeyboardInterrupt(f"Stop command.")
            except KeyboardInterrupt as e:
                self.logger.warning(f"Stop command. cmd={cmd}", exc_info=True)
                yield dict(error=f"Stop command. cmd={cmd}")
                return
            except Exception as e:
                self.logger.warning(f"fail to execute command. cmd={cmd}, msg={e}", exc_info=True)
                yield dict(error=f"fail to execute command. cmd={cmd}, msg={e}")
                return

        async for msg in send(nowait, timeout):
            yield msg

    def _res_cmd(self, reskey:str, res_msg:bytes, sse:bool=False) -> dict:
        """
        Redisサーバーからの応答を解析する

        Args:
            reskey (str): Redisサーバーからの応答のキー
            res_msg (bytes): Redisサーバーからの応答
            sse (bool, optional): サーバーサイドからの終了メッセージを受けるまで連続してレスポンスを受け取る. Defaults to False.

        Returns:
            dict: 解析された応答
        """
        if type(res_msg) is tuple:
            res_msg = res_msg[1]
        reskbyte = len(res_msg) / 1024
        msg = res_msg.decode('utf-8')
        res_json = json.loads(msg)
        # SSEモードで、'end'の値が真の完了を示す場合（True または 1）のみKeyを削除
        should_delete = False
        if not sse:
            should_delete = True
        elif sse and 'end' in res_json:
            end_value = res_json.get('end')
            if end_value is True or end_value == 1:
                should_delete = True

        if should_delete:
            self.redis_cli.delete(reskey)
        res_json = common.result_format(res_json, self.logger, pf=[
            dict(key="receive", val=f"{reskbyte:.3f}KB"),
        ])
        return res_json

    def receive_showimg(self):
        if not self.check_server(find_svname=False):
            return None, None
        result = self.lpop(self.siname)
        if result is None or len(result) <= 0:
            return None, None
        msg = result.decode().split(' ')
        if self.logger.level == logging.DEBUG:
            msg_str = common.to_str(msg, slise=100)
            self.logger.debug(f"redis_client.receive_showimg: self.siname={self.siname}, msg={msg_str}")
        if len(msg) <= 0:
            return None, None
        cmd = msg[0]
        if cmd == "text":
            value = convert.b64str2str(msg[1])
            return cmd, value
        elif cmd == "outputs":
            value = convert.b64str2str(msg[1])
            ret = cmd, json.loads(value)
            return ret
        elif cmd == "output_image":
            line = convert.b64str2str(msg[1])
            capture_data = line.split(',')
            t = capture_data[0]
            img = capture_data[1]
            h = int(capture_data[2])
            w = int(capture_data[3])
            c = int(capture_data[4])
            filename = capture_data[5]
            img_npy = convert.b64str2npy(img, shape=(h, w, c) if c > 0 else (h, w))
            img_bytes = convert.npy2imgfile(img_npy)
            return cmd, (filename, img_bytes)
        else:
            self.logger.warning(f"Unsupported cmd. cmd={cmd}")
            return None, None

    def send_showimg(self, cmd:str, outputs:Dict[str, Any], output_image:Image.Image=None, maxrecsize:int=200):
        """
        後処理結果をRedisサーバーに送信する

        Args:
            cmd (str): コマンド
            outputs (Dict[str, Any]): 後処理結果
            output_image (Image.Image, optional): 画像データ. Defaults to None.
            maxrecsize (int, optional): 最大レコードサイズ. Defaults to 200.
        """
        if cmd not in ["text", "outputs", "output_image"]:
            self.logger.warning(f"Unsupported cmd. cmd={cmd}")
            return dict(warn=f"Unsupported cmd. cmd={cmd}")
        if not self.check_server(find_svname=True):
            return dict(error=f"Server chack failed. svname={self.svname.split('-')[1]}")
        llen = self.redis_cli.llen(self.siname)
        if llen > maxrecsize:
            self.logger.warning(f"Cancelled execution of showimg. '{self.siname}' list is full. llen={llen} maxrecsize={maxrecsize}")
            return dict(warn=f"Cancelled execution of showimg. '{self.siname}' list is full. llen={llen} maxrecsize={maxrecsize}")
        try:
            if cmd == "outputs":
                if self.logger.level == logging.DEBUG:
                    outputs_str = common.to_str(outputs, slise=100)
                    self.logger.debug(f"redis_client.send_showimg: self.siname={self.siname}, cmd={cmd}, outputs={outputs_str}")
                value = convert.str2b64str(json.dumps(outputs, default=common.default_json_enc))
                self.redis_cli.rpush(self.siname, f"{cmd} {value}")
            elif cmd == "output_image":
                img_npy = convert.img2npy(output_image)
                img_b64 = convert.npy2b64str(img_npy)
                output_image_name = outputs['output_image_name'] if 'output_image_name' in outputs else f'{datetime.datetime.now().strftime("%Y%m%d%H%M%S")}.capture'
                img_line = f"capture,{img_b64},{img_npy.shape[0]},{img_npy.shape[1]},{img_npy.shape[2] if len(img_npy.shape) > 2 else -1}, {output_image_name}"
                value = convert.str2b64str(img_line)
                self.redis_cli.rpush(self.siname, f"{cmd} {value}")
            elif cmd == "text":
                value = convert.str2b64str(outputs)
                self.redis_cli.rpush(self.siname, f"{cmd} {value}")
            else:
                self.logger.warning(f"outputs are not supported type. {type(outputs)} cmd='{cmd}' llen={llen}. outputs={outputs}")
                return dict(warn=f"outputs are not supported type. {type(outputs)} cmd='{cmd}' llen={llen}. outputs={outputs}")
        except Exception as e:
            self.logger.warning(f"Failed to publish to Redis server. cmd='{cmd}' llen={llen}. {e}", exc_info=True)
            return dict(warn=f"Failed to publish to Redis server. cmd='{cmd}' llen={llen}. {e}")
        return dict(success=f"Success execution of showimg. cmd='{cmd}' llen={llen+1}.")

    def list_server(self) -> List[Dict[str, Any]]:
        """
        起動しているサーバーリストを取得する

        Returns:
            List[Dict[str, Any]]: サーバーのリスト
        """
        hblist = self.keys("hb-*")
        svlist = []
        for hb in hblist:
            hb = hb.decode()
            svname = hb.replace("hb-", "")
            try:
                val = self.hget(hb, 'receive_cnt')
                receive_cnt = int(val.decode()) if val is not None else 0
                val = self.hget(hb, 'success_cnt')
                success_cnt = int(val.decode()) if val is not None else 0
                val = self.hget(hb, 'warn_cnt')
                warn_cnt = int(val.decode()) if val is not None else 0
                val = self.hget(hb, 'error_cnt')
                error_cnt = int(val.decode()) if val is not None else 0
                val = self.hget(hb, 'active_cnt')
                active_cnt = int(val.decode()) if val is not None else 0
                val = self.hget(hb, 'status')
                status = val.decode() if val is not None else "unknown"
                val = self.hget(hb, 'ctime')
                ctime = time.strftime('%Y/%m/%d %H:%M:%S', time.localtime(float(val.decode()))) if val is not None else "-"
                # アクティブタスク情報を取得（hbname ハッシュ内で active_tasks_ で始まるフィールド）
                hb_data = self.hgetall(hb)
                active_tasks = []
                for key, value in hb_data.items():
                    key_str = key.decode() if isinstance(key, bytes) else key
                    if key_str.startswith('active_tasks_'):
                        thread_id = key_str.replace('active_tasks_', '')
                        val = value.decode() if isinstance(value, bytes) else value
                        task, status, start_tm, proc_cnt, msg = val.split('&&')
                        start_tm_str = time.strftime('%Y/%m/%d %H:%M:%S', time.localtime(float(start_tm))) if start_tm else "-"
                        proc_cnt = float(proc_cnt) if proc_cnt else 0.0
                        active_tasks.append(dict(id=thread_id, task=task, status=status, start_tm=start_tm_str, proc_cnt=proc_cnt, msg=msg))
                # start_tmで昇順にソート
                active_tasks.sort(key=lambda x: x['start_tm'], reverse=True)
            except redis.exceptions.ResponseError:
                self.logger.warn(f"ResponseError. {hb}", exc_info=True)
                active_tasks = []
            svlist.append(dict(svname=svname, status=status, ctime=ctime,
                               receive_cnt=receive_cnt, success_cnt=success_cnt, warn_cnt=warn_cnt, error_cnt=error_cnt, active_cnt=active_cnt, active_tasks=active_tasks))
        return svlist