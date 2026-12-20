from cmdbox.app import common, client
from cmdbox.app.commons import convert, redis_client, resdata, validator
from cmdbox.app.features.cli.datasource import datasource_base
from cmdbox.app.options import Options
from pathlib import Path
from typing import Any, Dict, List, Tuple, Union
import argparse
import json
import logging
import pydantic


class DatasourceTblCreate(datasource_base.DatasourceBase, validator.Validator):
    def get_mode(self) -> Union[str, List[str]]:
        return 'datasource'

    def get_cmd(self) -> str:
        return 'tbl_create'

    def get_option(self) -> Dict[str, Any]:
        return dict(
            use_redis=self.USE_REDIS_TRUE, nouse_webmode=False, use_agent=False,
            description_ja="指定したデータソースにテーブルを作成します。",
            description_en="Creates a table in the specified datasource.",
            choice=[
                dict(opt="dsname", type=Options.T_STR, default=None, required=True, multi=False, hide=False, choice=None,
                     description_ja="接続先データソースの識別名を指定します。",
                     description_en="Specify the identifier name of the target datasource."),
                dict(opt="schema", type=Options.T_STR, default=None, required=False, multi=False, hide=False, choice=None,
                     description_ja="スキーマ名を指定します。省略時はスキーマなしで操作します。",
                     description_en="Specify the schema name. If omitted, the operation is performed without a schema."),
                dict(opt="tblname", type=Options.T_STR, default=None, required=True, multi=False, hide=False, choice=None,
                     description_ja="作成するテーブル名を指定します。",
                     description_en="Specify the table name to create."),
                dict(opt="tblcolumns", type=Options.T_TEXT, default=None, required=True, multi=True, hide=False, choice=None,
                     description_ja=(
                         'カラム定義をJSON配列形式で指定します。'
                         '各要素は `{"name": "col", "type": "INTEGER", "nullable": true, "primary_key": false, "default": null}` 形式です。'
                     ),
                     description_en=(
                         'Specify column definitions as a JSON array. '
                         'Each element has the form `{"name": "col", "type": "INTEGER", "nullable": true, "primary_key": false, "default": null}`.'
                     )),
                dict(opt="if_not_exists", type=Options.T_BOOL, default=False, required=False, multi=False, hide=False, choice=[True, False],
                     description_ja="テーブルが既に存在する場合にエラーを出さないようにするかどうかを指定します。",
                     description_en="Specify whether to suppress an error if the table already exists."),
            ]
        )

    @validator.async_apprun_check
    async def apprun(self, logger: logging.Logger, args: argparse.Namespace, tm: float, pf: List[Dict[str, float]] = []) -> Tuple[int, Dict[str, Any], Any]:
        payload = dict(
            dsname=args.dsname,
            schema=args.schema if hasattr(args, 'schema') else None,
            tblname=args.tblname,
            tblcolumns=args.tblcolumns,
            if_not_exists=args.if_not_exists if hasattr(args, 'if_not_exists') else True,
        )
        try:
            return await self.route_apprun(args, payload, logger, tm, pf)
        except Exception as e:
            logger.warning(f"{self.get_mode()}_{self.get_cmd()}: {e}", exc_info=True)
            ret = dict(warn=f"{self.get_mode()}_{self.get_cmd()}: {e}")
            return self.RESP_WARN, ret, None

    def output_schema(self) -> type:
        class Data(resdata.Data):
            data: Union[str, None] = pydantic.Field(default=None, description="処理結果のデータ")
        class Result(resdata.Result):
            success: Union[Data, None] = pydantic.Field(default=None, description="成功した場合の結果")
        return Result

    def is_cluster_redirect(self):
        return False

    def svrun(self, data_dir: Path, logger: logging.Logger, redis_cli: redis_client.RedisClient,
              msg: List[str], sessions: Dict[str, Dict[str, Any]]) -> int:
        reskey = msg[1]
        payload = json.loads(convert.b64str2str(msg[2]))
        ret = self._do_run(data_dir, payload, logger)
        redis_cli.rpush(reskey, ret)
        return self.RESP_SUCCESS if 'success' in ret else self.RESP_WARN

    def _build_col_def(self, col: Dict[str, Any]) -> str:
        name = self.validate_identifier(col['name'])
        col_type = self.validate_col_type(col['type'])
        parts = [f"{name} {col_type}"]
        if col.get('primary_key'):
            parts.append('PRIMARY KEY')
        if not col.get('nullable', True) and not col.get('primary_key'):
            parts.append('NOT NULL')
        if col.get('default') is not None:
            default_val = col['default']
            if isinstance(default_val, str):
                # 文字列リテラルはシングルクォートでエスケープ（シングルクォートを二重に）
                escaped = default_val.replace("'", "''")
                parts.append(f"DEFAULT '{escaped}'")
            else:
                parts.append(f"DEFAULT {default_val}")
        return ' '.join(parts)

    def _do_run(self, data_dir: Path, payload: Dict[str, Any], logger: logging.Logger) -> Dict[str, Any]:
        conn = None
        try:
            schema = payload.get('schema') or None
            tblname = self.validate_identifier(payload['tblname'])
            col_defs: List[Dict[str, Any]] = [json.loads(col_def_str) for col_def_str in payload['tblcolumns']]
            if_not_exists = payload.get('if_not_exists', True)
            if not col_defs:
                raise ValueError("At least one column definition is required.")
            col_parts = [self._build_col_def(c) for c in col_defs]
            ine_clause = 'IF NOT EXISTS ' if if_not_exists else ''
            with self.get_connection(payload) as (conn, dbtype):
                qualified_tbl = self.qualified_name(schema, tblname, dbtype)
                sql = f"CREATE TABLE {ine_clause}{qualified_tbl} ({', '.join(col_parts)})"
                with conn.cursor() as cur:
                    cur.execute(sql)
                conn.commit()
            return dict(success=dict(data=f"Table '{qualified_tbl}' created."))
        except Exception as e:
            logger.warning(f"{self.get_mode()}_{self.get_cmd()}: {e}", exc_info=True)
            return dict(warn=f"{self.get_mode()}_{self.get_cmd()}: {e}")
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
