from cmdbox.app import common, client, feature
from cmdbox.app.commons import convert, limiter, redis_client, resdata, validator
from cmdbox.app.options import Options
from pathlib import Path
from typing import Dict, Any, Tuple, List, Union
import argparse
import logging
import json
import pydantic
import re


class AgentMcpSave(feature.OneshotResultEdgeFeature, validator.Validator, limiter.LimitedFeature):
    def get_mode(self) -> Union[str, List[str]]:
        return 'agent'

    def get_cmd(self) -> str:
        return 'mcpsv_save'

    def get_option(self) -> Dict[str, Any]:
        return dict(
            use_redis=self.USE_REDIS_TRUE, nouse_webmode=False, use_agent=False,
            description_ja="MCP サーバ設定を保存します。",
            description_en="Saves MCP server configuration.",
            choice=[
                dict(opt="mcpserver_name", type=Options.T_STR, default='mcpserver', required=True, multi=False, hide=False, choice=None,
                    description_ja="リモートMCPサーバーの名前を指定します。省略した場合は`mcpserver`となります。",
                    description_en="Specify the name of the MCP server. If omitted, it will be `mcpserver`.",),
                dict(opt="mcpserver_url", type=Options.T_STR, default='http://localhost:8091/mcp', required=True, multi=False, hide=False, choice=None,
                    description_ja="リモートMCPサーバーのURLを指定します。省略した場合は`http://localhost:8091/mcp`となります。",
                    description_en="Specifies the URL of the remote MCP server. If omitted, it will be `http://localhost:8091/mcp`.",),
                dict(opt="mcpserver_delegated_auth", type=Options.T_BOOL, default=False, required=False, multi=False, hide=False, choice=[True, False],
                    description_ja="リモートMCPサーバーの認証を現在のログインユーザーのAPI Keyを使用して行います。",
                    description_en="Authenticate with the remote MCP server using the API key of the currently logged-in user.",),
                dict(opt="mcpserver_apikey", type=Options.T_PASSWD, default=None, required=False, multi=False, hide=False, choice=None,
                    description_ja="A2A Server起動（AgentCard作成）時のリモートMCPサーバーのAPI Keyを指定します。 `mcpserver_delegated_auth` が無効な場合は、MCP実行時に使用も使用されます。",
                    description_en="Specify the API key for the remote MCP server when starting the A2A Server (creating an AgentCard). If `mcpserver_delegated_auth` is disabled, this key is also used when running MCP.",),
                dict(opt="mcpserver_transport", type=Options.T_STR, default='streamable-http', required=True, multi=False, hide=False, choice=['', 'streamable-http', 'sse'],
                    description_ja="リモートMCPサーバーのトランスポートを指定します。省略した場合は`streamable-http`となります。",
                    description_en="Specifies the transport of the remote MCP server. If omitted, it is `streamable-http`.",),
                dict(opt="mcp_tools", type=Options.T_MLIST, default=None, required=False, multi=False, hide=False, choice=[],
                    callcmd="async () => {const user = await cmdbox.user_info();"
                            + "let apikey = $(\"[name='mcpserver_apikey']\").val();"
                            + "if (!apikey && user && user['apikeys']) {"
                            + "  const keys = Object.keys(user['apikeys']);"
                            + "  if (keys.length > 0) apikey = user['apikeys'][keys[0]][0];"
                            + "}"
                            + "await cmdbox.callcmd('agent','mcp_client',{"
                            + "'mcpserver_url':$(\"[name='mcpserver_url']\").val(),"
                            + "'mcpserver_apikey':apikey,"
                            + "'mcpserver_transport':$(\"[name='mcpserver_transport']\").val(),"
                            + "'operation':'list_tools',"
                            + "},(res)=>{"
                            + "const val = $(\"[name='mcp_tools']\").val();"
                            + "$(\"[name='mcp_tools']\").empty();"
                            + "res['data'].map(elm=>{$(\"[name='mcp_tools']\").append('<option value=\"'+elm[\"name\"]+'\">'+elm[\"name\"]+'</option>');});"
                            + "$(\"[name='mcp_tools']\").val(val);"
                            + "},$(\"[name='title']\").val(),'mcp_tools');"
                            + "}",
                    description_ja="リモートサーバーが提供しているツールを指定します。",
                    description_en="Specify the tools provided by the remote server.",),
            ]
        )

    @limiter.async_apprun_check_limit
    @validator.async_apprun_check
    async def apprun(self, logger: logging.Logger, args: argparse.Namespace, tm: float, pf: List[Dict[str, float]] = []) -> Tuple[int, Dict[str, Any], Any]:

        if not args.mcpserver_delegated_auth and (not hasattr(args, 'mcpserver_apikey') or args.mcpserver_apikey is None):
            msg = dict(warn="Please specify --mcpserver_apikey or enable --mcpserver_delegated_auth")
            return self.RESP_WARN, msg, None

        configure = dict(
            mcpserver_name=args.mcpserver_name,
            mcpserver_url=args.mcpserver_url,
            mcpserver_apikey=args.mcpserver_apikey,
            mcpserver_delegated_auth=args.mcpserver_delegated_auth,
            mcpserver_transport=args.mcpserver_transport,
            mcpserver_mcp_tools=args.mcp_tools,
            save_mode=args.save_mode if hasattr(args, 'save_mode') else None,
        )

        payload_b64 = convert.str2b64str(common.to_str(configure))

        cl = client.Client(logger, redis_host=args.host, redis_port=args.port, redis_password=args.password, svname=args.svname)
        ret = await cl.redis_cli.asend_cmd(self.get_svcmd(), [payload_b64],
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

    @limiter.svrun_check_limit
    def svrun(self, data_dir:Path, logger:logging.Logger, redis_cli:redis_client.RedisClient, msg:List[str],
              sessions:Dict[str, Dict[str, Any]]) -> int:
        reskey = msg[1]
        try:
            configure = json.loads(convert.b64str2str(msg[2]))

            name = configure.get('mcpserver_name')
            configure_path = data_dir / ".agent" / f"mcpsv-{name}.json"
            configure_path.parent.mkdir(parents=True, exist_ok=True)
            chk, msg = self.check_save_mode(name, configure, configure_path)
            if not chk:
                redis_cli.rpush(reskey, msg)
                return self.RESP_WARN
            with configure_path.open('w', encoding='utf-8') as f:
                json.dump(configure, f, indent=4)
            msg = dict(success=f"MCP server configuration saved to '{str(configure_path)}'.")
            redis_cli.rpush(reskey, msg)
            return self.RESP_SUCCESS

        except Exception as e:
            msg = dict(warn=f"{self.get_mode()}_{self.get_cmd()}: {e}")
            logger.warning(f"{self.get_mode()}_{self.get_cmd()}: {e}", exc_info=True)
            redis_cli.rpush(reskey, msg)
            return self.RESP_WARN

    def svrun_registrations(self, data_dir, logger, opt, msg):
        agent_dir = data_dir / '.agent'
        paths = agent_dir.glob(f"mcpsv-*.json")
        count = len(list(paths))
        return count
