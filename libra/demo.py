"""Short-lived, browser-specific copies of the synthetic library."""

import secrets
from dataclasses import dataclass
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from threading import Lock
from time import monotonic

from flask import abort, g, request, session
from sqlalchemy.engine import Engine

from .db import connect


@dataclass
class Workspace:
    folder: TemporaryDirectory
    engine: Engine
    touched: float
    users: int = 0
    discarded: bool = False


class DemoPool:
    def __init__(self, root, capacity=64, lifetime=1800):
        self.root = root
        self.capacity = capacity
        self.lifetime = lifetime
        self.lock = Lock()
        self.items = {}

    def remove(self, key):
        item = self.items.pop(key)
        item.engine.dispose()
        item.folder.cleanup()

    def acquire(self, seed, action):
        with self.lock:
            now = monotonic()
            for key, item in list(self.items.items()):
                if not item.users and now - item.touched >= self.lifetime:
                    self.remove(key)
            key = session.get("workspace")
            if (key in self.items and self.items[key].discarded) or (
                key not in self.items and session.get("edited")
            ):
                if request.method == "POST":
                    abort(400)
                session.clear()
                session["csrf"] = secrets.token_urlsafe()
                key = None
            if not key:
                key = session["workspace"] = secrets.token_urlsafe(24)
            if key not in self.items:
                # A visitor who only browses never consumes a writable slot.
                if request.method != "POST" or action in {"role", "reset", "switch"}:
                    return seed
                if len(self.items) >= self.capacity:
                    abort(429)
                folder = TemporaryDirectory(dir=self.root)
                copyfile(self.root / "demo.sqlite", Path(folder.name) / "demo.sqlite")
                engine = connect(folder.name, "demo", pooled=False)
                self.items[key] = Workspace(folder, engine, now)
            if not session.get("edited"):
                session["edited"] = True
            item = self.items[key]
            item.users += 1
            g.workspace_key = key
            return item.engine

    def release(self, error):
        key = g.pop("workspace_key", None)
        if key:
            with self.lock:
                item = self.items[key]
                item.users -= 1
                item.touched = monotonic()
                if session.get("workspace") != key:
                    item.discarded = True
                if not item.users and item.discarded:
                    self.remove(key)

    def close(self):
        with self.lock:
            for key in list(self.items):
                self.remove(key)
