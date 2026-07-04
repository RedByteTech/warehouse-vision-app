import pytest

from phonepilot.ai_planner import MobileAIPlanner
from phonepilot.exceptions import PlannerError


@pytest.mark.asyncio
async def test_planner_tap():
    plan = await MobileAIPlanner().plan("tap 100 200", use_llm=False)
    assert plan.actions[0].action.value == "tap"
    assert plan.actions[0].params == {"x": 100, "y": 200}


@pytest.mark.asyncio
async def test_planner_open_app():
    plan = await MobileAIPlanner().plan("open chrome", use_llm=False)
    assert plan.actions[0].action.value == "launch"
    assert plan.actions[0].params["package"] == "com.android.chrome"


@pytest.mark.asyncio
async def test_planner_unknown():
    with pytest.raises(PlannerError):
        await MobileAIPlanner().plan("do something impossible xyz", use_llm=False)
