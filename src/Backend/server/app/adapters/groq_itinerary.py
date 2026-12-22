import json
import logging

import httpx

from app.config import settings
from app.core.errors import ApiError
from app.adapters.ai_itinerary import SYSTEM_PROMPT, map_response

logger = logging.getLogger(__name__)


def _request_body(payload: dict[str, object]) -> dict[str, object]:
    profile = payload.get("profile")
    candidates = payload.get("candidates")
    if not isinstance(profile, dict) or not isinstance(candidates, list):
        raise ValueError("Invalid itinerary request")

    return {
        "model": settings.ai_itinerary_model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
            },
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.2,
        "stream": False,
    }


def _extract_plan(response: object) -> list[dict[str, object]]:
    if not isinstance(response, dict):
        raise ValueError("Groq response must be an object")

    choices = response.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise ValueError("Groq response has no choices")

    message = choices[0].get("message")
    if not isinstance(message, dict) or not isinstance(message.get("content"), str):
        raise ValueError("Groq response has no message content")

    content = json.loads(message["content"])
    if not isinstance(content, dict):
        raise ValueError("Groq itinerary content must be a JSON object")

    return map_response(content)


def generate_plan(payload: dict[str, object]) -> list[dict[str, object]]:
    try:
        with httpx.Client(timeout=settings.ai_timeout_ms / 1000) as client:
            response = client.post(
                settings.ai_itinerary_url,
                json=_request_body(payload),
                headers={"Authorization": f"Bearer {settings.ai_itinerary_key}"},
            )
            response.raise_for_status()
            return _extract_plan(response.json())
    except httpx.HTTPStatusError as exc:
        detail = ""
        try:
            body = exc.response.json()
        except ValueError:
            body = None
        if isinstance(body, dict) and isinstance(body.get("error"), dict):
            provider_error = body["error"]
            detail = " | ".join(
                f"{field}={provider_error[field]}"
                for field in ("code", "type", "message")
                if isinstance(provider_error.get(field), str)
            )[:500]
        logger.error(
            "Groq itinerary request rejected: HTTP %s%s",
            exc.response.status_code,
            f" ({detail})" if detail else "",
        )
        raise ApiError(503, "AI_UNAVAILABLE", "Không thể tạo lịch trình lúc này") from exc
    except httpx.HTTPError as exc:
        logger.exception("Groq itinerary network/timeout error (%s)", type(exc).__name__)
        raise ApiError(503, "AI_UNAVAILABLE", "Không thể tạo lịch trình lúc này") from exc
    except (json.JSONDecodeError, ValueError, TypeError, KeyError) as exc:
        logger.exception("Groq itinerary response parsing failed (%s): %s", type(exc).__name__, exc)
        raise ApiError(503, "AI_UNAVAILABLE", "Không thể tạo lịch trình lúc này") from exc
