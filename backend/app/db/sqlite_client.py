"""MySQL 数据库客户端（连接池 + 线程安全）"""

import datetime
import pymysql
from dbutils.pooled_db import PooledDB
from contextlib import contextmanager

from config.settings import (
    MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE,
)
from app.db.migrations import ALL_TABLES


def _convert_sql(sql: str) -> str:
    """将 SQLite 风格的 ? 占位符转换为 pymysql 的 %s"""
    return sql.replace("?", "%s")


def _normalize_row(row: dict | None) -> dict | None:
    """统一把 datetime/date 对象转为字符串，保持与 SQLite 时代一致的返回类型"""
    if not row:
        return None
    out = {}
    for k, v in row.items():
        if isinstance(v, (datetime.datetime, datetime.date)):
            out[k] = v.strftime("%Y-%m-%d %H:%M:%S") if isinstance(v, datetime.datetime) else v.strftime("%Y-%m-%d")
        else:
            out[k] = v
    return out


class MySQLClient:
    """MySQL 连接池管理（线程安全）"""

    def __init__(self):
        self.pool = PooledDB(
            creator=pymysql,
            maxconnections=10,
            mincached=2,
            maxcached=5,
            blocking=True,
            host=MYSQL_HOST,
            port=MYSQL_PORT,
            user=MYSQL_USER,
            password=MYSQL_PASSWORD,
            database=MYSQL_DATABASE,
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=False,
        )

    @contextmanager
    def cursor(self):
        conn = self.pool.connection()
        cur = conn.cursor()
        try:
            yield cur
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cur.close()
            conn.close()

    def init_tables(self):
        """初始化所有表"""
        with self.cursor() as cur:
            for name, sql in ALL_TABLES:
                cur.execute(sql)

    def execute(self, sql: str, params: tuple = ()):
        with self.cursor() as cur:
            cur.execute(_convert_sql(sql), params)
            return cur.lastrowid

    def fetch_one(self, sql: str, params: tuple = ()) -> dict | None:
        with self.cursor() as cur:
            cur.execute(_convert_sql(sql), params)
            row = cur.fetchone()
            return _normalize_row(dict(row) if row else None)

    def fetch_all(self, sql: str, params: tuple = ()) -> list[dict]:
        with self.cursor() as cur:
            cur.execute(_convert_sql(sql), params)
            return [_normalize_row(dict(row)) for row in cur.fetchall()]


# 全局单例
db = MySQLClient()
