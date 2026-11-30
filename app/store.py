"""Thread-safe and process-safe JSON store with first-start seeding."""

from __future__ import annotations

import copy
import json
import os
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

from app.config import Settings, get_settings

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows uses msvcrt
    fcntl = None  # type: ignore[assignment]

try:
    import msvcrt
except ImportError:  # pragma: no cover - POSIX uses fcntl
    msvcrt = None  # type: ignore[assignment]


DEFAULT_COLLECTIONS: dict[str, Any] = {
    "customers": [],
    "price_list": [],
    "orders": [],
    "ledger": [],
    "reminders": [],
    "notifications": [],
    "message_queue": [],
    "samples": [],
    "settings": {
        "shop_name": "Apni Kirana Dukaan",
        "language": "hi",
        "always_speak": False,
        "auto_pause": False,
        "daily_cap": 10,
        "quiet_hours_start": 9,
        "quiet_hours_end": 20,
        "cooldown_days": 3,
        "default_reschedule_days": 7,
    },
}


class JsonStore:
    """File-locked JSON persistence backed by one JSON file per collection."""

    def __init__(self, data_dir: Path, seed_dir: Path | None = None) -> None:
        self.data_dir = Path(data_dir)
        self.seed_dir = Path(seed_dir) if seed_dir is not None else None
        self._thread_locks: dict[str, threading.Lock] = {}
        self._meta_lock = threading.Lock()
        self._initialized = False

    def _get_thread_lock(self, collection: str) -> threading.Lock:
        with self._meta_lock:
            lock = self._thread_locks.get(collection)
            if lock is None:
                lock = threading.Lock()
                self._thread_locks[collection] = lock
            return lock

    def _validate_collection(self, collection: str) -> None:
        if collection not in DEFAULT_COLLECTIONS:
            raise KeyError(f"Unknown collection: {collection}")

    def _data_path(self, collection: str) -> Path:
        return self.data_dir / f"{collection}.json"

    def _lock_path(self, collection: str) -> Path:
        return self.data_dir / f".{collection}.lock"

    @contextmanager
    def _locked(self, collection: str) -> Iterator[None]:
        self._validate_collection(collection)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        tlock = self._get_thread_lock(collection)
        lock_file = self._lock_path(collection)
        with tlock:
            with open(lock_file, "a+b") as fh:
                fh.seek(0, os.SEEK_END)
                if fh.tell() == 0:
                    fh.write(b"0")
                    fh.flush()
                if fcntl is not None:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
                elif msvcrt is not None:
                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
                try:
                    yield
                finally:
                    if fcntl is not None:
                        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                    elif msvcrt is not None:
                        fh.seek(0)
                        try:
                            msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                        except OSError:
                            pass

    def _default_for(self, collection: str) -> Any:
        return copy.deepcopy(DEFAULT_COLLECTIONS[collection])

    def _load_seed(self, collection: str) -> Any:
        if self.seed_dir is None:
            return self._default_for(collection)
        seed_path = self.seed_dir / f"{collection}.json"
        if not seed_path.is_file():
            return self._default_for(collection)
        try:
            raw = seed_path.read_text(encoding="utf-8").strip()
            if not raw:
                return self._default_for(collection)
            return json.loads(raw)
        except (OSError, json.JSONDecodeError):
            return self._default_for(collection)

    def _write_unlocked(self, collection: str, data: Any) -> None:
        target = self._data_path(collection)
        tmp_path = self.data_dir / f".{collection}.{os.getpid()}.{threading.get_ident()}.tmp"
        payload = json.dumps(data, ensure_ascii=False, indent=2)
        tmp_path.write_text(payload, encoding="utf-8")
        os.replace(tmp_path, target)

    def _read_unlocked(self, collection: str) -> Any:
        target = self._data_path(collection)
        if not target.is_file():
            data = self._load_seed(collection)
            self._write_unlocked(collection, data)
            return copy.deepcopy(data)
        try:
            raw = target.read_text(encoding="utf-8").strip()
            if not raw:
                return self._default_for(collection)
            return json.loads(raw)
        except (OSError, json.JSONDecodeError):
            return self._default_for(collection)

    def ensure_initialized(self) -> None:
        """Create data_dir and seed any missing collection files once."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        for collection in DEFAULT_COLLECTIONS:
            with self._locked(collection):
                target = self._data_path(collection)
                if not target.is_file():
                    self._write_unlocked(collection, self._load_seed(collection))
        self._initialized = True

    def read(self, collection: str) -> Any:
        """Return a deep copy of the collection's JSON data."""
        if not self._initialized:
            self.ensure_initialized()
        with self._locked(collection):
            return self._read_unlocked(collection)

    def write(self, collection: str, data: Any) -> None:
        """Atomically overwrite the collection's JSON file."""
        if not self._initialized:
            self.ensure_initialized()
        with self._locked(collection):
            self._write_unlocked(collection, data)

    def update(self, collection: str, mutator: Callable[[Any], Any]) -> Any:
        """Run an atomic read-modify-write cycle under the collection lock."""
        if not self._initialized:
            self.ensure_initialized()
        with self._locked(collection):
            current = self._read_unlocked(collection)
            updated = mutator(current)
            self._write_unlocked(collection, updated)
            return copy.deepcopy(updated)

    def reset_from_seed(self) -> None:
        """Reset all collections from seed files (or empty defaults)."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        for collection in DEFAULT_COLLECTIONS:
            with self._locked(collection):
                self._write_unlocked(collection, self._load_seed(collection))
        self._initialized = True


_STORE_LOCK = threading.Lock()
_CACHED_STORE: JsonStore | None = None
_CACHED_KEY: tuple[str, str] | None = None


def get_store(settings: Settings | None = None) -> JsonStore:
    """Return a singleton JsonStore for the active data_dir and seed_dir."""
    global _CACHED_STORE, _CACHED_KEY
    active = settings or get_settings()
    key = (str(active.data_dir.resolve()), str(active.seed_dir.resolve()))
    with _STORE_LOCK:
        if _CACHED_STORE is None or _CACHED_KEY != key:
            _CACHED_STORE = JsonStore(data_dir=active.data_dir, seed_dir=active.seed_dir)
            _CACHED_KEY = key
        _CACHED_STORE.ensure_initialized()
        return _CACHED_STORE
