"""HTTP client for interacting with the Instagram Graph API."""
from __future__ import annotations

from typing import Any, Dict

import httpx
from tenacity import AsyncRetrying, RetryError, retry_if_exception_type, stop_after_attempt, wait_exponential

from .config import Settings, get_settings
from .logger import get_logger

logger = get_logger(__name__)


class InstagramAPIError(Exception):
    """Raised when the Graph API returns an error response."""

    def __init__(self, status_code: int, payload: Dict[str, Any]) -> None:
        self.status_code = status_code
        self.payload = payload
        super().__init__(f"Instagram API error ({status_code}): {payload}")


class InstagramClient:
    """Thin wrapper around httpx for Instagram Graph API."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    async def send_text_message(
        self, *, access_token: str, ig_user_id: str, recipient_id: str, text: str
    ) -> Dict[str, Any]:
        """Send a text message using the Graph API."""
        endpoint = f"/{self.settings.instagram_graph_version}/{ig_user_id}/messages"
        payload = {
            "recipient": {"id": recipient_id},
            "message": {"text": text},
        }

        logger.info("Sending Instagram message to %s", recipient_id)
        logger.debug("Payload: %s", payload)

        async def _do_request() -> Dict[str, Any]:
            async with httpx.AsyncClient(
                base_url=self.settings.instagram_graph_base_url,
                timeout=30.0,
            ) as client:
                response = await client.post(
                    endpoint,
                    params={"access_token": access_token},
                    json=payload,
                )
                data = response.json()
                if response.status_code >= 400:
                    logger.error("Graph API error %s: %s", response.status_code, data)
                    raise InstagramAPIError(response.status_code, data)
                logger.info("Message sent successfully via Graph API")
                logger.debug("Graph API response: %s", data)
                return data

        retry = AsyncRetrying(
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=1, min=1, max=8),
            retry=retry_if_exception_type((httpx.RequestError, InstagramAPIError)),
            reraise=True,
        )

        try:
            async for attempt in retry:
                with attempt:
                    return await _do_request()
        except RetryError as exc:
            last_attempt = exc.last_attempt
            error = last_attempt.exception() if last_attempt else exc
            logger.error("Failed to send Instagram message: %s", error)
            raise
