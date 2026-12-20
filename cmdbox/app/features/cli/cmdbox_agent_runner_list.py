from cmdbox.app import common, client, feature
from cmdbox.app.commons import cache, convert, redis_client, resdata, validator
from cmdbox.app.options import Options
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import logging
import json
import pydantic


class AgentRunnerList(feature.OneshotResultEdgeFeature, validator.Validator):
    def get_mode(self) -> Union[str, List[str]]:
        return 'agent'

    def get_cmd(self) -> str:
        return 'runner_list'

    def get_option(self) -> Dict[str, Any]:
       return dict(
          use_redis=self.USE_REDIS_TRUE, nouse_webmode=False, use_agent=False,
          description_ja="保存されているRunner設定を一覧表示します。",
          description_en="Lists saved runner configurations.",
          choice=[
                dict(opt="kwd", type=Options.T_STR, default=None, required=False, multi=False, hide=False, choice=None,
                    description_ja=f"検索したい名前を指定します。中間マッチで検索します。",
                    description_en=f"Specify the name you want to search for. Searches for partial matches."),
            ]
       )

    @cache.async_apprun_cache(exclude_fn=lambda args: hasattr(args,'kwd') and args.kwd)
    @validator.async_apprun_check
    async def apprun(self, logger: logging.Logger, args: argparse.Namespace, tm: float, pf: List[Dict[str, float]] = []) -> Tuple[int, Dict[str, Any], Any]:

        payload = dict(kwd=args.kwd)
        payload_b64 = convert.str2b64str(common.to_str(payload))

        cl = client.Client(logger, redis_host=args.host, redis_port=args.port, redis_password=args.password, svname=args.svname)
        ret = await cl.redis_cli.asend_cmd(self.get_svcmd(), [payload_b64],
                                           retry_count=args.retry_count, retry_interval=args.retry_interval, timeout=args.timeout, nowait=False)
        if 'success' not in ret:
            return self.RESP_WARN, ret, cl
        return self.RESP_SUCCESS, ret, cl

    def output_schema(self) -> type:
        class RunnerInfo(pydantic.BaseModel):
            name: str = pydantic.Field(description="ランナー名")
            path: str = pydantic.Field(description="設定ファイルパス")
            runner_priority: Union[int, None] = pydantic.Field(default=None, description="ランナー優先度")
        class Data(resdata.Data):
            data: List[RunnerInfo] = pydantic.Field(default_factory=list, description="処理結果のデータ")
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

    def svrun(self, data_dir:Path, logger:logging.Logger, redis_cli:redis_client.RedisClient, msg:List[str],
              sessions:Dict[str, Dict[str, Any]]) -> int:
        """
        サーバー側で受け取ったlistコマンドを処理します。
        """
        reskey = msg[1]
        try:
            payload = json.loads(convert.b64str2str(msg[2]))

            kwd = payload.get('kwd')
            if kwd is None or kwd == '':
                kwd = '*'
            agent_dir = data_dir / '.agent'
            results: List[Dict[str, Any]] = []
            if agent_dir.exists() and agent_dir.is_dir():
                paths = agent_dir.glob(f"runner-{kwd}.json")
                for p in sorted(paths):
                    name = p.name
                    if not name.startswith('runner-') or not name.endswith('.json'):
                        continue
                    runner_info = dict(name=name[7:-5], path=str(p))
                    try:
                        with p.open('r', encoding='utf-8') as f:
                            data = json.load(f)
                            runner_info['runner_priority'] = data.get('runner_priority', 9999)
                    except Exception as e:
                        logger.warning(f"Failed to read runner_priority from {p}: {e}")
                        runner_info['runner_priority'] = None
                    results.append(runner_info)

            msg = dict(success=results)
            redis_cli.rpush(reskey, msg)
            return self.RESP_SUCCESS

        except Exception as e:
            msg = dict(warn=f"{self.get_mode()}_{self.get_cmd()}: {e}")
            logger.warning(f"{self.get_mode()}_{self.get_cmd()}: {e}", exc_info=True)
            redis_cli.rpush(reskey, msg)
            return self.RESP_WARN
