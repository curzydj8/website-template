"""app/pg.py — PostgreSQL 可选接入（阶段2）。

零依赖默认不变：本模块被 import 时不要求任何第三方包；只有真正调用
connect() 且未安装驱动时才明确报错，并给出安装命令，绝不静默回退到
SQLite 冒充 PostgreSQL（避免"以为在用 PG、其实写进本地文件"的假成功）。

驱动优先级：psycopg（v3）> psycopg2。连接串来自参数或环境变量
DATABASE_URL / PG_DSN，形如 postgresql://user:pass@host:5432/dbname。
"""
import os

INSTALL_HINT = "pip install 'psycopg[binary]'  # 或 pip install psycopg2-binary"


class PgDriverMissing(RuntimeError):
    """未安装 PostgreSQL 驱动时抛出，消息含可执行的安装命令。"""


class PgConfigError(RuntimeError):
    """未提供连接串时抛出。"""


def _load_driver():
    """返回 (模块名, 模块) 或 (None, None)。只做 import 探测，不连接。"""
    for name in ("psycopg", "psycopg2"):
        try:
            __import__(name)
        except ImportError:
            continue
        import importlib
        return name, importlib.import_module(name)
    return None, None


def driver_available():
    """True/False：本机是否装了任一 PG 驱动（不发起连接）。"""
    return _load_driver()[0] is not None


def driver_name():
    return _load_driver()[0]


def resolve_dsn(dsn=None):
    dsn = dsn or os.environ.get("DATABASE_URL") or os.environ.get("PG_DSN")
    if not dsn:
        raise PgConfigError(
            "未提供 PostgreSQL 连接串：传 connect(dsn) 或设置环境变量 "
            "DATABASE_URL=postgresql://user:pass@host:5432/dbname")
    if not dsn.startswith(("postgresql://", "postgres://")):
        raise PgConfigError(
            f"连接串应以 postgresql:// 开头，收到: {dsn.split('://')[0]}://…")
    return dsn


def connect(dsn=None, **kwargs):
    """建立 PostgreSQL 连接。无驱动 -> PgDriverMissing（明确报错）。

    返回的连接对象接口与 psycopg/psycopg2 一致（cursor/execute/commit）。
    调用方负责 close()。autocommit 默认 False，与 sqlite3 行为对齐。
    """
    dsn = resolve_dsn(dsn)
    name, mod = _load_driver()
    if mod is None:
        raise PgDriverMissing(
            "PostgreSQL 驱动未安装，无法连接（不会静默回退 SQLite）。"
            f"请先安装: {INSTALL_HINT}")
    return mod.connect(dsn, **kwargs)


def health(dsn=None):
    """探活：返回 dict，永不抛异常，便于 /api/health 汇总可选组件状态。"""
    try:
        conn = connect(dsn)
    except (PgDriverMissing, PgConfigError) as e:
        return {"ok": False, "backend": "postgresql", "driver": driver_name(),
                "error": str(e)}
    except Exception as e:  # 连接被拒/认证失败等真实错误，如实上报
        return {"ok": False, "backend": "postgresql", "driver": driver_name(),
                "error": f"{type(e).__name__}: {e}"}
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
        return {"ok": True, "backend": "postgresql", "driver": driver_name()}
    except Exception as e:
        return {"ok": False, "backend": "postgresql", "driver": driver_name(),
                "error": f"{type(e).__name__}: {e}"}
    finally:
        conn.close()
