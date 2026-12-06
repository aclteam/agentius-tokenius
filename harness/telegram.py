"""Telegram delivery for L7 invalid-plan notices."""

import http.client
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .failure import InvalidPlanNotice


class TelegramDeliveryError(RuntimeError):
    pass


class TelegramNotifier:
    def __init__(self, bot_token: str, chat_id: str, *, timeout: float = 10):
        if not bot_token or not chat_id:
            raise ValueError("Telegram bot token and chat ID are required")
        self._url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        self._chat_id = chat_id
        self._timeout = timeout

    def __call__(self, notice: InvalidPlanNotice) -> None:
        lines = [
            f"ATL rejected a plan for {notice.scenario_id}",
            f"Side: {notice.side}",
            f"Model: {notice.model_id}",
            *(f"- {error}" for error in notice.validation_errors),
        ]
        message = "\n".join(lines)
        # Leave room for UTF-16 surrogate pairs in Telegram's message limit.
        encoded = message.encode("utf-16-le", errors="replace")
        if len(encoded) > 8192:
            message = encoded[:8190].decode("utf-16-le", errors="ignore") + "…"
        request = Request(
            self._url,
            data=json.dumps({"chat_id": self._chat_id, "text": message}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self._timeout) as response:
                result = json.load(response)
        except HTTPError as error:
            error.close()
            raise TelegramDeliveryError(f"Telegram returned HTTP {error.code}") from None
        except (URLError, TimeoutError, http.client.HTTPException, ValueError):
            raise TelegramDeliveryError("Telegram request failed or returned an invalid response") from None
        if not isinstance(result, dict) or result.get("ok") is not True:
            raise TelegramDeliveryError("Telegram did not confirm delivery")
