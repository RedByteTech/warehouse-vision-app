"""Natural language → action plan (rules + optional LLM)."""

import json
import logging
import os
import re
from typing import List, Optional

import aiohttp

from .actions import ActionPlan, MobileAction, MobileActionType
from .exceptions import PlannerError

logger = logging.getLogger(__name__)

APPS = {
    "chrome": "com.android.chrome", "browser": "com.android.chrome",
    "settings": "com.android.settings", "camera": "com.android.camera2",
    "photos": "com.google.android.apps.photos", "messages": "com.google.android.apps.messaging",
    "phone": "com.google.android.dialer", "maps": "com.google.android.apps.maps",
    "youtube": "com.google.android.youtube", "gmail": "com.google.android.gm",
}


class MobileAIPlanner:
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
    ) -> None:
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")
        self.base_url = (base_url or os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.model = model or os.environ.get("PHONEPILOT_MODEL", "gpt-4o-mini")

    async def plan(
        self, instruction: str, screen_width: int = 1080, screen_height: int = 2400, use_llm: bool = True,
    ) -> ActionPlan:
        text = instruction.strip()
        if not text:
            raise PlannerError("Empty instruction")

        if use_llm and self.api_key:
            try:
                return await self._llm(text, screen_width, screen_height)
            except Exception as exc:
                logger.warning("LLM failed, using rules: %s", exc)

        return ActionPlan(
            instruction=text,
            actions=self._rules(text, instruction, screen_width, screen_height),
            reasoning="Rule-based parser",
            source="rules",
        )

    def _rules(
        self, lower: str, original: str, w: int, h: int,
    ) -> List[MobileAction]:
        if lower in {"screenshot", "take screenshot", "capture screen"}:
            return [MobileAction(MobileActionType.SCREENSHOT, description="Screenshot")]
        if lower in {"home", "go home", "press home"}:
            return [MobileAction(MobileActionType.KEY, {"key": "HOME"}, "Home")]
        if lower in {"back", "go back", "press back"}:
            return [MobileAction(MobileActionType.KEY, {"key": "BACK"}, "Back")]

        m = re.search(r"(?:tap|click|press)\s+(?:at\s+)?(\d+)\s*[,\s]\s*(\d+)", lower)
        if m:
            return [MobileAction(MobileActionType.TAP, {"x": int(m[1]), "y": int(m[2])}, "Tap")]

        if re.search(r"(?:tap|click)\s+(?:the\s+)?center", lower):
            return [MobileAction(MobileActionType.TAP, {"x": w // 2, "y": h // 2}, "Center tap")]

        if "swipe up" in lower:
            return [MobileAction(MobileActionType.SWIPE, {
                "x1": w // 2, "y1": int(h * 0.75), "x2": w // 2, "y2": int(h * 0.25), "duration_ms": 300,
            }, "Swipe up")]

        if "swipe down" in lower:
            return [MobileAction(MobileActionType.SWIPE, {
                "x1": w // 2, "y1": int(h * 0.25), "x2": w // 2, "y2": int(h * 0.75), "duration_ms": 300,
            }, "Swipe down")]

        m = re.search(r"(?:type|enter|input)\s+['\"]?(.+?)['\"]?$", original.strip(), re.I)
        if m:
            return [MobileAction(MobileActionType.TYPE, {"text": m.group(1).strip()}, "Type")]

        m = re.search(r"(?:open|launch|start)\s+(\w+)", lower)
        if m:
            name = m.group(1)
            return [MobileAction(MobileActionType.LAUNCH, {"package": APPS.get(name, name)}, f"Open {name}")]

        m = re.search(r"wait\s+(\d+)", lower)
        if m:
            ms = int(m.group(1)) * (1000 if "second" in lower else 1)
            return [MobileAction(MobileActionType.WAIT, {"milliseconds": ms}, "Wait")]

        raise PlannerError(
            f"Couldn't parse: '{original}'. Try 'tap 540 1200', 'open chrome', 'swipe up', "
            "'type hello', or set OPENAI_API_KEY for free-form AI."
        )

    async def _llm(self, instruction: str, w: int, h: int) -> ActionPlan:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": (
                    f"Control Android via ADB. Screen {w}x{h}. Return JSON with "
                    "reasoning (string) and actions (array of {action, params, description}). "
                    "Actions: tap, swipe, type, key, launch, screenshot, shell, wait."
                )},
                {"role": "user", "content": instruction},
            ],
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
        }
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

        async with aiohttp.ClientSession() as session:
            async with session.post(f"{self.base_url}/chat/completions", json=payload, headers=headers, timeout=60) as resp:
                body = await resp.text()
                if resp.status >= 400:
                    raise PlannerError(f"LLM error {resp.status}: {body}")
                data = json.loads(body)

        parsed = json.loads(data["choices"][0]["message"]["content"])
        actions = [
            MobileAction(MobileActionType(i["action"]), i.get("params", {}), i.get("description", ""))
            for i in parsed.get("actions", [])
        ]
        if not actions:
            raise PlannerError("LLM returned no actions")
        return ActionPlan(instruction, actions, str(parsed.get("reasoning", "")), "llm")
