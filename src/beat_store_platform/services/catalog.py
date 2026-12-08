"""SQLite catalog, multi-tier license pricing, and checkout processing."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from beat_store_platform.models import (
    BeatCreate,
    BeatRecord,
    CheckoutRequest,
    LicensePolicy,
    LicenseTier,
    OrderLineItem,
    OrderReceipt,
)

KEY_BASE_FREQS: dict[str, float] = {
    "C Minor": 130.81,
    "A Minor": 110.00,
    "F# Minor": 92.50,
    "D Minor": 146.83,
    "G Minor": 98.00,
}


def build_license_policies(base_price_cents: int) -> list[LicensePolicy]:
    """Compute standardized license tiers from a beat's base price."""
    return [
        LicensePolicy(
            tier=LicenseTier.BASIC_MP3,
            display_name="Basic MP3 Lease",
            stream_cap=50_000,
            includes_stems=False,
            exclusive_transfer=False,
            price_cents=base_price_cents,
        ),
        LicensePolicy(
            tier=LicenseTier.TRACKOUT_WAV,
            display_name="Trackout WAV + Stems",
            stream_cap=500_000,
            includes_stems=True,
            exclusive_transfer=False,
            price_cents=base_price_cents * 3,
        ),
        LicensePolicy(
            tier=LicenseTier.EXCLUSIVE_UNLIMITED,
            display_name="Exclusive Unlimited Rights",
            stream_cap=None,
            includes_stems=True,
            exclusive_transfer=True,
            price_cents=base_price_cents * 12,
        ),
    ]


class BeatStore:
    """SQLite persistence layer for beats and completed checkout orders."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS beats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    producer TEXT NOT NULL,
                    bpm INTEGER NOT NULL,
                    musical_key TEXT NOT NULL,
                    genre TEXT NOT NULL,
                    base_price_cents INTEGER NOT NULL,
                    is_exclusive_sold INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    buyer_name TEXT NOT NULL,
                    buyer_email TEXT NOT NULL,
                    total_cents INTEGER NOT NULL,
                    items_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    @staticmethod
    def _row_to_beat(row: sqlite3.Row) -> BeatRecord:
        base_cents = int(row["base_price_cents"])
        return BeatRecord(
            id=int(row["id"]),
            title=str(row["title"]),
            producer=str(row["producer"]),
            bpm=int(row["bpm"]),
            musical_key=str(row["musical_key"]),
            genre=str(row["genre"]),
            base_price_cents=base_cents,
            is_exclusive_sold=bool(row["is_exclusive_sold"]),
            tiers=build_license_policies(base_cents),
        )

    def add_beat(self, payload: BeatCreate) -> BeatRecord:
        base_cents = round(payload.base_price_usd * 100)
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO beats (title, producer, bpm, musical_key, genre, base_price_cents)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.title.strip(),
                    payload.producer.strip(),
                    payload.bpm,
                    payload.musical_key.strip(),
                    payload.genre.strip(),
                    base_cents,
                ),
            )
            beat_id = int(cur.lastrowid)
        return self.get_beat(beat_id)

    def list_beats(self, genre: str | None = None) -> list[BeatRecord]:
        with self._connect() as conn:
            if genre:
                rows = conn.execute(
                    "SELECT * FROM beats WHERE lower(genre) = lower(?) ORDER BY id ASC",
                    (genre.strip(),),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM beats ORDER BY id ASC").fetchall()
        return [self._row_to_beat(r) for r in rows]

    def get_beat(self, beat_id: int) -> BeatRecord:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM beats WHERE id = ?", (beat_id,)).fetchone()
        if row is None:
            raise KeyError(f"Beat #{beat_id} not found")
        return self._row_to_beat(row)

    def checkout(self, request: CheckoutRequest) -> OrderReceipt:
        if "@" not in request.buyer_email:
            raise ValueError("A valid buyer email address is required")

        line_items: list[OrderLineItem] = []
        exclusive_ids: list[int] = []
        total_cents = 0

        for cart_item in request.items:
            beat = self.get_beat(cart_item.beat_id)
            if beat.is_exclusive_sold:
                raise ValueError(f"Beat '{beat.title}' is no longer available (exclusive sold)")

            policy = next(p for p in beat.tiers if p.tier == cart_item.tier)
            cap_text = (
                "Unlimited streams"
                if policy.stream_cap is None
                else f"Up to {policy.stream_cap:,} streams"
            )
            stems_text = "with Stems" if policy.includes_stems else "Tagged Stereo"
            summary = f"{policy.display_name} ({cap_text}, {stems_text})"
            line_items.append(
                OrderLineItem(
                    beat_id=beat.id,
                    beat_title=beat.title,
                    tier=cart_item.tier,
                    price_cents=policy.price_cents,
                    license_summary=summary,
                )
            )
            total_cents += policy.price_cents
            if policy.exclusive_transfer:
                exclusive_ids.append(beat.id)

        created_at = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO orders (buyer_name, buyer_email, total_cents, items_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    request.buyer_name.strip(),
                    request.buyer_email.strip(),
                    total_cents,
                    json.dumps([item.model_dump(mode="json") for item in line_items]),
                    created_at,
                ),
            )
            order_id = int(cur.lastrowid)
            for bid in exclusive_ids:
                conn.execute("UPDATE beats SET is_exclusive_sold = 1 WHERE id = ?", (bid,))

        return OrderReceipt(
            order_id=order_id,
            buyer_name=request.buyer_name.strip(),
            buyer_email=request.buyer_email.strip(),
            total_cents=total_cents,
            total_usd=round(total_cents / 100.0, 2),
            created_at=created_at,
            items=line_items,
        )
