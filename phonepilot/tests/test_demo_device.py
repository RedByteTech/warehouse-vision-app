import pytest

from phonepilot.actions import MobileAction, MobileActionType
from phonepilot.demo_device import DemoMobileDevice


@pytest.mark.asyncio
async def test_demo_connect_and_tap():
    dev = DemoMobileDevice()
    await dev.connect()
    snap = await dev.get_snapshot()
    assert snap.connected
    assert snap.model == "Demo Pixel 8"

    result = await dev.execute_action(MobileAction(MobileActionType.TAP, {"x": 50, "y": 100}))
    assert result["success"]
    assert len(dev.history) == 1


@pytest.mark.asyncio
async def test_demo_type_and_launch():
    dev = DemoMobileDevice()
    await dev.connect()
    await dev.execute_action(MobileAction(MobileActionType.LAUNCH, {"package": "com.android.chrome"}))
    await dev.execute_action(MobileAction(MobileActionType.TYPE, {"text": "hello"}))
    snap = await dev.get_snapshot()
    assert snap.metadata["current_app"] == "com.android.chrome"
    assert snap.metadata["typed_buffer"] == "hello"
