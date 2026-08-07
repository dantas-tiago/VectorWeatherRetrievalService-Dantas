"""
Lakebase connection helper - Direct token version for VectorWeatherRetrievalService.
Uses Databricks token directly without requiring secret scopes.
"""

from contextlib import contextmanager
import psycopg2
from psycopg2.extras import RealDictCursor
from databricks.sdk import WorkspaceClient

# Connection parameters
_HOST = "ep-soft-morning-d8p9qoqj.database.us-east-2.cloud.databricks.com"
_PORT = 5432
_DATABASE = "databricks_postgres"
_USER = "admin"

def _get_connection_url() -> str:
    """Build connection URL using current Databricks token."""
    w = WorkspaceClient()
    token = w.config.token
    return f"postgresql://{_USER}:{token}@{_HOST}:{_PORT}/{_DATABASE}?sslmode=require"

@contextmanager
def get_connection():
    """Yield a raw psycopg2 connection with a RealDictCursor factory."""
    conn = psycopg2.connect(_get_connection_url(), cursor_factory=RealDictCursor)
    try:
        yield conn
    finally:
        conn.close()

def run_query(sql: str, params: tuple | dict | None = None) -> list[dict]:
    """Run a read query against Lakebase and return rows as list[dict]."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()

def run_write(sql: str, params: tuple | dict | None = None) -> int:
    """Run an INSERT/UPDATE/DELETE against Lakebase, return affected row count."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            conn.commit()
            return cur.rowcount
