import sqlglot
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine


class MultiDB:
    # SQLAlchemyのdialect名 -> SQLGlotのdialect名の対応表
    DIALECT_MAP = dict(
        postgresql="postgres",
        sqlite="sqlite",
        mssql="tsql",
    )

    def __init__(self, connection_url:str, source_dialect:str="postgres"):
        """
        複数のデータベース接続を管理するクラスの初期化

        Args:
            connection_url (str): データベース接続URL
            source_dialect (str, optional): 変換元のSQL方言. Defaults to "postgres".
        """
        self.engine: Engine = create_engine(connection_url)
        self.source_dialect = source_dialect
        sa_dialect = self.engine.dialect.name
        if sa_dialect not in self.DIALECT_MAP:
            raise ValueError(f"未対応のDB方言です: {sa_dialect}")
        self.target_dialect = self.DIALECT_MAP[sa_dialect]

    def transpile(self, sql: str) -> str:
        """
        入力SQLを接続先DBの方言に変換

        Args:
            sql (str): 変換するSQL
        Returns:
            str: 変換後のSQL
        """
        # 変換元と変換先が同じ場合はそのまま返す（または整形のみ行う）
        transpiled = sqlglot.transpile(
            sql,
            read=self.source_dialect,
            write=self.target_dialect,
        )
        return transpiled[0]

    def execute(self, db_name:str, query:str):
        """
        指定したデータベースでクエリを実行します

        Args:
            db_name (str): データベース名
            query (str): 実行するSQLクエリ

        Returns:
            ResultProxy: SQLAlchemyの実行結果
        """
        target_sql = self.transpile(query)

        if db_name not in self.engines:
            raise ValueError(f"Unknown database: {db_name}")
        engine:Engine = self.engines[db_name]
        with engine.connect() as conn:
            return conn.execute(text(target_sql))