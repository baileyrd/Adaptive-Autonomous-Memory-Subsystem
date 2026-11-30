"""Portable ledger snapshot digest for deterministic offline replays."""

import sqlite3
from contextlib import closing
from hashlib import sha256


def database_digest(path):
    with closing(sqlite3.connect(path)) as db:
        return sha256("\n".join(db.iterdump()).encode()).hexdigest()
