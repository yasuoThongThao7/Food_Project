import json
import logging

import httpx

from app.adapters.ai_itinerary import SYSTEM_PROMPT, map_response
from app.config import settings
from app.core.errors import ApiError

logger = logging.getLogger(__name__)
MAX_RESPONSE_LOG_CHARS = 4000


def _error_detail(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return ""
    if not isinstance(body, dict) or not isinstance(body.get("error"), dict):
        return ""

    error = body["error"]
    detail = " | ".join(
        f"{field}={error[field]}"
        for field in ("code", "type", "message")
        if isinstance(error.get(field), str)
    )
    api_key = settings.deepseek_itinerary_key
    if api_key:
        detail = detail.replace(api_key, "[REDACTED]")
    return detail[:500]


def _request_body(payload: dict[str, object]) -> dict[str, object]:
    if not isinstance(payload.get("profile"), dict) or not isinstance(
        payload.get("candidates"), list
    ):
        raise ValueError("Invalid itinerary request")

    return {
        "model": settings.deepseek_itinerary_model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
            },
        ],
        "response_format": {"type": "json_object"},
        "stream": False,
    }


def _extract_plan(response: object) -> list[dict[str, object]]:
    if not isinstance(response, dict):
        raise ValueError("DeepSeek response must be an object")

    choices = response.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise ValueError("DeepSeek response has no choices")

    message = choices[0].get("message")
    if not isinstance(message, dict) or not isinstance(message.get("content"), str):
        raise ValueError("DeepSeek response has no message content")

    raw_content = message["content"]
    logged_content = json.dumps(
        raw_content[:MAX_RESPONSE_LOG_CHARS],
        ensure_ascii=False,
    )
    truncation_note = " [truncated]" if len(raw_content) > MAX_RESPONSE_LOG_CHARS else ""
    logger.info(
        "DeepSeek itinerary response content (%s chars): %s%s",
        len(raw_content),
        logged_content,
        truncation_note,
    )

    content = json.loads(raw_content)
    if not isinstance(content, dict):
        raise ValueError("DeepSeek itinerary content must be a JSON object")
    return map_response(content)


def generate_plan(payload: dict[str, object]) -> list[dict[str, object]]:
    try:
        with httpx.Client(timeout=settings.ai_itinerary_timeout_ms / 1000) as client:
            response = client.post(
                settings.deepseek_itinerary_url,
                json=_request_body(payload),
                headers={"Authorization": f"Bearer {settings.deepseek_itinerary_key}"},
            )
            response.raise_for_status()
            return _extract_plan(response.json())
    except httpx.HTTPStatusError as exc:
        detail = _error_detail(exc.response)
        logger.error(
            "DeepSeek itinerary request rejected: HTTP %s%s",
            exc.response.status_code,
            f" ({detail})" if detail else "",
        )
        raise ApiError(503, "AI_UNAVAILABLE", "Không thể tạo lịch trình lúc này") from exc
    except httpx.HTTPError as exc:
        logger.exception("DeepSeek itinerary network/timeout error (%s)", type(exc).__name__)
        raise ApiError(503, "AI_UNAVAILABLE", "Không thể tạo lịch trình lúc này") from exc
    except (json.JSONDecodeError, ValueError, TypeError, KeyError) as exc:
        logger.exception("DeepSeek itinerary response parsing failed (%s)", type(exc).__name__)
        raise ApiError(503, "AI_UNAVAILABLE", "Không thể tạo lịch trình lúc này") from exc
