"""Durable records for P1: tenants, deduplicated NDR events, conversations, rate budget, alerts.

Columns named ``protected_*`` hold customer personal data (name, phone, address, courier
remark). They are never logged, never sent to a model and never exposed to the safe timeline.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def new_id() -> str:
    return uuid.uuid4().hex


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    # Name of the environment variable / secret holding the TMS key. The key itself is not stored.
    key_ref: Mapped[str] = mapped_column(String(64))
    # Non-reversible fingerprint used to scope the shared rate budget per key.
    key_fingerprint: Mapped[str] = mapped_column(String(64), unique=True)
    # SHA-256 of the unguessable webhook path token.
    webhook_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class NdrEvent(Base):
    __tablename__ = "ndr_events"
    __table_args__ = (
        UniqueConstraint("tenant_id", "ndr_id", name="uq_ndr_events_tenant_ndr"),
        Index("ix_ndr_events_tenant_awb", "tenant_id", "awb"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"))
    ndr_id: Mapped[str] = mapped_column(String(64))
    awb: Mapped[str] = mapped_column(String(64))
    brand: Mapped[str | None] = mapped_column(String(120), nullable=True)
    reason_code: Mapped[str] = mapped_column(String(64))
    attempt_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    attempted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    payment_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    preferred_language: Mapped[str | None] = mapped_column(String(16), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="open")
    first_source: Mapped[str] = mapped_column(String(16))  # poll | webhook
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    protected_customer: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    protected_address: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    protected_courier_remark: Mapped[str | None] = mapped_column(String(500), nullable=True)


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (UniqueConstraint("ndr_event_id", name="uq_conversations_ndr_event"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    ndr_event_id: Mapped[str] = mapped_column(ForeignKey("ndr_events.id", ondelete="CASCADE"))
    state: Mapped[str] = mapped_column(String(32), default="OPEN")
    language: Mapped[str | None] = mapped_column(String(16), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class RateReservation(Base):
    """One row per TMS request attempt (reads, writes and retries), scoped by key fingerprint."""

    __tablename__ = "rate_reservations"
    __table_args__ = (Index("ix_rate_reservations_key_at", "key_fingerprint", "reserved_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key_fingerprint: Mapped[str] = mapped_column(String(64))
    reserved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    priority: Mapped[str] = mapped_column(String(16))


class OpsAlert(Base):
    __tablename__ = "ops_alerts"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    tenant_id: Mapped[str | None] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), nullable=True)
    kind: Mapped[str] = mapped_column(String(64))
    # Safe, non-personal detail only (e.g. page numbers, cursor reference).
    detail: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
