import threading
import time


class MockRedis:
    def __init__(self, **kwargs):
        self._store: dict = {}           # key → value
        self._expiry: dict = {}          # key → expire_at (unix time)
        self._lists: dict = {}           # key → list of values
        self._lock = threading.Lock()

    # ── Internal helpers ─────────────────────────────────────
    def _is_expired(self, key: str) -> bool:
        exp = self._expiry.get(key)
        return exp is not None and time.time() > exp

    def _cleanup(self, key: str):

        if self._is_expired(key):
            self._store.pop(key, None)
            self._expiry.pop(key, None)

    # ── Redis commands ───────────────────────────────────────
    def ping(self):
        return True

    def set(self, key: str, value, nx: bool = False, ex: int = None) -> bool:
        with self._lock:
            self._cleanup(key)
            if nx and key in self._store:
                return None   # Redis SET NX returns None if key exists
            self._store[key] = str(value)
            if ex:
                self._expiry[key] = time.time() + ex
            return True

    def get(self, key: str):
        with self._lock:
            self._cleanup(key)
            return self._store.get(key)

    def decr(self, key: str) -> int:
        with self._lock:
            self._cleanup(key)
            val = int(self._store.get(key, 0)) - 1
            self._store[key] = str(val)
            return val

    def delete(self, *keys: str):
        with self._lock:
            for key in keys:
                self._store.pop(key, None)
                self._expiry.pop(key, None)
                self._lists.pop(key, None)
        return len(keys)

    def rpush(self, key: str, *values) -> int:
        with self._lock:
            if key not in self._lists:
                self._lists[key] = []
            self._lists[key].extend(str(v) for v in values)
            return len(self._lists[key])

    def lrange(self, key: str, start: int, end: int) -> list:
        with self._lock:
            lst = self._lists.get(key, [])
            if end == -1:
                return lst[start:]
            return lst[start:end + 1]

    def eval(self, script: str, numkeys: int, *args) -> int:
        """
        Lua GET+DEL atomik:
        if GET(key) == owner → DEL(key) → return 1 else 0
        """
        key, owner = args[0], args[1]
        with self._lock:
            self._cleanup(key)
            if self._store.get(key) == owner:
                self._store.pop(key, None)
                self._expiry.pop(key, None)
                return 1
            return 0

    class ConnectionError(Exception):
        pass


# ── Patch redis module ───────────────────────────────────────
import sys

class _FakeRedisModule:
    Redis = MockRedis
    ConnectionError = MockRedis.ConnectionError

sys.modules.setdefault("redis", _FakeRedisModule())
