"""Persistent, process-safe reservations for a shared inference budget.

This is a local control, not a change to provider account settings. A reservation
must conservatively bound the request at enforced provider price ceilings. An
unknown charge blocks all later reservations until manually reconciled.
"""

from __future__ import annotations

import math
import sqlite3
import uuid
from pathlib import Path


class BudgetError(RuntimeError):
    pass


class BudgetLedger:
    def __init__(self, path: str | Path, limit_usd: float):
        if not math.isfinite(limit_usd) or limit_usd <= 0:
            raise ValueError("budget must be finite and positive")
        self.path = Path(path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.limit_usd = limit_usd
        with self._connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS budget (id INTEGER PRIMARY KEY, cap REAL NOT NULL)")
            db.execute("INSERT OR IGNORE INTO budget VALUES (1, ?)", (limit_usd,))
            if db.execute("SELECT cap FROM budget WHERE id=1").fetchone()[0] != limit_usd:
                raise BudgetError("existing ledger has a different cap; do not reset it")
            db.execute("""CREATE TABLE IF NOT EXISTS charges (
                id TEXT PRIMARY KEY, model TEXT NOT NULL, reserved REAL NOT NULL,
                actual REAL, status TEXT NOT NULL)""")

    def _connect(self):
        return sqlite3.connect(self.path, timeout=30)

    def reserve(self, amount: float, model: str) -> str:
        if not math.isfinite(amount) or amount <= 0:
            raise ValueError("reservation must be finite and positive")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM charges WHERE status='unknown'").fetchone():
                raise BudgetError("unknown prior charge: reconcile ledger before any new calls")
            total = db.execute("SELECT COALESCE(SUM(COALESCE(actual,reserved)),0) FROM charges").fetchone()[0]
            if total + amount > self.limit_usd:
                raise BudgetError("shared budget cannot cover the next conservative reservation")
            token = uuid.uuid4().hex
            db.execute("INSERT INTO charges VALUES (?,?,?,NULL,'pending')", (token, model, amount))
        return token

    def settle(self, token: str, actual: float | None) -> None:
        known = isinstance(actual, (int, float)) and not isinstance(actual, bool) and math.isfinite(actual) and actual >= 0
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT reserved,status FROM charges WHERE id=?", (token,)).fetchone()
            if row is None or row[1] != "pending":
                raise BudgetError("reservation missing or already settled")
            exceeded = known and actual > row[0]
            db.execute(
                "UPDATE charges SET actual=?,status=? WHERE id=?",
                (actual if known else None, "settled" if known and not exceeded else "unknown", token),
            )
        if exceeded:
            raise BudgetError("provider charge exceeded reservation; all later calls blocked")

    def snapshot(self) -> dict:
        with self._connect() as db:
            rows = db.execute("SELECT status,COUNT(*),SUM(COALESCE(actual,reserved)) FROM charges GROUP BY status").fetchall()
        return {"limit_usd": self.limit_usd, "charges": {s: {"count": n, "debit_usd": c} for s, n, c in rows}}

    def charge_unknown_at_ceiling(self, token: str) -> None:
        """Keep the entire reserved upper bound; never refund an ambiguous call.

        Explicit operator action only. This is not confirmation of a provider
        invoice, and must not be used to retry a restricted/failed route.
        """
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT status FROM charges WHERE id=?", (token,)).fetchone()
            if row is None or row[0] != "unknown":
                raise BudgetError("only an unknown reservation can be charged at its ceiling")
            db.execute("UPDATE charges SET actual=MAX(COALESCE(actual,0),reserved),status='charged_ceiling' WHERE id=?", (token,))
