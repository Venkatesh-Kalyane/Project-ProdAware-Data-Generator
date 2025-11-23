import sqlite3
from typing import List, Dict, Any, Optional
import pandas as pd
from pathlib import Path

# Adjust paths if your root structure is different
PROD_DB_PATH = Path("../Prod/prod.db").resolve()
STAGE_DB_PATH = Path("./stage.db").resolve()


def get_connection(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def get_tables(db_path: Path) -> List[str]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type='table' AND name NOT LIKE 'sqlite_%';"
        ).fetchall()
    return [r["name"] for r in rows]


def get_table_schema(db_path: Path, table: str) -> List[Dict[str, Any]]:
    with get_connection(db_path) as conn:
        # PRAGMA accepts table name as a string argument, safe like this
        rows = conn.execute(f"PRAGMA table_info('{table}')").fetchall()
    return [dict(r) for r in rows]


def get_foreign_keys(db_path: Path, table: str) -> List[Dict[str, Any]]:
    with get_connection(db_path) as conn:
        rows = conn.execute(f"PRAGMA foreign_key_list('{table}')").fetchall()
    return [dict(r) for r in rows]


def read_table_as_df(db_path: Path, table: str, limit: Optional[int] = None) -> pd.DataFrame:
    """Read a table into a DataFrame. Quote table name so reserved words like `order` work."""
    with get_connection(db_path) as conn:
        # Always quote identifiers
        table_quoted = f'"{table}"'
        query = f"SELECT * FROM {table_quoted}"
        if limit:
            query += f" LIMIT {limit}"
        return pd.read_sql_query(query, conn)


def create_table_like_prod(table: str) -> None:
    """Create a table in Stage with the same schema as in Prod."""
    with get_connection(PROD_DB_PATH) as prod_conn, get_connection(STAGE_DB_PATH) as stage_conn:
        row = prod_conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
            (table,),
        ).fetchone()
        if not row:
            raise ValueError(f"Table {table} not found in Prod DB.")

        create_sql = row["sql"]
        # Make sure we don't depend on exact quoting style, just swap the first CREATE TABLE
        if "CREATE TABLE" in create_sql:
            create_sql = create_sql.replace("CREATE TABLE", "CREATE TABLE IF NOT EXISTS", 1)
        else:
            # Fallback – in case for some reason the string is slightly different
            create_sql = f"CREATE TABLE IF NOT EXISTS \"{table}\" AS SELECT * FROM \"{table}\" WHERE 1=0"

        stage_conn.execute(create_sql)
        stage_conn.commit()


def append_df_to_stage(df: pd.DataFrame, table: str) -> None:
    with get_connection(STAGE_DB_PATH) as conn:
        df.to_sql(table, conn, if_exists="append", index=False)
