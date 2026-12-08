"""Typer CLI for beat-store-platform."""

from __future__ import annotations

from typing import Annotated

import typer
import uvicorn
from rich.console import Console
from rich.table import Table

from beat_store_platform.config import load_settings
from beat_store_platform.models import (
    BeatCreate,
    CartItemInput,
    CheckoutRequest,
    LicenseTier,
)
from beat_store_platform.services.catalog import BeatStore
from beat_store_platform.web import create_app

app = typer.Typer(help="Manage digital beat catalog, license tiers, and checkout orders.")
console = Console()


def _store(db: str | None) -> BeatStore:
    settings = load_settings(db_path=db)
    return BeatStore(settings.db_path)


@app.command("add-beat")
def add_beat(
    title: Annotated[str, typer.Option(help="Beat title.")],
    producer: Annotated[str, typer.Option(help="Producer credit.")],
    bpm: Annotated[int, typer.Option(help="Tempo in BPM.")],
    key: Annotated[str, typer.Option(help="Musical key.")] = "C Minor",
    genre: Annotated[str, typer.Option(help="Genre tag.")] = "Trap",
    price: Annotated[float, typer.Option(help="Basic MP3 base price in USD.")] = 29.99,
    db: Annotated[str | None, typer.Option(help="SQLite database path.")] = None,
) -> None:
    """Publish a beat to the store catalog."""
    store = _store(db)
    beat = store.add_beat(
        BeatCreate(
            title=title,
            producer=producer,
            bpm=bpm,
            musical_key=key,
            genre=genre,
            base_price_usd=price,
        )
    )
    console.print(
        f"[green]Added beat #{beat.id}[/green]: {beat.title} ({beat.bpm} BPM, {beat.musical_key})"
    )


@app.command("list-beats")
def list_beats(
    genre: Annotated[str | None, typer.Option(help="Filter by genre.")] = None,
    db: Annotated[str | None, typer.Option(help="SQLite database path.")] = None,
) -> None:
    """List beats and tier pricing."""
    store = _store(db)
    beats = store.list_beats(genre=genre)
    table = Table(title="Beat Store Catalog")
    table.add_column("ID", justify="right")
    table.add_column("Title")
    table.add_column("BPM", justify="right")
    table.add_column("Key")
    table.add_column("Basic")
    table.add_column("Trackout")
    table.add_column("Exclusive")
    for b in beats:
        status = " (SOLD)" if b.is_exclusive_sold else ""
        table.add_row(
            str(b.id),
            f"{b.title}{status}",
            str(b.bpm),
            b.musical_key,
            f"${b.tiers[0].price_cents / 100:.2f}",
            f"${b.tiers[1].price_cents / 100:.2f}",
            f"${b.tiers[2].price_cents / 100:.2f}",
        )
    console.print(table)


@app.command("checkout")
def checkout(
    beat_id: Annotated[int, typer.Option(help="Beat ID to license.")],
    tier: Annotated[LicenseTier, typer.Option(help="License tier.")] = LicenseTier.BASIC_MP3,
    buyer_name: Annotated[str, typer.Option(help="Buyer full name.")] = "Artist",
    buyer_email: Annotated[str, typer.Option(help="Buyer email.")] = "artist@example.com",
    db: Annotated[str | None, typer.Option(help="SQLite database path.")] = None,
) -> None:
    """Execute a beat license purchase and print receipt."""
    store = _store(db)
    receipt = store.checkout(
        CheckoutRequest(
            buyer_name=buyer_name,
            buyer_email=buyer_email,
            items=[CartItemInput(beat_id=beat_id, tier=tier)],
        )
    )
    console.print(
        f"[cyan]Order #{receipt.order_id} confirmed[/cyan] for {receipt.buyer_name}: "
        f"${receipt.total_usd:.2f}"
    )


@app.command("serve")
def serve(
    host: Annotated[str, typer.Option(help="Bind host.")] = "127.0.0.1",
    port: Annotated[int, typer.Option(help="Bind port.")] = 8000,
    db: Annotated[str | None, typer.Option(help="SQLite database path.")] = None,
) -> None:
    """Launch the FastAPI beat store website."""
    uvicorn.run(create_app(db_path=db), host=host, port=port)
