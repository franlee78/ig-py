"""Data access helpers for the Instagram integration."""
from __future__ import annotations

from typing import Any, Dict, Optional
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import Executable

from .db import Account, Message, Thread


class AccountRepository:
    """Account queries."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, account_id: UUID) -> Optional[Account]:
        stmt = select(Account).where(Account.id == account_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_ig_user_id(self, ig_user_id: str) -> Optional[Account]:
        stmt = select(Account).where(Account.external_ids["ig_user_id"].astext == ig_user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()


class ThreadRepository:
    """Thread access patterns."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_account_and_external_thread(
        self, account_id: UUID, external_thread_id: str
    ) -> Optional[Thread]:
        stmt = select(Thread).where(
            Thread.account_id == account_id, Thread.external_thread_id == external_thread_id
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def upsert_last_message_at(self, thread_id: UUID, timestamp) -> None:
        stmt: Executable = (
            update(Thread)
            .where(Thread.id == thread_id)
            .values(last_message_at=timestamp)
        )
        await self.session.execute(stmt)

    async def create(
        self,
        account_id: UUID,
        external_thread_id: str,
        participants: Optional[list[dict]] = None,
        last_message_at=None,
    ) -> Thread:
        thread = Thread(
            account_id=account_id,
            external_thread_id=external_thread_id,
            participants=participants or [],
            last_message_at=last_message_at,
        )
        self.session.add(thread)
        await self.session.flush()
        return thread


class MessageRepository:
    """Message persistence helpers."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def find_by_thread_and_external_message(
        self, thread_id: UUID, external_message_id: Optional[str]
    ) -> Optional[Message]:
        if not external_message_id:
            return None
        stmt = select(Message).where(
            Message.thread_id == thread_id, Message.external_message_id == external_message_id
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        thread_id: UUID,
        direction: str,
        body_text: Optional[str],
        status: str,
        sender: Optional[Dict[str, Any]],
        recipients: Optional[list[dict]],
        external_message_id: Optional[str],
        raw: Optional[Dict[str, Any]],
        created_at,
    ) -> Message:
        message = Message(
            thread_id=thread_id,
            direction=direction,
            body_text=body_text,
            status=status,
            sender=sender,
            recipients=recipients,
            external_message_id=external_message_id,
            raw=raw,
            created_at=created_at,
        )
        self.session.add(message)
        await self.session.flush()
        return message
