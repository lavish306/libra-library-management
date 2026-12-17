"""Bounded, per-process request limits in addition to persistent login throttling."""

from collections import OrderedDict, deque
from threading import Lock
from time import monotonic

from flask import abort, request


class RequestLimits:
    def __init__(self):
        self.lock = Lock()
        self.buckets = OrderedDict()

    def check(self, action, demo):
        if action in {"signup", "create-library"}:
            name, limit = action, 5
        elif action in {"login", "setup", "password", "issue-code", "invite", "backup-code", "recover"}:
            name, limit = "credentials", 15
        elif action == "select-library":
            name, limit = "select", 30
        elif action == "reset":
            name, limit = "reset", 3
        elif request.files:
            name, limit = "upload", 20
        else:
            name, limit = "write", 120

        # Do not trust client-provided forwarding headers.
        key = (request.remote_addr, demo, name)
        with self.lock:
            now = monotonic()
            events = self.buckets.setdefault(key, deque())
            self.buckets.move_to_end(key)
            if len(self.buckets) > 4096:
                self.buckets.popitem(last=False)
            while events and events[0] <= now - 60:
                events.popleft()
            if len(events) >= limit:
                abort(429)
            events.append(now)
