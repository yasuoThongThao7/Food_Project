import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app.adapters import ai_itinerary, ai_search, deepseek_itinerary, groq_itinerary
from app.config import Settings
from app.core.errors import ApiError


class StubHandler(BaseHTTPRequestHandler):
    itinerary_request = None

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        request_body = self.rfile.read(length)
        if self.path == "/search":
            body = b'{"detections":[{"dish":"mi-quang","score":0.88}]}'
        elif self.path == "/unauthorized":
            body = b'{"error":{"code":"invalid_api_key","message":"Invalid API Key"}}'
            self.send_response(401)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        elif self.path.startswith("/deepseek-error-"):
            status = int(self.path.rsplit("-", 1)[1])
            code = "invalid_api_key" if status == 401 else "rate_limit_exceeded"
            body = json.dumps(
                {"error": {"code": code, "type": "provider_error", "message": "provider error"}}
            ).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        elif self.path == "/deepseek-empty":
            body = b'{"choices":[{"message":{"content":""}}]}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        else:
            StubHandler.itinerary_request = {
                "authorization": self.headers.get("Authorization"),
                "body": json.loads(request_body),
            }
            content = json.dumps(
                {"plan": [{"slot": "breakfast", "restaurantId": 1, "reason": "stub"}]}
            )
            body = json.dumps(
                {"choices": [{"message": {"content": content}}]}
            ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return


@pytest.fixture(scope="module")
def stub_server():
    server = HTTPServer(("127.0.0.1", 0), StubHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.mark.ai_adapters
def test_search_adapter_contract_against_local_stub(stub_server, monkeypatch):
    monkeypatch.setattr(ai_search.settings, "mock_ai", False)
    monkeypatch.setattr(ai_search.settings, "ai_search_url", stub_server + "/search")
    monkeypatch.setattr(ai_search.settings, "ai_search_key", "test-key")
    assert ai_search.detect_foods(b"image", "image/jpeg")[0]["label"] == "mi-quang"


@pytest.mark.ai_adapters
def test_search_map_response_accepts_alternate_field_names():
    mapped = ai_search.map_response(
        {"detections": [{"dish": "banh-xeo", "score": 0.75}]}
    )
    assert mapped == [{"label": "banh-xeo", "confidence": 0.75}]


@pytest.mark.ai_adapters
def test_itinerary_map_response_accepts_alternate_field_names():
    mapped = ai_itinerary.map_response(
        {"steps": [{"slot": "lunch", "restaurantId": 7, "reason": "stub"}]}
    )
    assert mapped[0]["restaurantId"] == 7


@pytest.mark.ai_adapters
def test_itinerary_adapter_contract_against_local_stub(stub_server, monkeypatch):
    monkeypatch.setattr(ai_itinerary.settings, "mock_ai", False)
    monkeypatch.setattr(ai_itinerary.settings, "ai_itinerary_provider", "groq")
    monkeypatch.setattr(ai_itinerary.settings, "ai_itinerary_url", stub_server + "/itinerary")
    monkeypatch.setattr(ai_itinerary.settings, "ai_itinerary_key", "test-key")
    monkeypatch.setattr(ai_itinerary.settings, "ai_itinerary_model", "test-model")
    plan = ai_itinerary.generate_plan(
        {
            "date": "2026-11-21",
            "slots": ["breakfast", "lunch", "snack", "dinner"],
            "profile": {
                "favFoods": [],
                "favRestaurantIds": [],
                "topRatedRestaurantIds": [],
                "recentSearchFoodIds": [],
                "avgPriceLevel": 2,
            },
            "candidates": [
                {
                    "id": 1,
                    "name": "Quán Ngon",
                    "district": "Hải Châu",
                    "priceLevel": 2,
                    "open": "06:00",
                    "close": "22:00",
                    "mealSlots": ["breakfast", "lunch", "snack", "dinner"],
                    "foods": ["Mì Quảng"],
                    "foodIds": [3],
                    "foodDetails": [{"id": 3, "name": "Mì Quảng", "price": 35000}],
                    "restaurant": {
                        "id": 1,
                        "name": "Quán Ngon",
                        "address": "1 Trần Phú",
                        "lat": 16.05,
                        "lng": 108.22,
                    },
                    "rating": 4.5,
                }
            ],
        }
    )
    assert plan[0]["slot"] == "breakfast"
    assert StubHandler.itinerary_request["authorization"] == "Bearer test-key"
    assert StubHandler.itinerary_request["body"]["model"] == "test-model"
    assert StubHandler.itinerary_request["body"]["response_format"] == {"type": "json_object"}
    user_message = StubHandler.itinerary_request["body"]["messages"][1]["content"]
    assert "foodIds" in user_message
    assert '"restaurant":{"id":1' in user_message
    assert '"foodDetails":[{"id":3' in user_message


def test_itinerary_adapter_requires_model_configuration(monkeypatch):
    monkeypatch.setattr(ai_itinerary.settings, "mock_ai", False)
    monkeypatch.setattr(ai_itinerary.settings, "ai_itinerary_provider", "groq")
    monkeypatch.setattr(ai_itinerary.settings, "ai_itinerary_url", "http://example.test")
    monkeypatch.setattr(ai_itinerary.settings, "ai_itinerary_key", "test-key")
    monkeypatch.setattr(ai_itinerary.settings, "ai_itinerary_model", "")
    with pytest.raises(ApiError) as exc_info:
        ai_itinerary.generate_plan({"profile": {}, "candidates": []})
    assert exc_info.value.code == "AI_UNAVAILABLE"


def test_deepseek_settings_default_to_official_endpoint_and_model(monkeypatch):
    for name in (
        "AI_ITINERARY_PROVIDER",
        "DEEPSEEK_API_KEY",
        "DEEPSEEK_MODEL",
        "AI_ITINERARY_DEEPSEEK_URL",
        "AI_ITINERARY_DEEPSEEK_KEY",
        "AI_ITINERARY_DEEPSEEK_MODEL",
    ):
        monkeypatch.delenv(name, raising=False)

    config = Settings(_env_file=None, secret_key="test-secret")

    assert config.ai_itinerary_provider == "deepseek"
    assert config.deepseek_itinerary_url == "https://api.deepseek.com/chat/completions"
    assert config.deepseek_itinerary_model == "deepseek-flash"


def test_deepseek_settings_prefer_direct_env_names_and_support_legacy_names(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "direct-key")
    monkeypatch.setenv("DEEPSEEK_MODEL", "direct-model")
    monkeypatch.setenv("AI_ITINERARY_DEEPSEEK_KEY", "legacy-key")
    monkeypatch.setenv("AI_ITINERARY_DEEPSEEK_MODEL", "legacy-model")

    config = Settings(_env_file=None, secret_key="test-secret")

    assert config.deepseek_itinerary_key == "direct-key"
    assert config.deepseek_itinerary_model == "direct-model"

    monkeypatch.delenv("DEEPSEEK_API_KEY")
    monkeypatch.delenv("DEEPSEEK_MODEL")
    config = Settings(_env_file=None, secret_key="test-secret")

    assert config.deepseek_itinerary_key == "legacy-key"
    assert config.deepseek_itinerary_model == "legacy-model"


@pytest.mark.parametrize(
    ("configured_url", "expected_url"),
    [
        ("https://api.deepseek.com", "https://api.deepseek.com/chat/completions"),
        ("https://api.deepseek.com/", "https://api.deepseek.com/chat/completions"),
        (
            "https://api.deepseek.com/chat/completions",
            "https://api.deepseek.com/chat/completions",
        ),
    ],
)
def test_deepseek_settings_accept_openai_base_or_full_url(configured_url, expected_url):
    config = Settings(
        _env_file=None,
        secret_key="test-secret",
        ai_itinerary_deepseek_url=configured_url,
    )

    assert config.deepseek_itinerary_url == expected_url


@pytest.mark.ai_adapters
def test_deepseek_itinerary_provider_dispatches_and_maps_response(
    stub_server, monkeypatch, caplog
):
    monkeypatch.setattr(ai_itinerary.settings, "mock_ai", False)
    monkeypatch.setattr(ai_itinerary.settings, "ai_itinerary_provider", "deepseek")
    monkeypatch.setattr(
        ai_itinerary.settings,
        "ai_itinerary_deepseek_url",
        stub_server + "/deepseek",
    )
    monkeypatch.setattr(ai_itinerary.settings, "ai_itinerary_deepseek_key", "deepseek-test-key")
    monkeypatch.setattr(
        ai_itinerary.settings, "ai_itinerary_deepseek_model", "deepseek-test-model"
    )
    monkeypatch.setattr(ai_itinerary.settings, "deepseek_api_key", "")
    monkeypatch.setattr(ai_itinerary.settings, "deepseek_model", "")
    monkeypatch.setattr(ai_itinerary.settings, "ai_itinerary_url", "http://unused-groq.invalid")
    monkeypatch.setattr(ai_itinerary.settings, "ai_itinerary_key", "unused-groq-key")
    monkeypatch.setattr(ai_itinerary.settings, "ai_itinerary_model", "unused-groq-model")
    original_client = deepseek_itinerary.httpx.Client
    configured_timeouts = []

    def record_timeout(*args, **kwargs):
        configured_timeouts.append(kwargs["timeout"])
        return original_client(*args, **kwargs)

    monkeypatch.setattr(deepseek_itinerary.httpx, "Client", record_timeout)

    with caplog.at_level(logging.INFO):
        plan = ai_itinerary.generate_plan(
            {
                "date": "2026-11-21",
                "slots": ["breakfast"],
                "profile": {},
                "candidates": [{"id": 1}],
            }
        )

    assert plan[0]["restaurantId"] == 1
    assert "DeepSeek itinerary response content" in caplog.text
    assert "restaurantId" in caplog.text
    assert configured_timeouts == [120]
    assert StubHandler.itinerary_request["authorization"] == "Bearer deepseek-test-key"
    assert StubHandler.itinerary_request["body"]["model"] == "deepseek-test-model"
    assert StubHandler.itinerary_request["body"]["response_format"] == {"type": "json_object"}


def test_deepseek_itinerary_requires_api_key(monkeypatch):
    monkeypatch.setattr(ai_itinerary.settings, "mock_ai", False)
    monkeypatch.setattr(ai_itinerary.settings, "ai_itinerary_provider", "deepseek")
    monkeypatch.setattr(ai_itinerary.settings, "deepseek_api_key", "")
    monkeypatch.setattr(ai_itinerary.settings, "ai_itinerary_deepseek_key", "")

    with pytest.raises(ApiError) as exc_info:
        ai_itinerary.generate_plan({"profile": {}, "candidates": []})

    assert exc_info.value.code == "AI_UNAVAILABLE"


@pytest.mark.parametrize("status", [401, 429])
def test_deepseek_http_errors_are_safe_and_map_to_ai_unavailable(
    stub_server, monkeypatch, caplog, status
):
    secret = "deepseek-test-secret"
    monkeypatch.setattr(
        deepseek_itinerary.settings,
        "ai_itinerary_deepseek_url",
        f"{stub_server}/deepseek-error-{status}",
    )
    monkeypatch.setattr(deepseek_itinerary.settings, "deepseek_api_key", secret)
    monkeypatch.setattr(deepseek_itinerary.settings, "ai_itinerary_deepseek_key", "")

    with caplog.at_level(logging.ERROR), pytest.raises(ApiError) as exc_info:
        deepseek_itinerary.generate_plan({"profile": {}, "candidates": []})

    assert exc_info.value.code == "AI_UNAVAILABLE"
    assert f"HTTP {status}" in caplog.text
    assert "provider error" in caplog.text
    assert secret not in caplog.text


def test_deepseek_empty_content_maps_to_ai_unavailable(stub_server, monkeypatch):
    monkeypatch.setattr(
        deepseek_itinerary.settings,
        "ai_itinerary_deepseek_url",
        stub_server + "/deepseek-empty",
    )
    monkeypatch.setattr(deepseek_itinerary.settings, "deepseek_api_key", "test-key")
    monkeypatch.setattr(deepseek_itinerary.settings, "ai_itinerary_deepseek_key", "")

    with pytest.raises(ApiError) as exc_info:
        deepseek_itinerary.generate_plan({"profile": {}, "candidates": []})

    assert exc_info.value.code == "AI_UNAVAILABLE"


def test_itinerary_adapter_rejects_unknown_provider(monkeypatch):
    monkeypatch.setattr(ai_itinerary.settings, "mock_ai", False)
    monkeypatch.setattr(ai_itinerary.settings, "ai_itinerary_provider", "unknown")
    with pytest.raises(ApiError) as exc_info:
        ai_itinerary.generate_plan({"profile": {}, "candidates": []})
    assert exc_info.value.code == "AI_UNAVAILABLE"


@pytest.mark.ai_adapters
def test_groq_http_error_is_logged_without_logging_api_key(stub_server, monkeypatch, caplog):
    monkeypatch.setattr(groq_itinerary.settings, "ai_itinerary_url", stub_server + "/unauthorized")
    monkeypatch.setattr(groq_itinerary.settings, "ai_itinerary_key", "test-secret")
    monkeypatch.setattr(groq_itinerary.settings, "ai_itinerary_model", "test-model")

    with caplog.at_level(logging.ERROR), pytest.raises(ApiError) as exc_info:
        groq_itinerary.generate_plan({"profile": {}, "candidates": []})

    assert exc_info.value.code == "AI_UNAVAILABLE"
    assert "HTTP 401" in caplog.text
    assert "invalid_api_key" in caplog.text
    assert "Invalid API Key" in caplog.text
    assert "test-secret" not in caplog.text
