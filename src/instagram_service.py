"""FastAPI application entrypoint for the Instagram integration service."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.responses import JSONResponse, PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession

from .config import get_settings
from .db import Account, close_engine, get_session
from .instagram_client import InstagramAPIError, InstagramClient
from .logger import get_logger
from .models import (
    HealthResponse,
    NormalizedInstagramMessage,
    SendMessageRequest,
    SendMessageResponse,
    WebhookMessagingEvent,
    WebhookPayload,
)
from .repositories import AccountRepository, MessageRepository, ThreadRepository

logger = get_logger(__name__)
settings = get_settings()

DEFAULT_ACCOUNT_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


async def resolve_account(
    account_repo: AccountRepository, session: AsyncSession, recipient_id: Optional[str]
) -> Account:
    """Locate the account responsible for the webhook event."""
    if recipient_id:
        account = await account_repo.get_by_ig_user_id(recipient_id)
        if account:
            return account

    if settings.instagram_ig_user_id:
        account = await account_repo.get_by_ig_user_id(settings.instagram_ig_user_id)
        if account:
            return account

    fallback_account = await account_repo.get_by_id(DEFAULT_ACCOUNT_ID)
    if fallback_account:
        return fallback_account

    logger.warning(
        "Falling back to bootstrap account; consider seeding accounts table in production"
    )
    access_token = settings.instagram_page_access_token or ""
    external_ids = {"ig_user_id": recipient_id or settings.instagram_ig_user_id or "unknown"}
    fallback_account = Account(
        id=DEFAULT_ACCOUNT_ID,
        channel="instagram",
        display_name="Default Instagram Account",
        external_ids=external_ids,
        credentials_encrypted={"access_token": access_token} if access_token else None,
    )
    session.add(fallback_account)
    await session.flush()
    return fallback_account


def build_normalized_message(event: WebhookMessagingEvent) -> Optional[NormalizedInstagramMessage]:
    """Convert webhook event to normalized message representation."""
    if not event.message:
        return None

    timestamp = datetime.fromtimestamp(
        (event.timestamp or 0) / 1000, tz=timezone.utc
    ) if event.timestamp else datetime.now(tz=timezone.utc)

    message_type = "text"
    text = event.message.text

    attachments = event.message.attachments or []
    if attachments:
        attachment = attachments[0]
        attachment_type = attachment.get("type")
        if attachment_type:
            message_type = attachment_type
            text = f"[{attachment_type.capitalize()}] {text or ''}".strip()
        else:
            message_type = "attachment"
            text = "[Attachment]"

    return NormalizedInstagramMessage(
        sender_id=event.sender.id,
        recipient_id=event.recipient.id,
        message_id=event.message.mid,
        message_type=message_type,
        text=text,
        timestamp=timestamp,
    )


async def process_incoming_message(
    *,
    event: WebhookMessagingEvent,
    account_repo: AccountRepository,
    thread_repo: ThreadRepository,
    message_repo: MessageRepository,
    session: AsyncSession,
) -> None:
    """Persist inbound messages triggered by webhook events."""
    normalized = build_normalized_message(event)
    if not normalized:
        logger.debug("Skipping event without message payload")
        return

    account = await resolve_account(account_repo, session, normalized.recipient_id)

    thread = await thread_repo.get_by_account_and_external_thread(
        account.id, normalized.sender_id
    )
    if not thread:
        participants = [
            {"id": normalized.sender_id, "name": "Instagram User"},
            {"id": normalized.recipient_id, "name": "Me"},
        ]
        thread = await thread_repo.create(
            account_id=account.id,
            external_thread_id=normalized.sender_id,
            participants=participants,
            last_message_at=normalized.timestamp,
        )
        logger.info("Created new thread %s for sender %s", thread.id, normalized.sender_id)

    existing = await message_repo.find_by_thread_and_external_message(
        thread.id, normalized.message_id
    )
    if existing:
        logger.debug("Message %s already stored; skipping", normalized.message_id)
        return

    sender_payload = {"id": normalized.sender_id, "name": "Instagram User"}
    recipient_payload = [{"id": normalized.recipient_id, "name": "Me"}]

    await message_repo.create(
        thread_id=thread.id,
        direction="inbound",
        body_text=normalized.text,
        status="received",
        sender=sender_payload,
        recipients=recipient_payload,
        external_message_id=normalized.message_id,
        raw=event.model_dump(mode="json"),
        created_at=normalized.timestamp,
    )
    await thread_repo.upsert_last_message_at(thread.id, normalized.timestamp)


def extract_access_token(account: Account) -> str:
    credentials = account.credentials_encrypted or {}
    if isinstance(credentials, dict):
        token = credentials.get("access_token")
        if token:
            return token
    if settings.instagram_page_access_token:
        return settings.instagram_page_access_token
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Instagram access token not configured for account",
    )


def extract_ig_user_id(account: Account) -> str:
    external_ids = account.external_ids or {}
    if isinstance(external_ids, dict):
        value = external_ids.get("ig_user_id")
        if value:
            return value
    if settings.instagram_ig_user_id:
        return settings.instagram_ig_user_id
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Instagram user id not configured for account",
    )


app = FastAPI(
    title="Instagram Integration Service",
    description="Service for receiving and sending Instagram messages via Meta Graph API",
    version="1.0.0",
)


@app.get("/", response_model=HealthResponse)
async def root() -> HealthResponse:
    """Health check endpoint."""
    now = datetime.utcnow().replace(tzinfo=timezone.utc)
    return HealthResponse(
        status="healthy",
        service="Instagram Integration Service",
        timestamp=now,
    )


@app.get("/webhooks/instagram")
async def verify_webhook(
    hub_mode: Optional[str] = Query(None, alias="hub.mode"),
    hub_challenge: Optional[str] = Query(None, alias="hub.challenge"),
    hub_verify_token: Optional[str] = Query(None, alias="hub.verify_token"),
) -> PlainTextResponse:
    """Handle webhook verification handshake."""
    logger.info("Webhook verification request received")
    if hub_mode == "subscribe" and hub_verify_token == settings.instagram_verify_token:
        logger.info("Webhook verified successfully")
        return PlainTextResponse(content=hub_challenge or "", status_code=status.HTTP_200_OK)
    logger.warning("Webhook verification failed: invalid token")
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Verification token mismatch")


@app.post("/webhooks/instagram")
async def receive_webhook(
    payload: WebhookPayload,
    session: AsyncSession = Depends(get_session),
) -> JSONResponse:
    """Receive webhook events from Meta and persist inbound messages."""
    logger.info("Webhook event received")
    try:
        account_repo = AccountRepository(session)
        thread_repo = ThreadRepository(session)
        message_repo = MessageRepository(session)

        for entry in payload.entry or []:
            for event in entry.messaging or []:
                await process_incoming_message(
                    event=event,
                    account_repo=account_repo,
                    thread_repo=thread_repo,
                    message_repo=message_repo,
                    session=session,
                )

        await session.commit()
    except Exception as exc:
        logger.exception("Error processing webhook: %s", exc)
        await session.rollback()
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"status": "error", "message": str(exc)},
        )

    return JSONResponse(status_code=status.HTTP_200_OK, content={"status": "ok"})


@app.post("/v1/ig/send", response_model=SendMessageResponse)
async def send_message(
    request: SendMessageRequest,
    session: AsyncSession = Depends(get_session),
) -> SendMessageResponse:
    """Send messages to Instagram users via Graph API."""
    account_repo = AccountRepository(session)
    thread_repo = ThreadRepository(session)
    message_repo = MessageRepository(session)
    account = await account_repo.get_by_id(request.account_id)
    if not account:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")

    access_token = extract_access_token(account)
    ig_user_id = extract_ig_user_id(account)

    client = InstagramClient()
    try:
        api_response = await client.send_text_message(
            access_token=access_token,
            ig_user_id=ig_user_id,
            recipient_id=request.to_id,
            text=request.text,
        )
    except InstagramAPIError as exc:
        await session.rollback()
        return SendMessageResponse(
            success=False,
            error=f"Graph API error: {exc.payload}",
        )
    except Exception as exc:
        await session.rollback()
        return SendMessageResponse(
            success=False,
            error=str(exc),
        )

    try:
        thread = await thread_repo.get_by_account_and_external_thread(
            account.id, request.to_id
        )
        if not thread:
            participants = [
                {"id": request.to_id, "name": "Recipient"},
                {"id": ig_user_id, "name": account.display_name or "Me"},
            ]
            thread = await thread_repo.create(
                account_id=account.id,
                external_thread_id=request.to_id,
                participants=participants,
                last_message_at=datetime.now(tz=timezone.utc),
            )

        message_id = api_response.get("message_id")
        sender_payload = {"id": ig_user_id, "name": account.display_name or "Me"}
        recipient_payload = [{"id": request.to_id, "name": "Recipient"}]

        now = datetime.now(tz=timezone.utc)
        await message_repo.create(
            thread_id=thread.id,
            direction="outbound",
            body_text=request.text,
            status="sent",
            sender=sender_payload,
            recipients=recipient_payload,
            external_message_id=message_id,
            raw=api_response,
            created_at=now,
        )
        await thread_repo.upsert_last_message_at(thread.id, now)
        await session.commit()
    except Exception as exc:
        await session.rollback()
        logger.exception("Failed to persist outbound message: %s", exc)
        return SendMessageResponse(
            success=True,
            message_id=api_response.get("message_id"),
            status=api_response.get("status", "sent"),
            details=api_response,
            error=f"Persistency warning: {exc}",
        )

    return SendMessageResponse(
        success=True,
        message_id=api_response.get("message_id"),
        status="sent",
        details=api_response,
    )


@app.on_event("shutdown")
async def shutdown_event() -> None:
    """Release database connections on shutdown."""
    await close_engine()
