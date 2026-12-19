from cmdbox.app import common, client, feature
from cmdbox.app.commons import convert, limiter, redis_client, resdata, validator
from cmdbox.app.options import Options
from cmdbox.app.features.cli import (
    cmdbox_agent_agent_list,
    cmdbox_agent_mcpsv_list,
    cmdbox_llm_list,
    cmdbox_skill_list,
)
from cmdbox.app.features.cli.agent import agant_base
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import logging
import json
import pydantic
import re


class AgentAgentWarmup(agant_base.AgentBase, validator.Validator):

    def __init__(self, appcls, ver, language:str=None):
        super().__init__(appcls, ver, language=language)

    def get_mode(self) -> Union[str, List[str]]:
        return 'agent'

    def get_cmd(self) -> str:
        return 'agent_warmup'

    def get_option(self) -> Dict[str, Any]:

        return dict(
            use_redis=self.USE_REDIS_TRUE, nouse_webmode=False, use_agent=False,
            description_ja="Agent 処理を実行する前準備を行います。",
            description_en="Performs preparations before executing agent processing.",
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
                    description_en="Specifies the number of reconnections to the Redis server.If less than 0 is specified, reconnection is forever."),
                dict(opt="retry_interval", type=Options.T_INT, default=5, required=False, multi=False, hide=True, choice=None,
                    description_ja="Redisサーバーに再接続までの秒数を指定します。",
                    description_en="Specifies the number of seconds before reconnecting to the Redis server."),
                dict(opt="timeout", type=Options.T_INT, default="60", required=False, multi=False, hide=True, choice=None,
                    description_ja="サーバーの応答が返ってくるまでの最大待ち時間を指定。",
                    description_en="Specify the maximum waiting time until the server responds."),
            ]
        )

    @validator.async_apprun_check
    async def apprun(self, logger:logging.Logger, args:argparse.Namespace, tm:float,
                     pf:List[Dict[str, float]]=[]) -> Tuple[int, Dict[str, Any], Any]:
        payload = dict()
        payload_b64 = convert.str2b64str(common.to_str(payload))

        cl = client.Client(logger, redis_host=args.host, redis_port=args.port,
                           redis_password=args.password, svname=args.svname)
        ret = await cl.redis_cli.asend_cmd(
            self.get_svcmd(), [payload_b64], retry_count=args.retry_count,
            retry_interval=args.retry_interval, timeout=args.timeout, nowait=False)
        if 'success' not in ret:
            return self.RESP_WARN, ret, cl
        return self.RESP_SUCCESS, ret, cl

    def output_schema(self) -> type:
        class Data(resdata.Data):
            warmup: bool = pydantic.Field(default=True, description="ウォームアップが完了したか")
            elapsed_seconds: Union[float, None] = pydantic.Field(default=None, description="ウォームアップ処理時間")
            modules_loaded: Union[List[str], None] = pydantic.Field(default=None, description="ロードに成功したモジュール")
            modules_failed: Union[Dict[str, str], None] = pydantic.Field(default=None, description="ロードに失敗したモジュール")

        class Result(resdata.Result):
            success: Union[Data, None] = pydantic.Field(default=None, description="成功した場合の結果")
        return Result

    def is_cluster_redirect(self):
        return True

    async def svrun(self, data_dir:Path, logger:logging.Logger,
                    redis_cli:redis_client.RedisClient, msg:List[str],
                    sessions:Dict[str, Dict[str, Any]]) -> int:
        reskey = msg[1]
        try:
            import importlib
            import time

            start_tp = time.perf_counter()
            payload = json.loads(convert.b64str2str(msg[2]))

            modules = (
                'litellm',
                'openai',
                'httpx',
                'fastapi.openapi.models',
                'google.genai',
                'google.adk.agents',
                'google.adk.models',
                'google.adk.models.lite_llm',
                'google.adk.apps',
                'google.adk.runners',
                'google.adk.sessions',
                'google.adk.sessions.database_session_service',
                'google.adk.artifacts.file_artifact_service',
                'google.adk.artifacts.in_memory_artifact_service',
                'google.adk.tools.set_model_response_tool',
                'google.adk.tools.mcp_tool.mcp_toolset',
                'google.adk.tools.mcp_tool.mcp_session_manager',
                'google.adk.agents.readonly_context',
                'google.adk.agents.remote_a2a_agent',
                'google.adk.planners',
                'google.adk.skills',
                'google.adk.tools.skill_toolset',
                'google.adk.auth.auth_credential',
                'google.adk.agents.run_config',
                'google.adk.events',
                'google.adk.plugins.base_plugin',
                'google.adk.agents.invocation_context',
                'google.adk.agents.callback_context',
                'google.adk.tools.base_tool',
                'google.adk.tools.tool_context',
                'a2a.client.client_factory',
                'mcp.types',
                'cmdbox.app.features.cli.cmdbox_tts_say',
                'cmdbox.app.features.cli.agent',
                'cmdbox.app.features.cli.agent.dangerous_sequence',
                'cmdbox.app.features.cli.agent.detection_malicious_keyword',
                'cmdbox.app.features.cli.agent.detection_sql_injection',
                'cmdbox.app.features.cli.agent.detection_template_injection',
                'cmdbox.app.features.cli.agent.javascript_injection',
            )

            modules_loaded = []
            modules_failed = {}
            for module_name in modules:
                try:
                    importlib.import_module(module_name)
                    modules_loaded.append(module_name)
                except Exception as e:
                    modules_failed[module_name] = str(e)

            elapsed = time.perf_counter() - start_tp
            redis_cli.rpush(reskey, dict(success=dict(
                warmup=True,
                elapsed_seconds=round(elapsed, 3),
                modules_loaded=modules_loaded,
                modules_failed=modules_failed,
            )))
            return self.RESP_SUCCESS

        except Exception as e:
            msg = dict(warn=f"{self.get_mode()}_{self.get_cmd()}: {e}")
            logger.warning(f"{self.get_mode()}_{self.get_cmd()}: {e}", exc_info=True)
            redis_cli.rpush(reskey, msg)
            return self.RESP_WARN
