"""app/cache.py — Redis 可选缓存，内存回退（阶段2）。

零依赖默认：未设 REDIS_URL 或未装 redis-py 时自动用进程内 MemoryCache
（TTL + 容量上限 + 线程锁），接口与 Redis 版一致，业务代码无感。
设了 REDIS_URL 且装了 redis-py 才走 Redis；Redis 连不上时回退内存并在
status() 里如实标注 backend 与原因，不假装已连上 Redis。

用法:
    from app.cache import get_cache
    cache = get_cache()                 # 单例，按环境决定后端
    cache.set("k", {"a": 1}, ttl=60)
    cache.get("k")                      # -> {"a": 1} 或 None
    cache.get_or_set("k2", lambda: expensive(), ttl=300)
"""
import json
import os
import threading
import time


class MemoryCache:
    """进程内缓存：TTL 过期 + 超容量淘汰最旧写入项。值经 JSON 往返，
    与 Redis 版语义一致（只存可 JSON 序列化的数据，避免两边行为漂移）。"""
    backend = "memory"

    def __init__(self, max_items=1000, default_ttl=300):
        self.max_items = max_items
        self.default_ttl = default_ttl
        self._store = {}          # key -> (expires_at, json_text)；dict 保序
        self._lock = threading.Lock()
        self.fallback_reason = None

    def _expired(self, exp):
        return exp is not None and time.time() >= exp

    def get(self, key, default=None):
        with self._lock:
            item = self._store.get(key)
            if item is None:
                return default
            exp, text = item
            if self._expired(exp):
                del self._store[key]
                return default
            return json.loads(text)

    def set(self, key, value, ttl=None):
        ttl = self.default_ttl if ttl is None else ttl
        exp = None if ttl is None or ttl <= 0 else time.time() + ttl
        with self._lock:
            self._store.pop(key, None)
            self._store[key] = (exp, json.dumps(value, ensure_ascii=False))
            while len(self._store) > self.max_items:
                self._store.pop(next(iter(self._store)))  # 淘汰最旧
        return True

    def delete(self, *keys):
        n = 0
        with self._lock:
            for k in keys:
                n += self._store.pop(k, None) is not None
        return n

    def incr(self, key, amount=1, ttl=None):
        with self._lock:
            item = self._store.get(key)
            cur = 0
            exp = None
            if item is not None and not self._expired(item[0]):
                cur = json.loads(item[1])
                exp = item[0]
            cur += amount
            if exp is None:
                t = self.default_ttl if ttl is None else ttl
                exp = None if t is None or t <= 0 else time.time() + t
            self._store[key] = (exp, json.dumps(cur))
            return cur

    def clear(self):
        with self._lock:
            self._store.clear()

    def get_or_set(self, key, factory, ttl=None):
        val = self.get(key)
        if val is None:
            val = factory()
            self.set(key, val, ttl=ttl)
        return val

    def status(self):
        with self._lock:
            alive = sum(1 for exp, _ in self._store.values()
                        if not self._expired(exp))
        return {"backend": self.backend, "ok": True, "items": alive,
                "fallback_reason": self.fallback_reason}


class RedisCache:
    """redis-py 薄封装，接口与 MemoryCache 一致。仅在驱动与服务都可用时构造。"""
    backend = "redis"

    def __init__(self, url, default_ttl=300):
        import redis  # 可选依赖，缺失时由 get_cache 回退，不在此处吞错
        self.default_ttl = default_ttl
        self._r = redis.Redis.from_url(url, socket_connect_timeout=2,
                                       socket_timeout=2, decode_responses=True)
        self._r.ping()  # 连不上直接抛，交给 get_cache 回退并标注原因
        self.fallback_reason = None

    def get(self, key, default=None):
        text = self._r.get(key)
        return default if text is None else json.loads(text)

    def set(self, key, value, ttl=None):
        ttl = self.default_ttl if ttl is None else ttl
        text = json.dumps(value, ensure_ascii=False)
        if ttl and ttl > 0:
            self._r.set(key, text, ex=int(ttl))
        else:
            self._r.set(key, text)
        return True

    def delete(self, *keys):
        return self._r.delete(*keys) if keys else 0

    def incr(self, key, amount=1, ttl=None):
        val = self._r.incrby(key, amount)
        if val == amount:  # 新键才设过期，避免每次 incr 刷新 TTL
            t = self.default_ttl if ttl is None else ttl
            if t and t > 0:
                self._r.expire(key, int(t))
        return val

    def clear(self):
        self._r.flushdb()

    def get_or_set(self, key, factory, ttl=None):
        val = self.get(key)
        if val is None:
            val = factory()
            self.set(key, val, ttl=ttl)
        return val

    def status(self):
        try:
            self._r.ping()
            return {"backend": self.backend, "ok": True,
                    "fallback_reason": None}
        except Exception as e:
            return {"backend": self.backend, "ok": False,
                    "error": f"{type(e).__name__}: {e}"}


_singleton = None
_singleton_lock = threading.Lock()


def get_cache(redis_url=None, force_new=False):
    """按环境选后端并缓存单例。REDIS_URL 未设/驱动缺失/连接失败 -> 内存回退，
    回退原因写入 status()['fallback_reason']，可观测、不假装。"""
    global _singleton
    with _singleton_lock:
        if _singleton is not None and not force_new:
            return _singleton
        url = redis_url if redis_url is not None else os.environ.get("REDIS_URL")
        cache = None
        reason = None
        if url:
            try:
                cache = RedisCache(url)
            except ImportError:
                reason = "REDIS_URL 已设但未安装 redis-py（pip install redis），回退内存缓存"
            except Exception as e:
                reason = f"Redis 连接失败（{type(e).__name__}: {e}），回退内存缓存"
        else:
            reason = "未设置 REDIS_URL，使用内存缓存（零依赖默认）"
        if cache is None:
            cache = MemoryCache()
            cache.fallback_reason = reason
        _singleton = cache
        return cache
