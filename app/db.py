"""Oracle access layer.

* One connection pool per app (python-oracledb Thin mode).
* One pooled connection per request, stored on flask.g and released at teardown.
* Every connection is tagged with the logged-in user's email via
  connection.client_identifier, which the STATUS_AUDIT trigger records.
* All SQL uses bind variables - never string formatting of user input.
"""
from functools import wraps
from math import ceil

import oracledb
from flask import current_app, g, session

from .errors import AppError, is_connection_error, translate_db_error


def get_pool() -> oracledb.ConnectionPool:
    pool = current_app.extensions.get("oracle_pool")
    if pool is None:
        cfg = current_app.config
        pool = oracledb.create_pool(
            user=cfg["ORACLE_USER"],
            password=cfg["ORACLE_PASSWORD"],
            dsn=cfg["ORACLE_DSN"],
            min=cfg["DB_POOL_MIN"],
            max=cfg["DB_POOL_MAX"],
            increment=1,
            getmode=oracledb.POOL_GETMODE_TIMEDWAIT,
            wait_timeout=5000,
        )
        current_app.extensions["oracle_pool"] = pool
    return pool


def get_db() -> oracledb.Connection:
    if "db_conn" not in g:
        conn = get_pool().acquire()
        conn.client_identifier = session.get("email") or "anonymous"
        conn.module = "FieldFlow"
        g.db_conn = conn
    return g.db_conn


def close_db(_exc=None) -> None:
    conn = g.pop("db_conn", None)
    if conn is not None:
        try:
            conn.rollback()  # discard anything a failed request left uncommitted
        finally:
            conn.close()     # returns the connection to the pool


def init_app(app) -> None:
    app.teardown_appcontext(close_db)


# ---------------------------------------------------------------- queries
def _dict_rows(cursor) -> None:
    columns = [d[0].lower() for d in cursor.description]
    cursor.rowfactory = lambda *values: dict(zip(columns, values))


def query_all(sql: str, params: dict | None = None) -> list[dict]:
    with get_db().cursor() as cur:
        cur.execute(sql, params or {})
        _dict_rows(cur)
        return cur.fetchall()


def query_one(sql: str, params: dict | None = None) -> dict | None:
    with get_db().cursor() as cur:
        cur.execute(sql, params or {})
        _dict_rows(cur)
        return cur.fetchone()


def query_value(sql: str, params: dict | None = None):
    with get_db().cursor() as cur:
        cur.execute(sql, params or {})
        row = cur.fetchone()
        return row[0] if row else None


def execute(sql: str, params: dict | None = None) -> int:
    with get_db().cursor() as cur:
        cur.execute(sql, params or {})
        return cur.rowcount


def insert_returning_id(sql: str, params: dict) -> int:
    """Run an INSERT ... RETURNING <pk> INTO :new_id and return the new key."""
    with get_db().cursor() as cur:
        new_id = cur.var(oracledb.NUMBER)
        cur.execute(sql, {**params, "new_id": new_id})
        return int(new_id.getvalue()[0])


def call_procedure(name: str, args: list, out_types: tuple = ()) -> list:
    """Call a stored procedure. OUT parameters are appended after `args`
    (one per entry in out_types) and their values are returned."""
    with get_db().cursor() as cur:
        out_vars = [cur.var(t) for t in out_types]
        cur.callproc(name, list(args) + out_vars)
        return [v.getvalue() for v in out_vars]


def call_with_dbms_output(name: str, args: list) -> list[str]:
    """Call a procedure that writes to DBMS_OUTPUT and return the lines."""
    with get_db().cursor() as cur:
        cur.callproc("dbms_output.enable", [None])
        cur.callproc(name, args)
        line_var = cur.var(str)
        status_var = cur.var(int)
        lines = []
        while True:
            cur.callproc("dbms_output.get_line", (line_var, status_var))
            if status_var.getvalue() != 0:
                break
            lines.append(line_var.getvalue() or "")
        cur.callproc("dbms_output.disable")
        return lines


# ----------------------------------------------------------- transactions
def commit() -> None:
    get_db().commit()


def rollback() -> None:
    if "db_conn" in g:
        g.db_conn.rollback()


def transactional(fn):
    """Run a service function as one transaction: commit on success,
    roll back on any error, and convert Oracle errors to AppError."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            result = fn(*args, **kwargs)
            commit()
            return result
        except AppError:
            rollback()
            raise
        except oracledb.DatabaseError as exc:
            rollback()
            if is_connection_error(exc):
                raise
            current_app.logger.info("Database rejected change in %s: %s", fn.__name__, exc)
            raise AppError(translate_db_error(exc)) from exc

    return wrapper


# ------------------------------------------------------------- pagination
class Page:
    def __init__(self, items, page, per_page, total):
        self.items = items
        self.page = page
        self.per_page = per_page
        self.total = total

    @property
    def pages(self) -> int:
        return max(1, ceil(self.total / self.per_page)) if self.per_page else 1

    @property
    def has_prev(self) -> bool:
        return self.page > 1

    @property
    def has_next(self) -> bool:
        return self.page < self.pages

    @property
    def first_item(self) -> int:
        return 0 if self.total == 0 else (self.page - 1) * self.per_page + 1

    @property
    def last_item(self) -> int:
        return min(self.page * self.per_page, self.total)


def paginate(sql: str, params: dict, page: int, per_page: int | None = None) -> Page:
    """`sql` must include its ORDER BY clause."""
    per_page = per_page or current_app.config["PAGE_SIZE"]
    page = max(1, page)
    total = query_value(f"SELECT COUNT(*) FROM ({sql})", params) or 0
    pages = max(1, ceil(total / per_page))
    page = min(page, pages)
    items = query_all(
        f"{sql} OFFSET :p_offset ROWS FETCH NEXT :p_limit ROWS ONLY",
        {**params, "p_offset": (page - 1) * per_page, "p_limit": per_page},
    )
    return Page(items, page, per_page, total)
