"""Persistent monthly budget for paid OpenRouter requests."""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from decimal import Decimal, ROUND_CEILING
from pathlib import Path


NANODOLLARS_PER_DOLLAR = 1_000_000_000
MONTHLY_LIMIT = 10 * NANODOLLARS_PER_DOLLAR


class BudgetExceeded(RuntimeError):
    pass


def nanodollars(cost: Decimal) -> int:
    return int((cost * NANODOLLARS_PER_DOLLAR).to_integral_value(rounding=ROUND_CEILING))


class MonthlyBudget:
    def __init__(self, path: Path):
        if str(path) == ":memory:":
            raise ValueError("The budget requires a persistent database")
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS calls (
                    id INTEGER PRIMARY KEY,
                    month TEXT NOT NULL,
                    model TEXT NOT NULL,
                    reserved INTEGER NOT NULL,
                    actual INTEGER
                )
            """)

    def reserve(self, model: str, amount: int) -> int:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            month = datetime.now(UTC).strftime("%Y-%m")
            used, pending = self._totals(db, month)
            if used + pending >= MONTHLY_LIMIT or used + pending + amount > MONTHLY_LIMIT:
                raise BudgetExceeded("OpenRouter request would exceed ATL's $10 monthly budget")
            return db.execute(
                "INSERT INTO calls (month, model, reserved) VALUES (?, ?, ?)",
                (month, model, amount),
            ).lastrowid

    def settle(self, call_id: int, cost: Decimal) -> None:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE calls SET actual = ? WHERE id = ?", (nanodollars(cost), call_id))

    def totals(self, month: str | None = None) -> tuple[Decimal, Decimal]:
        """Return (confirmed spend, outstanding reservations) in USD."""
        with closing(sqlite3.connect(self.path)) as db:
            used, pending = self._totals(db, month or datetime.now(UTC).strftime("%Y-%m"))
        return Decimal(used) / NANODOLLARS_PER_DOLLAR, Decimal(pending) / NANODOLLARS_PER_DOLLAR

    @staticmethod
    def _totals(db, month):
        return db.execute("""
            SELECT COALESCE(SUM(actual), 0),
                   COALESCE(SUM(CASE WHEN actual IS NULL THEN reserved ELSE 0 END), 0)
            FROM calls WHERE month = ?
        """, (month,)).fetchone()
