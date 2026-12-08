"""FastAPI storefront and licensing checkout API for beat-store-platform."""

from __future__ import annotations

import html
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import HTMLResponse

from beat_store_platform.config import load_settings
from beat_store_platform.models import (
    BeatCreate,
    BeatRecord,
    CheckoutRequest,
    OrderReceipt,
)
from beat_store_platform.services.audio import synthesize_beat_preview_wav
from beat_store_platform.services.catalog import KEY_BASE_FREQS, BeatStore


def create_app(db_path: Path | str | None = None) -> FastAPI:
    """Create the FastAPI storefront app."""
    settings = load_settings(db_path=db_path)
    store = BeatStore(settings.db_path)
    app = FastAPI(title="Beat Store Platform", version="0.1.0")
    app.state.store = store

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/beats", response_model=list[BeatRecord])
    def api_list_beats(genre: str | None = None) -> list[BeatRecord]:
        return store.list_beats(genre=genre)

    @app.post("/api/beats", response_model=BeatRecord, status_code=201)
    def api_add_beat(payload: BeatCreate) -> BeatRecord:
        return store.add_beat(payload)

    @app.get("/api/beats/{beat_id}/preview.wav")
    def api_preview_wav(beat_id: int) -> Response:
        try:
            beat = store.get_beat(beat_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        freq = KEY_BASE_FREQS.get(beat.musical_key, 110.0)
        wav_bytes = synthesize_beat_preview_wav(bpm=beat.bpm, base_freq_hz=freq)
        return Response(content=wav_bytes, media_type="audio/wav")

    @app.post("/api/checkout", response_model=OrderReceipt, status_code=201)
    def api_checkout(request: CheckoutRequest) -> OrderReceipt:
        try:
            return store.checkout(request)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/", response_class=HTMLResponse)
    def storefront() -> str:
        beats = store.list_beats()
        cards = []
        for beat in beats:
            status = "SOLD EXCLUSIVE" if beat.is_exclusive_sold else "Available"
            tier_list = "".join(
                f"<li>{html.escape(t.display_name)}: ${t.price_cents / 100:.2f}</li>"
                for t in beat.tiers
            )
            cards.append(
                f"<article><h2>{html.escape(beat.title)} — {html.escape(beat.producer)}</h2>"
                f"<p>{beat.bpm} BPM | {html.escape(beat.musical_key)} | "
                f"{html.escape(beat.genre)} | {status}</p>"
                f"<audio controls src='/api/beats/{beat.id}/preview.wav'></audio>"
                f"<ul>{tier_list}</ul></article>"
            )
        body = "".join(cards) or "<p>Catalog is empty. Add beats via API or CLI.</p>"
        return (
            "<!doctype html><html><head><meta charset='utf-8'>"
            "<title>Beat Store Platform</title></head><body>"
            "<h1>Digital Beat Marketplace</h1>"
            f"{body}</body></html>"
        )

    return app
