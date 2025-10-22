"""Database models and session utilities."""
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from typing import AsyncGenerator

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from .config import get_settings


class Base(DeclarativeBase):
    """Declarative base for ORM models."""


def _uuid_primary_key() -> Mapped[uuid.UUID]:
    return mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        nullable=False,
    )


channel_enum = Enum("instagram", name="channel")
direction_enum = Enum("inbound", "outbound", name="message_direction")


class TimestampMixin:
    """Common timestamp columns."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now(), onupdate=func.now(), nullable=False
    )


class Account(TimestampMixin, Base):
    """Messaging account credentials and metadata."""

    __tablename__ = "accounts"

    id: Mapped[uuid.UUID] = _uuid_primary_key()
    channel: Mapped[str] = mapped_column(channel_enum, nullable=False, default="instagram")
    display_name: Mapped[str | None] = mapped_column(String(255))
    credentials_encrypted: Mapped[dict | None] = mapped_column(JSONB)
    external_ids: Mapped[dict | None] = mapped_column(JSONB)

    threads: Mapped[list["Thread"]] = relationship(back_populates="account", cascade="all,delete-orphan")


class Thread(TimestampMixin, Base):
    """Conversation thread for an account."""

    __tablename__ = "threads"

    id: Mapped[uuid.UUID] = _uuid_primary_key()
    account_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False
    )
    channel: Mapped[str] = mapped_column(channel_enum, nullable=False, default="instagram")
    external_thread_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    participants: Mapped[list[dict] | None] = mapped_column(JSONB)
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    account: Mapped[Account] = relationship(back_populates="threads")
    messages: Mapped[list["Message"]] = relationship(back_populates="thread", cascade="all,delete-orphan")


class Message(TimestampMixin, Base):
    """Saved inbound/outbound messages."""

    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = _uuid_primary_key()
    thread_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("threads.id", ondelete="CASCADE"), nullable=False, index=True
    )
    channel: Mapped[str] = mapped_column(channel_enum, nullable=False, default="instagram")
    direction: Mapped[str] = mapped_column(direction_enum, nullable=False)
    external_message_id: Mapped[str | None] = mapped_column(String(255), index=True)
    body_text: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str | None] = mapped_column(String(50))
    sender: Mapped[dict | None] = mapped_column(JSONB)
    recipients: Mapped[list[dict] | None] = mapped_column(JSONB)
    raw: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now(), nullable=False
    )

    thread: Mapped[Thread] = relationship(back_populates="messages")


settings = get_settings()
engine: AsyncEngine = create_async_engine(
    settings.database_url,
    echo=settings.database_echo,
    pool_pre_ping=True,
)

async_session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async session."""
    async with async_session_factory() as session:
        yield session


@asynccontextmanager
async def lifespan_session() -> AsyncGenerator[AsyncSession, None]:
    """Context manager for background tasks."""
    async with async_session_factory() as session:
        yield session


async def close_engine() -> None:
    """Dispose engine connections during shutdown."""
    await engine.dispose()
