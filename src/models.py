"""Pydantic models for request and response payloads."""
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl, field_validator


class HealthResponse(BaseModel):
    status: str
    service: str
    timestamp: datetime


class SendMessageRequest(BaseModel):
    account_id: UUID = Field(..., description="Identifier of the account sending the message")
    to_id: str = Field(..., description="Instagram recipient ID")
    text: str = Field(..., min_length=1, description="Message body")


class SendMessageResponse(BaseModel):
    success: bool
    message_id: Optional[str] = None
    status: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class NormalizedInstagramMessage(BaseModel):
    channel: Literal["instagram"] = "instagram"
    sender_id: str
    recipient_id: str
    message_id: Optional[str] = None
    message_type: str = "text"
    text: Optional[str] = None
    timestamp: datetime


class WebhookMessageData(BaseModel):
    mid: Optional[str] = None
    text: Optional[str] = None
    attachments: Optional[List[Dict[str, Any]]] = None


class WebhookParticipant(BaseModel):
    id: str


class WebhookMessagingEvent(BaseModel):
    sender: WebhookParticipant
    recipient: WebhookParticipant
    timestamp: Optional[int] = None
    message: Optional[WebhookMessageData] = None

    @field_validator("timestamp")
    @classmethod
    def ensure_positive_timestamp(cls, value: Optional[int]) -> Optional[int]:
        if value is not None and value < 0:
            raise ValueError("timestamp must be positive")
        return value


class WebhookEntry(BaseModel):
    id: Optional[str] = None
    time: Optional[int] = None
    messaging: Optional[List[WebhookMessagingEvent]] = None


class WebhookPayload(BaseModel):
    object: Optional[str] = None
    entry: Optional[List[WebhookEntry]] = None
