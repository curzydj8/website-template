"""app/orm.py — 重 ORM 可选层（阶段2）：Model / Field / Query 链式查询。

零依赖默认：SQLite 走标准库 sqlite3；PostgreSQL 走 app.pg（可选驱动，
无驱动明确报错）。同一套 Model 定义可跑两种方言，差异只在占位符
（? / %s）、自增主键 DDL 与 INSERT 取 id 方式（lastrowid / RETURNING）。

用法:
    from app.orm import Database, Model, CharField, IntField, FloatField

    db = Database.sqlite("data/app.db")          # 或 Database.postgres(dsn)

    class Product(Model):
        table = "products"
        name = CharField(max_length=200)
        price = FloatField(default=0)
        stock = IntField(default=0, index=True)

    Product.bind(db); Product.create_table()
    p = Product(name="茶杯", price=39.0).save()
    Product.objects.filter(price__gte=10).order_by("-price").limit(5).all()
    Product.objects.filter(stock=0).update(stock=10)
"""
import json
import re
import sqlite3
import threading
from datetime import datetime, timezone

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _check_ident(name, what="标识符"):
    if not _IDENT.match(name or ""):
        raise ValueError(f"非法{what}: {name!r}（仅允许字母/数字/下划线且不以数字开头）")
    return name


# ------------------------------------------------------------------ Field
class Field:
    sql_type = {"sqlite": "TEXT", "postgres": "TEXT"}

    def __init__(self, primary_key=False, unique=False, null=True,
                 default=None, index=False):
        self.primary_key = primary_key
        self.unique = unique
        self.null = null
        self.default = default
        self.index = index
        self.name = None

    def ddl(self, dialect):
        parts = [f'"{self.name}"', self.sql_type[dialect]]
        if self.primary_key:
            parts.append("PRIMARY KEY")
            if dialect == "sqlite" and self.sql_type[dialect] == "INTEGER":
                parts.append("AUTOINCREMENT")
        elif not self.null:
            parts.append("NOT NULL")
        if self.unique and not self.primary_key:
            parts.append("UNIQUE")
        return " ".join(parts)

    def to_db(self, value, dialect=None):
        return value

    def from_db(self, value):
        return value

    def make_default(self):
        d = self.default
        return d() if callable(d) else d


class CharField(Field):
    def __init__(self, max_length=255, **kw):
        super().__init__(**kw)
        self.max_length = max_length
        self.sql_type = {"sqlite": f"VARCHAR({max_length})",
                         "postgres": f"VARCHAR({max_length})"}


class TextField(Field):
    sql_type = {"sqlite": "TEXT", "postgres": "TEXT"}


class IntField(Field):
    sql_type = {"sqlite": "INTEGER", "postgres": "INTEGER"}


class BigIntField(Field):
    sql_type = {"sqlite": "INTEGER", "postgres": "BIGINT"}


class FloatField(Field):
    sql_type = {"sqlite": "REAL", "postgres": "DOUBLE PRECISION"}


class BoolField(Field):
    sql_type = {"sqlite": "INTEGER", "postgres": "BOOLEAN"}

    def to_db(self, value, dialect=None):
        if value is None:
            return None
        # PG BOOLEAN 只收 bool，传 1/0 会 DatatypeMismatch（2026-12-26 真机联调实测）
        return bool(value) if dialect == "postgres" else (1 if value else 0)

    def from_db(self, value):
        return None if value is None else bool(value)


class DateTimeField(Field):
    """存 ISO8601 文本（两方言一致，避免驱动时区差异）；auto_now_add 建行时填。"""
    sql_type = {"sqlite": "TEXT", "postgres": "TEXT"}

    def __init__(self, auto_now_add=False, **kw):
        super().__init__(**kw)
        self.auto_now_add = auto_now_add

    def to_db(self, value, dialect=None):
        if isinstance(value, datetime):
            return value.isoformat()
        return value


class JSONField(Field):
    sql_type = {"sqlite": "TEXT", "postgres": "JSONB"}

    def to_db(self, value, dialect=None):
        if value is None or isinstance(value, str):
            return value
        return json.dumps(value, ensure_ascii=False)

    def from_db(self, value):
        if value is None or not isinstance(value, str):
            return value
        try:
            return json.loads(value)
        except ValueError:
            return value


# --------------------------------------------------------------- Database
class Database:
    """连接持有者。sqlite 每线程一条连接；postgres 单连接 + 锁（骨架级，
    生产高并发请换连接池，见 README 缺口说明）。"""

    def __init__(self, dialect, path=None, dsn=None):
        if dialect not in ("sqlite", "postgres"):
            raise ValueError(f"未知方言: {dialect!r}（sqlite / postgres）")
        self.dialect = dialect
        self.path = path
        self.dsn = dsn
        self._local = threading.local()
        self._pg_conn = None
        self._pg_lock = threading.Lock()

    @classmethod
    def sqlite(cls, path=":memory:"):
        return cls("sqlite", path=path)

    @classmethod
    def postgres(cls, dsn=None):
        return cls("postgres", dsn=dsn)

    @property
    def placeholder(self):
        return "?" if self.dialect == "sqlite" else "%s"

    def _conn(self):
        if self.dialect == "sqlite":
            conn = getattr(self._local, "conn", None)
            if conn is None:
                conn = sqlite3.connect(self.path, timeout=10)
                conn.row_factory = sqlite3.Row
                conn.execute("PRAGMA foreign_keys=ON")
                if self.path != ":memory:":
                    conn.execute("PRAGMA journal_mode=WAL")
                self._local.conn = conn
            return conn
        with self._pg_lock:
            if self._pg_conn is None:
                from app import pg  # 延迟导入：无驱动时在此明确报错
                self._pg_conn = pg.connect(self.dsn)
            return self._pg_conn

    def execute(self, sql, params=()):
        """执行并提交写操作；返回 cursor（sqlite）或 (cursor) 包装结果行。"""
        conn = self._conn()
        if self.dialect == "sqlite":
            cur = conn.execute(sql, list(params))
            conn.commit()
            return cur
        with self._pg_lock:
            cur = conn.cursor()
            cur.execute(sql, list(params))
            conn.commit()
            return cur

    def query(self, sql, params=()):
        """返回 list[dict]。"""
        conn = self._conn()
        if self.dialect == "sqlite":
            cur = conn.execute(sql, list(params))
            return [dict(r) for r in cur.fetchall()]
        with self._pg_lock:
            cur = conn.cursor()
            cur.execute(sql, list(params))
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]

    def insert(self, sql, params, pk_name="id"):
        """INSERT 并返回新主键。PG 用 RETURNING，调用方 SQL 已含该子句。"""
        if self.dialect == "sqlite":
            cur = self.execute(sql, params)
            return cur.lastrowid
        conn = self._conn()
        with self._pg_lock:
            cur = conn.cursor()
            cur.execute(sql, list(params))
            row = cur.fetchone()
            conn.commit()
            return row[0] if row else None

    def close(self):
        if self.dialect == "sqlite":
            conn = getattr(self._local, "conn", None)
            if conn is not None:
                conn.close()
                self._local.conn = None
        elif self._pg_conn is not None:
            self._pg_conn.close()
            self._pg_conn = None


# ------------------------------------------------------------------ Query
_LOOKUPS = {"exact": "=", "gt": ">", "gte": ">=", "lt": "<", "lte": "<=",
            "ne": "!=", "like": "LIKE", "in": "IN", "isnull": "IS NULL"}


class Query:
    """链式查询：filter/exclude/order_by/limit/offset -> all/first/count/
    exists/update/delete。sql() 可单独取 (SQL, params) 做方言核查。"""

    def __init__(self, model):
        self.model = model
        self._where = []      # (sql_fragment, [params])
        self._order = []
        self._limit = None
        self._offset = None

    # -- 构造 ----------------------------------------------------------
    def _ph(self):
        return self.model._db.placeholder

    def _condition(self, key, value, negate=False):
        field_name, _, lookup = key.partition("__")
        lookup = lookup or "exact"
        if field_name not in self.model._fields:
            raise ValueError(f"{self.model.__name__} 无字段 {field_name!r}")
        if lookup not in _LOOKUPS:
            raise ValueError(f"不支持的 lookup: {lookup!r}（{sorted(_LOOKUPS)}）")
        field = self.model._fields[field_name]
        col = f'"{field_name}"'
        if lookup == "isnull":
            frag = f"{col} IS {'NOT ' if not value else ''}NULL"
            return (f"NOT ({frag})" if negate else frag), []
        if lookup == "in":
            values = list(value)
            if not values:
                return ("1=1" if negate else "1=0"), []
            marks = ",".join([self._ph()] * len(values))
            frag = f"{col} {'NOT ' if negate else ''}IN ({marks})"
            return frag, [field.to_db(v, self.model._db.dialect) for v in values]
        if value is None and lookup == "exact":
            frag = f"{col} IS {'NOT ' if negate else ''}NULL"
            return frag, []
        op = _LOOKUPS[lookup]
        frag = f"{col} {op} {self._ph()}"
        if negate:
            frag = f"NOT ({frag})"
        return frag, [field.to_db(value, self.model._db.dialect)]

    def filter(self, **kw):
        for k, v in kw.items():
            self._where.append(self._condition(k, v))
        return self

    def exclude(self, **kw):
        for k, v in kw.items():
            self._where.append(self._condition(k, v, negate=True))
        return self

    def order_by(self, *names):
        for n in names:
            desc = n.startswith("-")
            name = n[1:] if desc else n
            if name not in self.model._fields:
                raise ValueError(f"{self.model.__name__} 无字段 {name!r}")
            self._order.append(f'"{name}" {"DESC" if desc else "ASC"}')
        return self

    def limit(self, n):
        self._limit = int(n)
        return self

    def offset(self, n):
        self._offset = int(n)
        return self

    # -- SQL ------------------------------------------------------------
    def _where_sql(self):
        if not self._where:
            return "", []
        frags = [f for f, _ in self._where]
        params = [p for _, ps in self._where for p in ps]
        return " WHERE " + " AND ".join(frags), params

    def sql(self):
        cols = ",".join(f'"{n}"' for n in self.model._fields)
        where, params = self._where_sql()
        sql = f'SELECT {cols} FROM "{self.model.table}"{where}'
        if self._order:
            sql += " ORDER BY " + ",".join(self._order)
        if self._limit is not None:
            sql += f" LIMIT {self._limit}"
        if self._offset is not None:
            sql += f" OFFSET {self._offset}"
        return sql, params

    # -- 执行 ------------------------------------------------------------
    def all(self):
        sql, params = self.sql()
        rows = self.model._db.query(sql, params)
        return [self.model._from_row(r) for r in rows]

    def first(self):
        rows = self.limit(1).all() if self._limit is None else self.all()
        return rows[0] if rows else None

    def get(self, **kw):
        if kw:
            self.filter(**kw)
        rows = self.limit(2).all()
        if not rows:
            raise LookupError(f"{self.model.__name__} 无匹配记录")
        if len(rows) > 1:
            raise LookupError(f"{self.model.__name__} 匹配多条记录，get 要求唯一")
        return rows[0]

    def count(self):
        where, params = self._where_sql()
        rows = self.model._db.query(
            f'SELECT COUNT(*) AS n FROM "{self.model.table}"{where}', params)
        return int(rows[0]["n"])

    def exists(self):
        return self.count() > 0

    def update(self, **kw):
        if not kw:
            raise ValueError("update 至少给一个字段")
        sets, params = [], []
        for k, v in kw.items():
            if k not in self.model._fields:
                raise ValueError(f"{self.model.__name__} 无字段 {k!r}")
            sets.append(f'"{k}"={self._ph()}')
            params.append(self.model._fields[k].to_db(v, self.model._db.dialect))
        where, wparams = self._where_sql()
        cur = self.model._db.execute(
            f'UPDATE "{self.model.table}" SET {",".join(sets)}{where}',
            params + wparams)
        return cur.rowcount

    def delete(self):
        where, params = self._where_sql()
        cur = self.model._db.execute(
            f'DELETE FROM "{self.model.table}"{where}', params)
        return cur.rowcount

    def __iter__(self):
        return iter(self.all())

    def __len__(self):
        return self.count()


class Manager:
    """Model.objects 入口；每次访问新建 Query，链式互不污染。"""

    def __init__(self, model):
        self.model = model

    def _q(self):
        if self.model._db is None:
            raise RuntimeError(
                f"{self.model.__name__} 未绑定数据库：先 {self.model.__name__}.bind(db)")
        return Query(self.model)

    def filter(self, **kw):
        return self._q().filter(**kw)

    def exclude(self, **kw):
        return self._q().exclude(**kw)

    def order_by(self, *names):
        return self._q().order_by(*names)

    def all(self):
        return self._q().all()

    def get(self, **kw):
        return self._q().get(**kw)

    def count(self):
        return self._q().count()

    def create(self, **kw):
        return self.model(**kw).save()

    def get_or_create(self, defaults=None, **kw):
        q = self._q().filter(**kw)
        obj = q.first()
        if obj is not None:
            return obj, False
        merged = dict(kw)
        merged.update(defaults or {})
        return self.create(**merged), True


# ------------------------------------------------------------------ Model
class ModelMeta(type):
    def __new__(mcs, name, bases, ns):
        cls = super().__new__(mcs, name, bases, ns)
        fields = {}
        for base in bases:
            fields.update(getattr(base, "_fields", {}))
        for key, val in ns.items():
            if isinstance(val, Field):
                _check_ident(key, "字段名")
                val.name = key
                fields[key] = val
        if name != "Model" and not any(f.primary_key for f in fields.values()):
            pk = IntField(primary_key=True)
            if cls.__dict__.get("_db") is not None:
                pass
            pk.name = "id"
            fields = {"id": pk, **fields}
        cls._fields = fields
        cls._pk = next((n for n, f in fields.items() if f.primary_key), None)
        if not hasattr(cls, "table") or cls.table is None:
            cls.table = re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower() + "s"
        _check_ident(cls.table, "表名")
        cls.objects = Manager(cls)
        return cls


class Model(metaclass=ModelMeta):
    table = None
    _db = None

    def __init__(self, **kw):
        unknown = set(kw) - set(self._fields)
        if unknown:
            raise ValueError(f"{type(self).__name__} 未知字段: {sorted(unknown)}")
        for name, field in self._fields.items():
            if name in kw:
                setattr(self, name, kw[name])
            elif isinstance(field, DateTimeField) and field.auto_now_add:
                setattr(self, name, datetime.now(timezone.utc).isoformat())
            else:
                setattr(self, name, field.make_default())

    # -- 绑定与建表 ------------------------------------------------------
    @classmethod
    def bind(cls, db):
        cls._db = db
        # PG 自增主键用 SERIAL；已建的 IntField 主键在此按方言调整 DDL 类型
        if cls._pk and db.dialect == "postgres":
            pk_field = cls._fields[cls._pk]
            if isinstance(pk_field, IntField):
                pk_field.sql_type = {"sqlite": "INTEGER",
                                     "postgres": "SERIAL"}
        return cls

    @classmethod
    def create_table(cls, if_not_exists=True):
        if cls._db is None:
            raise RuntimeError(f"{cls.__name__} 未绑定数据库：先 bind(db)")
        dialect = cls._db.dialect
        cols = ", ".join(f.ddl(dialect) for f in cls._fields.values())
        ine = "IF NOT EXISTS " if if_not_exists else ""
        cls._db.execute(f'CREATE TABLE {ine}"{cls.table}" ({cols})')
        for name, field in cls._fields.items():
            if field.index and not field.primary_key:
                cls._db.execute(
                    f'CREATE INDEX IF NOT EXISTS "idx_{cls.table}_{name}" '
                    f'ON "{cls.table}" ("{name}")')
        return cls

    @classmethod
    def _from_row(cls, row):
        obj = cls.__new__(cls)
        for name, field in cls._fields.items():
            setattr(obj, name, field.from_db(row.get(name)))
        return obj

    # -- 实例操作 ---------------------------------------------------------
    def save(self):
        if self._db is None:
            raise RuntimeError(f"{type(self).__name__} 未绑定数据库：先 bind(db)")
        pk = self._pk
        if pk and getattr(self, pk) is not None:
            sets, params = [], []
            for name, field in self._fields.items():
                if name == pk:
                    continue
                sets.append(f'"{name}"={self._db.placeholder}')
                params.append(field.to_db(getattr(self, name), self._db.dialect))
            params.append(getattr(self, pk))
            self._db.execute(
                f'UPDATE "{self.table}" SET {",".join(sets)} '
                f'WHERE "{pk}"={self._db.placeholder}', params)
            return self
        names = [n for n in self._fields
                 if not (n == pk and getattr(self, n) is None)]
        cols = ",".join(f'"{n}"' for n in names)
        marks = ",".join([self._db.placeholder] * len(names))
        params = [self._fields[n].to_db(getattr(self, n), self._db.dialect) for n in names]
        sql = f'INSERT INTO "{self.table}" ({cols}) VALUES ({marks})'
        if self._db.dialect == "postgres" and pk:
            sql += f' RETURNING "{pk}"'
        new_id = self._db.insert(sql, params, pk_name=pk or "id")
        if pk:
            setattr(self, pk, new_id)
        return self

    def delete(self):
        if self._pk is None or getattr(self, self._pk) is None:
            raise ValueError("未保存的实例不能 delete")
        cur = self._db.execute(
            f'DELETE FROM "{self.table}" WHERE "{self._pk}"={self._db.placeholder}',
            [getattr(self, self._pk)])
        return cur.rowcount

    def to_dict(self):
        return {name: getattr(self, name) for name in self._fields}

    def __repr__(self):
        inner = ", ".join(f"{n}={getattr(self, n)!r}" for n in self._fields)
        return f"<{type(self).__name__} {inner}>"
