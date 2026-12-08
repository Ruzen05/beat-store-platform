"""Domain models for beat catalog, license tiers, and checkout orders."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class LicenseTier(StrEnum):
    """Commercial licensing tiers offered on each instrumental."""

    BASIC_MP3 = "basic_mp3"
    TRACKOUT_WAV = "trackout_wav"
    EXCLUSIVE_UNLIMITED = "exclusive_unlimited"


class LicensePolicy(BaseModel):
    """Rights, file deliverables, and pricing multiplier per tier."""

    tier: LicenseTier
    display_name: str
    stream_cap: int | None
    includes_stems: bool
    exclusive_transfer: bool
    price_cents: int


class BeatCreate(BaseModel):
    """Payload to publish an instrumental beat to the catalog."""

    title: str = Field(min_length=1, max_length=100)
    producer: str = Field(min_length=1, max_length=80)
    bpm: int = Field(ge=50, le=240)
    musical_key: str = Field(default="C Minor", max_length=20)
    genre: str = Field(default="Trap", max_length=40)
    base_price_usd: float = Field(gt=0)


class BeatRecord(BaseModel):
    """Published beat catalog record with computed tier pricing."""

    id: int
    title: str
    producer: str
    bpm: int
    musical_key: str
    genre: str
    base_price_cents: int
    is_exclusive_sold: bool
    tiers: list[LicensePolicy]


class CartItemInput(BaseModel):
    """Single item requested in checkout."""

    beat_id: int
    tier: LicenseTier


class CheckoutRequest(BaseModel):
    """Checkout submission from customer."""

    buyer_name: str = Field(min_length=1, max_length=80)
    buyer_email: str = Field(min_length=3, max_length=120)
    items: list[CartItemInput] = Field(min_length=1)


class OrderLineItem(BaseModel):
    """Confirmed order line item with license agreement text."""

    beat_id: int
    beat_title: str
    tier: LicenseTier
    price_cents: int
    license_summary: str


class OrderReceipt(BaseModel):
    """Completed checkout receipt with itemized license rights."""

    order_id: int
    buyer_name: str
    buyer_email: str
    total_cents: int
    total_usd: float
    created_at: str
    items: list[OrderLineItem]
