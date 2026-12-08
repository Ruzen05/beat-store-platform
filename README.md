# Beat Store Platform

[![CI](https://github.com/Ruzen05/beat-store-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Ruzen05/beat-store-platform/actions/workflows/ci.yml)

A digital beat marketplace featuring synthesized BPM-matched WAV audio previews, multi-tier commercial licensing (`Basic MP3`, `Trackout WAV + Stems`, `Exclusive Unlimited`), exclusivity locking on buyout, checkout receipts, and a FastAPI storefront + Rich CLI.

## Architecture

```mermaid
flowchart LR
    Storefront[FastAPI Storefront & HTML5 Audio] --> Catalog[BeatStore SQLite]
    Storefront --> Synth[Pure-Python WAV Beat Synthesizer]
    Catalog --> Tiers[License Tier Pricing Engine]
    Tiers --> Checkout[Order Receipt & Exclusivity Lock]
```

## Quickstart

```bash
uv sync --dev
uv run beat-store add-beat --title "Midnight 808" --producer "Ruzen" --bpm 140 --price 30
uv run beat-store list-beats
uv run beat-store checkout --beat-id 1 --tier trackout_wav
```

## Development

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest -v
```

## License

MIT
