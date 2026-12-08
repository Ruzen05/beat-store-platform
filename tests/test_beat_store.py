"""Unit and integration tests for beat catalog, WAV preview streaming, licensing, and checkout."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from typer.testing import CliRunner

from beat_store_platform.cli import app as cli_app
from beat_store_platform.models import LicenseTier
from beat_store_platform.web import create_app


def test_beat_store_catalog_preview_and_exclusive_lock(tmp_path: Path) -> None:
    db_file = tmp_path / "store.db"
    runner = CliRunner()

    add_res = runner.invoke(
        cli_app,
        [
            "add-beat",
            "--title",
            "Night Drive",
            "--producer",
            "Ruzen",
            "--bpm",
            "128",
            "--price",
            "25.0",
            "--db",
            str(db_file),
        ],
    )
    assert add_res.exit_code == 0, add_res.output

    client = TestClient(create_app(db_path=db_file))
    assert client.get("/health").json() == {"status": "ok"}

    preview = client.get("/api/beats/1/preview.wav")
    assert preview.status_code == 200
    assert preview.headers["content-type"] == "audio/wav"
    assert preview.content.startswith(b"RIFF")

    # Purchase Trackout WAV (3x base price = $75.00)
    order1 = client.post(
        "/api/checkout",
        json={
            "buyer_name": "Nova",
            "buyer_email": "nova@studio.io",
            "items": [{"beat_id": 1, "tier": LicenseTier.TRACKOUT_WAV.value}],
        },
    )
    assert order1.status_code == 201
    assert order1.json()["total_usd"] == 75.0

    # Purchase Exclusive Unlimited (12x base price = $300.00)
    order2 = client.post(
        "/api/checkout",
        json={
            "buyer_name": "Apex",
            "buyer_email": "apex@label.com",
            "items": [{"beat_id": 1, "tier": LicenseTier.EXCLUSIVE_UNLIMITED.value}],
        },
    )
    assert order2.status_code == 201
    assert order2.json()["total_usd"] == 300.0

    # Subsequent purchase attempts must be rejected once exclusive rights sold
    blocked = client.post(
        "/api/checkout",
        json={
            "buyer_name": "Late",
            "buyer_email": "late@music.com",
            "items": [{"beat_id": 1, "tier": LicenseTier.BASIC_MP3.value}],
        },
    )
    assert blocked.status_code == 400
    assert "exclusive sold" in blocked.json()["detail"]
