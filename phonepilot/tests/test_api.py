import pytest
from httpx import ASGITransport, AsyncClient

from phonepilot.api import create_app
from phonepilot.manager import MobileDeviceManager


@pytest.mark.asyncio
async def test_api_discover_and_ai_command():
    mgr = MobileDeviceManager()
    app = create_app(mgr)
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/devices/discover")
        assert resp.status_code == 200
        devices = resp.json()
        assert any(d["device_id"] == "demo-phone-01" for d in devices)

        resp = await client.post("/api/devices/connect", json={"device_id": "demo-phone-01", "platform": "demo"})
        assert resp.status_code == 200

        resp = await client.post("/api/devices/demo-phone-01/ai", json={"instruction": "go home", "use_llm": False})
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"]
        assert data["plan"]["actions"][0]["action"] == "key"
