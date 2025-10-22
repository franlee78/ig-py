import pytest
from httpx import AsyncClient

from src.instagram_service import build_normalized_message
from src.models import WebhookMessageData, WebhookMessagingEvent, WebhookParticipant


@pytest.mark.anyio
async def test_webhook_verification_success(test_app):
    params = {
        "hub.mode": "subscribe",
        "hub.verify_token": "test_token",
        "hub.challenge": "challenge123",
    }
    async with AsyncClient(app=test_app, base_url="http://testserver") as client:
        response = await client.get("/webhooks/instagram", params=params)
    assert response.status_code == 200
    assert response.text == "challenge123"


def test_build_normalized_message_text():
    event = WebhookMessagingEvent(
        sender=WebhookParticipant(id="user123"),
        recipient=WebhookParticipant(id="page456"),
        timestamp=1714900000000,
        message=WebhookMessageData(mid="mid.123", text="Hola"),
    )

    normalized = build_normalized_message(event)
    assert normalized is not None
    assert normalized.sender_id == "user123"
    assert normalized.recipient_id == "page456"
    assert normalized.message_type == "text"
    assert normalized.text == "Hola"
    assert normalized.message_id == "mid.123"
