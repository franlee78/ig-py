import pytest

from src.instagram_client import InstagramClient


class DummyResponse:
    def __init__(self, status_code: int, payload: dict):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


class DummyAsyncClient:
    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def post(self, endpoint, params=None, json=None):
        assert "/v21.0/17840000000000000/messages" in endpoint
        assert params["access_token"] == "test_access_token"
        assert json["message"]["text"] == "Hola"
        return DummyResponse(200, {"message_id": "mid.123", "status": "sent"})


@pytest.mark.anyio
async def test_send_text_message_monkeypatched(monkeypatch):
    monkeypatch.setattr("src.instagram_client.httpx.AsyncClient", DummyAsyncClient)
    client = InstagramClient()
    response = await client.send_text_message(
        access_token="test_access_token",
        ig_user_id="17840000000000000",
        recipient_id="user123",
        text="Hola",
    )
    assert response["message_id"] == "mid.123"
    assert response["status"] == "sent"
