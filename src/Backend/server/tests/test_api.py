from datetime import date, timedelta

from sqlalchemy import select

from app.adapters import ai_itinerary, ai_search, osm_itinerary
from app.config import Settings, settings
from app.db import get_db
from app.models import Itinerary, Restaurant, RestaurantFood, Review, User
from app.routers import api as api_module
from app.routers.api import _ai_plan_validation_error, _groq_candidate, _groq_candidates
from app.services.itinerary_fallback import SLOTS
from tests.conftest import token


def auth(token_value):
    return {"Authorization": f"Bearer {token_value}"}


def test_groq_candidate_payload_is_capped_and_balanced_by_slot():
    candidates = []
    for slot, (start, end, _) in SLOTS.items():
        for index in range(4):
            candidates.append(
                {
                    "id": len(candidates) + 1,
                    "mealSlots": [slot],
                    "open": start,
                    "close": end,
                }
            )

    selected = _groq_candidates(candidates)
    assert len(selected) == 9
    assert {
        slot: sum(slot in candidate["mealSlots"] for candidate in selected)
        for slot in SLOTS
    } == {slot: 3 for slot in SLOTS}


def test_groq_candidate_payload_trims_long_descriptions_without_changing_snapshot():
    candidate = {
        "id": 7,
        "restaurant": {
            "id": 7,
            "name": "Quán Ngon",
            "address": "1 Trần Phú",
            "district": "Hải Châu",
            "lat": 16.05,
            "lng": 108.22,
            "openTime": "10:00",
            "closeTime": "16:00",
            "priceLevel": 2,
            "mealSlots": ["breakfast", "lunch", "snack", "dinner"],
            "ratingAvg": 4.5,
            "description": "r" * 1000,
            "imageUrl": "https://example.test/restaurant.jpg",
        },
        "foodDetails": [
            {
                "id": 3,
                "name": "Mì Quảng",
                "category": "noodle",
                "description": "f" * 1000,
                "price": 35000,
                "isSignature": True,
                "imageUrl": "https://example.test/food.jpg",
            }
        ],
        "foodIds": [3],
        "mealSlots": ["breakfast", "lunch", "snack", "dinner"],
        "open": "10:00",
        "close": "16:00",
        "rating": 4.5,
        "isFav": False,
        "rated": False,
        "matchesSearch": False,
    }

    compact = _groq_candidate(candidate)
    assert len(compact["restaurant"]["description"]) < len(candidate["restaurant"]["description"])
    assert len(compact["foodDetails"][0]["description"]) < len(
        candidate["foodDetails"][0]["description"]
    )
    assert compact["eligibleSlots"] == ["lunch", "snack", "dinner"]
    assert candidate["restaurant"]["description"] == "r" * 1000
    assert candidate["foodDetails"][0]["description"] == "f" * 1000


def test_ai_plan_validation_ignores_opening_hours_and_validates_slots():
    candidate = {
        "id": 18,
        "mealSlots": ["lunch", "snack", "dinner"],
        "open": "10:00",
        "close": "16:00",
        "foodIds": [18],
    }
    plan = [
        {"slot": "lunch", "restaurantId": 2, "reason": "lunch"},
        {"slot": "snack", "restaurantId": 18, "foodId": 18, "reason": "snack"},
        {"slot": "dinner", "restaurantId": 4, "reason": "dinner"},
    ]
    candidates = [
        {"id": 2, "mealSlots": ["lunch"], "open": "10:00", "close": "14:00", "foodIds": []},
        candidate,
        {"id": 4, "mealSlots": ["dinner"], "open": "17:00", "close": "20:00", "foodIds": []},
    ]

    assert _ai_plan_validation_error(plan, candidates) is None


def test_fallback_itinerary_picks_food_for_lunch_dinner_and_drinks_for_snack():
    from app.services.itinerary_fallback import build_fallback

    payload = {
        "profile": {"prioritizeNearby": True},
        "candidates": [
            {
                "id": -1,
                "name": "Highlands Coffee",
                "mealSlots": ["snack"],
                "distanceFromAddressKm": 0.1,
                "restaurant": {"id": -1, "name": "Highlands Coffee", "amenity": "cafe"},
                "foodIds": [],
            },
            {
                "id": -2,
                "name": "The Coffee House",
                "mealSlots": ["snack"],
                "distanceFromAddressKm": 0.2,
                "restaurant": {"id": -2, "name": "The Coffee House", "amenity": "cafe"},
                "foodIds": [],
            },
            {
                "id": -3,
                "name": "Quán Mì Quảng Ngon",
                "mealSlots": ["lunch", "dinner", "snack"],
                "distanceFromAddressKm": 0.6,
                "restaurant": {"id": -3, "name": "Quán Mì Quảng Ngon", "amenity": "restaurant"},
                "foodIds": [],
            },
            {
                "id": -4,
                "name": "Bún Chả Cá Đà Nẵng",
                "mealSlots": ["lunch", "dinner", "snack"],
                "distanceFromAddressKm": 0.8,
                "restaurant": {"id": -4, "name": "Bún Chả Cá Đà Nẵng", "amenity": "restaurant"},
                "foodIds": [],
            },
        ],
    }

    plan = build_fallback(payload)
    by_slot = {item["slot"]: item["restaurantId"] for item in plan}
    assert list(by_slot.keys()) == ["lunch", "snack", "dinner"]
    assert by_slot["lunch"] == -3
    assert by_slot["snack"] == -1
    assert by_slot["dinner"] == -4


def test_osm_place_keeps_unavailable_business_details_unknown():
    place = osm_itinerary._place(
        {
            "type": "node",
            "id": 123,
            "lat": 16.05,
            "lon": 108.22,
            "tags": {
                "name": "Quán OSM",
                "amenity": "restaurant",
                "addr:street": "Trần Phú",
                "opening_hours": "Mo-Su 06:00-21:00",
            },
        }
    )

    assert place is not None
    assert place["address"] == "Trần Phú"
    assert place["openTime"] == "06:00"
    assert place["closeTime"] == "21:00"
    assert place["priceLevel"] is None
    assert place["ratingAvg"] is None
    assert place["hoursKnown"] is True
    assert place["osmUrl"] == "https://www.openstreetmap.org/node/123"


def test_osm_search_uses_overpass_and_parses_candidates(monkeypatch):
    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "elements": [
                    {
                        "type": "node",
                        "id": 321,
                        "lat": 16.05,
                        "lon": 108.22,
                        "tags": {"name": "Quán kiểm thử", "amenity": "restaurant"},
                    }
                ]
            }

    request = {}

    def post(url, **kwargs):
        request.update(url=url, **kwargs)
        return Response()

    monkeypatch.setattr(osm_itinerary.httpx, "post", post)
    monkeypatch.setattr(osm_itinerary, "_cached_places", None)
    places = osm_itinerary.search_restaurants()

    assert len(places) == 1
    assert places[0]["osmId"] == 321
    assert "around:12000" in request["data"]["data"]
    assert request["headers"]["User-Agent"] == settings.osm_user_agent


def test_osm_search_uses_nominatim_when_overpass_times_out(monkeypatch):
    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return [
                {
                    "type": "restaurant",
                    "osm_type": "node",
                    "osm_id": 456,
                    "name": "Quán Nominatim",
                    "lat": "16.05",
                    "lon": "108.22",
                    "address": {
                        "house_number": "12",
                        "road": "Trần Phú",
                        "city_district": "Hải Châu",
                    },
                    "extratags": {"cuisine": "vietnamese"},
                }
            ]

    def fail_overpass(*args, **kwargs):
        raise osm_itinerary.httpx.ReadTimeout("test timeout")

    monkeypatch.setattr(osm_itinerary.httpx, "post", fail_overpass)
    monkeypatch.setattr(osm_itinerary.httpx, "get", lambda *args, **kwargs: Response())
    monkeypatch.setattr(osm_itinerary, "_cached_places", None)
    places = osm_itinerary.search_restaurants()

    assert len(places) == 1
    assert places[0]["name"] == "Quán Nominatim"
    assert places[0]["address"] == "12, Trần Phú, Hải Châu"
    assert places[0]["district"] == "Hải Châu"


def test_wikimedia_image_includes_credit_and_license(monkeypatch):
    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "query": {
                    "pages": [
                        {
                            "imageinfo": [
                                {
                                    "thumburl": "https://commons.example.test/photo.jpg",
                                    "descriptionurl": "https://commons.example.test/file",
                                    "extmetadata": {
                                        "Artist": {"value": "<a>Photographer</a>"},
                                        "LicenseShortName": {"value": "CC BY-SA 4.0"},
                                    },
                                }
                            ]
                        }
                    ]
                }
            }

    monkeypatch.setattr(osm_itinerary.httpx, "get", lambda *args, **kwargs: Response())
    image = osm_itinerary._commons_image("Quán kiểm thử", "Hải Châu")

    assert image == {
        "imageUrl": "https://commons.example.test/photo.jpg",
        "imageSourceUrl": "https://commons.example.test/file",
        "imageAttribution": "Photographer · CC BY-SA 4.0",
    }


def test_osm_itinerary_source_is_disabled_by_default():
    assert Settings(_env_file=None).ai_itinerary_use_backend_data is False


def test_itinerary_uses_osm_candidates_without_inserting_restaurants(client, monkeypatch):
    jwt = token(client)
    monkeypatch.setattr(settings, "ai_itinerary_use_backend_data", False)
    places = [
        osm_itinerary._place(
            {
                "type": "node",
                "id": index,
                "lat": 16.05 + index / 1000,
                "lon": 108.22,
                "tags": {"name": f"Quán OSM {index}", "amenity": "restaurant"},
            }
        )
        for index in range(1, 5)
    ]
    origins = []

    def search(origin=None):
        origins.append(origin)
        return places

    monkeypatch.setattr(api_module, "_geocode", lambda address: (16.05, 108.22))
    monkeypatch.setattr(osm_itinerary, "search_restaurants", search)
    monkeypatch.setattr(osm_itinerary, "add_commons_images", lambda plan: None)
    captured_payload = {}

    def valid_plan(payload):
        captured_payload.update(payload)
        return [
            {"slot": slot, "restaurantId": candidate["id"], "reason": "Quán địa phương."}
            for slot, candidate in zip(SLOTS, payload["candidates"][: len(SLOTS)], strict=True)
        ]

    monkeypatch.setattr(ai_itinerary, "generate_plan", valid_plan)
    before_count = client.get("/restaurants").json()["meta"]["total"]
    response = client.post(
        "/itinerary/generate",
        headers=auth(jwt),
        json={
            "date": (date.today() + timedelta(days=30)).isoformat(),
            "nearbyAddress": "12 Le Duan, Da Nang",
        },
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert origins == [(16.05, 108.22)]
    assert len(captured_payload["candidates"]) == 4
    assert captured_payload["prioritizeNearby"] is True
    assert all("distanceFromAddressKm" in row for row in captured_payload["candidates"])
    assert "12 Le Duan, Da Nang" not in str(captured_payload)
    assert all(not candidate["foodDetails"] for candidate in captured_payload["candidates"])
    assert data["plan"][0]["restaurant"]["source"] == "OPENSTREETMAP"
    assert data["plan"][0]["restaurant"]["priceLevel"] is None
    assert "distanceFromAddressKm" not in str(data["plan"])
    assert data["plan"][0]["restaurant"]["googleImageSearchUrl"].startswith(
        "https://www.google.com/search?"
    )
    assert client.get("/restaurants").json()["meta"]["total"] == before_count


def test_osm_failure_does_not_fall_back_to_database_candidates(client, monkeypatch):
    jwt = token(client)
    monkeypatch.setattr(settings, "ai_itinerary_use_backend_data", False)

    def fail_search(origin=None):
        raise osm_itinerary.OSMDataError("OSM unavailable")

    monkeypatch.setattr(osm_itinerary, "search_restaurants", fail_search)
    response = client.post(
        "/itinerary/generate",
        headers=auth(jwt),
        json={"date": (date.today() + timedelta(days=31)).isoformat()},
    )

    assert response.status_code == 503
    assert response.json()["error"]["message"] == "OSM unavailable"


def test_register_login_and_validation_envelope(client):
    invalid = client.post(
        "/auth/register", json={"email": "new@example.com", "password": "short", "name": "New"}
    )
    assert invalid.status_code == 400
    assert invalid.json()["error"]["code"] == "VALIDATION"
    registered = client.post(
        "/auth/register",
        json={"email": "new@example.com", "password": "long-password", "name": "New"},
    )
    assert registered.status_code == 200
    assert registered.json()["data"]["user"]["email"] == "new@example.com"
    assert (
        client.post(
            "/auth/login", json={"email": "new@example.com", "password": "bad-pass"}
        ).status_code
        == 401
    )


def test_auth_rechecks_banned_status(client):
    jwt = token(client)
    with next(client.app.dependency_overrides[get_db]()) as db:
        user = db.scalar(select(User).where(User.email == "user@example.com"))
        user.is_banned, user.ban_reason = True, "Vi phạm quy định"
        db.commit()
    response = client.get("/auth/me", headers=auth(jwt))
    assert response.status_code == 403
    assert "Vi phạm quy định" in response.json()["error"]["message"]


def test_public_food_restaurant_articles_and_missing_items(client):
    health = client.get("/health").json()
    assert health["data"] == {"status": "ok"}
    assert client.get("/api/health").json() == health
    assert "meta" not in health
    assert client.get("/foods").json()["meta"]["total"] == 1
    assert client.get("/foods?limit=0").status_code == 400
    assert client.get(f"/foods/{client.food_id}").status_code == 200
    assert client.get("/foods/9999").status_code == 404
    assert client.get("/restaurants").status_code == 200
    assert client.get("/restaurants?sort=unknown").status_code == 400
    assert client.get(f"/restaurants/{client.restaurant_id}").json()["data"]["isFavorite"] is False
    assert client.get("/restaurants/9999").status_code == 404
    assert client.get("/restaurants/9999/reviews").status_code == 404
    assert client.get("/articles").status_code == 200
    assert client.get("/articles?limit=0").status_code == 400
    assert client.get("/articles/missing").status_code == 404
    wrong_method = client.post("/health")
    assert wrong_method.status_code == 405
    assert wrong_method.json()["ok"] is False


def test_search_image_maps_labels_and_unmatched(client, monkeypatch):
    monkeypatch.setattr(
        ai_search,
        "detect_foods",
        lambda data, mime: [
            {"label": "mi-quang", "confidence": 0.9},
            {"label": "unknown", "confidence": 0.7},
        ],
    )
    response = client.post(
        "/search/image", files={"image": ("food.png", b"\x89PNG\r\n\x1a\nphoto", "image/png")}
    )
    assert response.status_code == 200
    assert response.json()["data"]["foods"][0]["food"]["slug"] == "mi-quang"
    assert response.json()["data"]["unmatched"] == ["unknown"]
    invalid = client.post("/search/image", files={"image": ("bad.png", b"nope", "image/png")})
    assert invalid.status_code == 400


def test_history_and_favorites(client):
    jwt = token(client)
    assert client.get("/auth/me", headers=auth(jwt)).json()["data"]["email"] == "user@example.com"
    response = client.post(
        "/search/image",
        headers=auth(jwt),
        files={"image": ("x.png", b"\x89PNG\r\n\x1a\nx", "image/png")},
    )
    assert response.status_code == 200
    assert client.get("/search/history", headers=auth(jwt)).status_code == 200
    assert client.delete("/search/history", headers=auth(jwt)).status_code == 200
    assert (
        client.post(
            "/favorites", headers=auth(jwt), json={"targetType": "FOOD", "targetId": client.food_id}
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/favorites",
            headers=auth(jwt),
            json={"targetType": "INVALID", "targetId": client.food_id},
        ).status_code
        == 400
    )
    assert len(client.get("/favorites", headers=auth(jwt)).json()["data"]["foods"]) == 1
    assert client.delete(f"/favorites/FOOD/{client.food_id}", headers=auth(jwt)).status_code == 200
    assert client.delete(f"/favorites/FOOD/{client.food_id}", headers=auth(jwt)).status_code == 404


def test_review_upsert_recalculates_aggregate(client):
    jwt = token(client)
    path = f"/restaurants/{client.restaurant_id}/reviews"
    assert (
        client.post(path, headers=auth(jwt), json={"rating": 6, "comment": "bad"}).status_code
        == 400
    )
    first = client.post(path, headers=auth(jwt), json={"rating": 3, "comment": "Ổn"})
    assert first.status_code == 200
    second = client.post(path, headers=auth(jwt), json={"rating": 5, "comment": "Rất ngon"})
    assert second.json()["data"]["id"] == first.json()["data"]["id"]
    assert client.get(path).json()["meta"]["total"] == 1
    with next(client.app.dependency_overrides[get_db]()) as db:
        review_count = len(db.scalars(select(Review)).all())
        assert review_count == 1
        restaurant = db.get(Restaurant, client.restaurant_id)
        assert restaurant.rating_avg == 5
        assert restaurant.rating_count == 1


def test_itinerary_invalid_ai_falls_back_and_cache_does_not_call_again(client, monkeypatch):
    jwt = token(client)
    calls = []

    def invalid(payload):
        calls.append(payload)
        return [{"slot": "lunch", "restaurantId": -1, "reason": "invalid"}]

    monkeypatch.setattr(ai_itinerary, "generate_plan", invalid)
    day = (date.today() + timedelta(days=1)).isoformat()
    first = client.post("/itinerary/generate", headers=auth(jwt), json={"date": day})
    second = client.post("/itinerary/generate", headers=auth(jwt), json={"date": day})
    assert first.status_code == 200
    assert first.json()["data"]["source"] == "FALLBACK"
    assert second.json()["data"]["id"] == first.json()["data"]["id"]
    assert len(calls) == 1
    regenerated = client.post(
        "/itinerary/generate",
        headers=auth(jwt),
        json={"date": day, "forceNew": True},
    )
    assert regenerated.status_code == 200
    assert regenerated.json()["data"]["id"] != first.json()["data"]["id"]
    assert len(calls) == 2
    assert client.get("/itinerary", headers=auth(jwt)).status_code == 200
    assert (
        client.get(f"/itinerary/{first.json()['data']['id']}", headers=auth(jwt)).status_code == 200
    )
    assert client.get("/itinerary/9999", headers=auth(jwt)).status_code == 404
    second_token = client.post(
        "/auth/register",
        json={"email": "other@example.com", "password": "password-123", "name": "Other"},
    ).json()["data"]["token"]
    assert (
        client.get(
            f"/itinerary/{first.json()['data']['id']}", headers=auth(second_token)
        ).status_code
        == 403
    )


def test_itinerary_returns_and_stores_candidate_snapshots(client, monkeypatch):
    jwt = token(client)
    with next(client.app.dependency_overrides[get_db]()) as db:
        for index in range(3):
            restaurant = Restaurant(
                slug=f"snapshot-quan-{index}",
                name=f"Quán Snapshot {index}",
                address=f"{index + 2} Trần Phú",
                district="Hải Châu",
                lat=16.05,
                lng=108.22,
                open_time="05:00",
                close_time="23:00",
                meal_slots="breakfast,lunch,snack,dinner",
                rating_avg=4.2 + index / 10,
            )
            db.add(restaurant)
            db.flush()
            db.add(
                RestaurantFood(
                    restaurant_id=restaurant.id,
                    food_id=client.food_id,
                    price=35000,
                    is_signature=True,
                )
            )
        db.commit()

    captured_payload = {}

    def valid_plan(payload):
        captured_payload.update(payload)
        candidates = payload["candidates"][:3]
        return [
            {
                "slot": slot,
                "restaurantId": candidate["id"],
                "foodId": candidate["foodDetails"][0]["id"],
                "reason": "Được chọn theo sở thích.",
            }
            for slot, candidate in zip(
                ("lunch", "snack", "dinner"), candidates, strict=True
            )
        ]

    monkeypatch.setattr(ai_itinerary, "generate_plan", valid_plan)
    day = (date.today() + timedelta(days=3)).isoformat()
    response = client.post("/itinerary/generate", headers=auth(jwt), json={"date": day})
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["source"] == "AI"
    assert len(data["plan"]) == 3
    assert len(captured_payload["candidates"]) <= 12
    first_stop = data["plan"][0]
    sent_candidate = next(
        row for row in captured_payload["candidates"] if row["id"] == first_stop["restaurant"]["id"]
    )
    assert sent_candidate["restaurant"]["address"] == first_stop["restaurant"]["address"]
    assert sent_candidate["foodDetails"][0]["price"] == first_stop["food"]["price"]

    with next(client.app.dependency_overrides[get_db]()) as db:
        itinerary = db.get(Itinerary, data["id"])
        stored_name = itinerary.plan_json[0]["restaurant"]["name"]
        restaurant = db.get(Restaurant, itinerary.plan_json[0]["restaurant"]["id"])
        restaurant.name = "Tên SQL đã đổi"
        db.commit()
    reread = client.get(f"/itinerary/{data['id']}", headers=auth(jwt))
    assert reread.status_code == 200
    assert reread.json()["data"]["plan"][0]["restaurant"]["name"] == stored_name


def test_nearby_address_is_opt_in_and_only_distance_reaches_ai(client, monkeypatch):
    jwt = token(client)
    monkeypatch.setattr(settings, "ai_itinerary_use_backend_data", True)
    origin = (16.05, 108.22)
    with next(client.app.dependency_overrides[get_db]()) as db:
        for index, latitude in enumerate((16.051, 16.06, 16.08)):
            db.add(
                Restaurant(
                    slug=f"nearby-quan-{index}",
                    name=f"Quán gần {index}",
                    address=f"{index + 2} Trần Phú",
                    district="Hải Châu",
                    lat=latitude,
                    lng=108.22,
                    open_time="05:00",
                    close_time="23:00",
                    meal_slots="breakfast,lunch,snack,dinner",
                    rating_avg=4.0,
                )
            )
        db.commit()

    addresses = []

    def geocode(address):
        addresses.append(address)
        return origin

    monkeypatch.setattr(api_module, "_geocode", geocode)
    captured_payloads = []

    def valid_plan(payload):
        captured_payloads.append(payload)
        return [
            {"slot": slot, "restaurantId": candidate["id"], "reason": "Quán phù hợp."}
            for slot, candidate in zip(SLOTS, payload["candidates"][: len(SLOTS)], strict=True)
        ]

    monkeypatch.setattr(ai_itinerary, "generate_plan", valid_plan)
    day_without_address = (date.today() + timedelta(days=40)).isoformat()
    without_address = client.post(
        "/itinerary/generate", headers=auth(jwt), json={"date": day_without_address}
    )
    assert without_address.status_code == 200
    assert addresses == []
    assert captured_payloads[0]["prioritizeNearby"] is False
    assert all("distanceFromAddressKm" not in row for row in captured_payloads[0]["candidates"])

    private_address = "12 Le Duan, Da Nang"
    day_with_address = (date.today() + timedelta(days=41)).isoformat()
    with_address = client.post(
        "/itinerary/generate",
        headers=auth(jwt),
        json={"date": day_with_address, "nearbyAddress": private_address},
    )
    assert with_address.status_code == 200
    payload = captured_payloads[1]
    assert addresses == [private_address]
    assert payload["prioritizeNearby"] is True
    assert payload["profile"]["prioritizeNearby"] is True
    assert private_address not in str(payload)
    distances = [row["distanceFromAddressKm"] for row in payload["candidates"]]
    assert distances == sorted(distances)
    assert payload["candidates"][0]["id"] == client.restaurant_id
    assert "distanceFromAddressKm" not in str(with_address.json()["data"]["plan"])

    monkeypatch.setattr(ai_itinerary, "generate_plan", lambda payload: [])
    fallback = client.post(
        "/itinerary/generate",
        headers=auth(jwt),
        json={
            "date": (date.today() + timedelta(days=42)).isoformat(),
            "nearbyAddress": private_address,
        },
    )
    assert fallback.status_code == 200
    assert fallback.json()["data"]["source"] == "FALLBACK"
    fallback_ids = [stop["restaurant"]["id"] for stop in fallback.json()["data"]["plan"]]
    assert fallback_ids == [row["id"] for row in payload["candidates"][: len(SLOTS)]]


def test_itinerary_deletion_is_owner_scoped(client, monkeypatch):
    jwt = token(client)
    monkeypatch.setattr(ai_itinerary, "generate_plan", lambda payload: [])
    other_token = client.post(
        "/auth/register",
        json={"email": "itinerary-owner@example.com", "password": "password-123", "name": "Other"},
    ).json()["data"]["token"]
    own_ids = []
    for offset in (50, 51):
        response = client.post(
            "/itinerary/generate",
            headers=auth(jwt),
            json={"date": (date.today() + timedelta(days=offset)).isoformat()},
        )
        assert response.status_code == 200
        own_ids.append(response.json()["data"]["id"])
    other = client.post(
        "/itinerary/generate",
        headers=auth(other_token),
        json={"date": (date.today() + timedelta(days=52)).isoformat()},
    )
    assert other.status_code == 200
    other_id = other.json()["data"]["id"]

    forbidden = client.delete(f"/itinerary/{other_id}", headers=auth(jwt))
    assert forbidden.status_code == 403
    removed = client.delete(f"/itinerary/{own_ids[0]}", headers=auth(jwt))
    assert removed.status_code == 200
    assert removed.json()["data"] == {"deleted": True}
    assert client.get(f"/itinerary/{own_ids[0]}", headers=auth(jwt)).status_code == 404

    bulk = client.delete("/itinerary", headers=auth(jwt))
    assert bulk.status_code == 200
    assert bulk.json()["data"] == {"deletedCount": 1}
    assert client.get("/itinerary", headers=auth(jwt)).json()["data"] == []
    assert client.get(f"/itinerary/{other_id}", headers=auth(other_token)).status_code == 200


def test_itinerary_still_reads_legacy_id_plans(client):
    jwt = token(client)
    with next(client.app.dependency_overrides[get_db]()) as db:
        itinerary = Itinerary(
            user_id=client.user_id,
            date=(date.today() - timedelta(days=1)).isoformat(),
            plan_json=[
                {
                    "slot": "breakfast",
                    "restaurantId": client.restaurant_id,
                    "foodId": client.food_id,
                    "reason": "Lịch trình cũ.",
                }
            ],
            source="AI",
            input_hash="legacy-itinerary",
        )
        db.add(itinerary)
        db.commit()
        db.refresh(itinerary)
        itinerary_id = itinerary.id

    response = client.get(f"/itinerary/{itinerary_id}", headers=auth(jwt))
    assert response.status_code == 200
    assert response.json()["data"]["plan"][0]["restaurant"]["id"] == client.restaurant_id
    assert response.json()["data"]["plan"][0]["food"]["id"] == client.food_id


def test_sixth_new_itinerary_is_rate_limited(client, monkeypatch):
    jwt = token(client)
    monkeypatch.setattr(ai_itinerary, "generate_plan", lambda payload: [])
    for offset in range(5):
        day = (date.today() + timedelta(days=offset + 2)).isoformat()
        assert (
            client.post("/itinerary/generate", headers=auth(jwt), json={"date": day}).status_code
            == 200
        )
    day = (date.today() + timedelta(days=20)).isoformat()
    response = client.post("/itinerary/generate", headers=auth(jwt), json={"date": day})
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "RATE_LIMIT"


def test_admin_authorization_ban_and_crud(client):
    user_token = token(client)
    assert client.get("/admin/stats", headers=auth(user_token)).status_code == 403
    admin_token = token(client, "admin@example.com")
    assert client.get("/admin/stats", headers=auth(admin_token)).status_code == 200
    assert client.get("/admin/users", headers=auth(admin_token)).status_code == 200
    assert (
        client.patch(
            f"/admin/users/{client.user_id}/ban",
            headers=auth(admin_token),
            json={"banned": True, "reason": "test"},
        ).status_code
        == 200
    )
    assert client.get("/auth/me", headers=auth(user_token)).status_code == 403
    assert (
        client.patch(
            f"/admin/users/{client.admin_id}/ban", headers=auth(admin_token), json={"banned": True}
        ).status_code
        == 403
    )
    assert (
        client.patch(
            "/admin/users/9999/ban", headers=auth(admin_token), json={"banned": True}
        ).status_code
        == 404
    )
    assert client.delete("/search/history").status_code == 401


def test_admin_food_article_and_restaurant_operations(client):
    admin_token = token(client, "admin@example.com")
    headers = auth(admin_token)
    food_payload = {
        "slug": "new-food",
        "name": "Món mới",
        "aiLabel": "new-food",
        "category": "other",
        "priceMin": 1,
        "priceMax": 2,
    }
    assert (
        client.post(
            "/admin/foods", headers=headers, json={**food_payload, "category": "invalid"}
        ).status_code
        == 400
    )
    food = client.post("/admin/foods", headers=headers, json=food_payload)
    assert food.status_code == 200
    food_id = food.json()["data"]["id"]
    assert (
        client.put(
            f"/admin/foods/{food_id}", headers=headers, json={**food_payload, "name": "Món sửa"}
        ).status_code
        == 200
    )
    assert client.delete(f"/admin/foods/{food_id}", headers=headers).status_code == 200
    assert client.put("/admin/foods/9999", headers=headers, json=food_payload).status_code == 404
    assert client.delete("/admin/foods/9999", headers=headers).status_code == 404
    article_payload = {"slug": "test-article", "title": "Bài viết", "isPublished": True}
    assert (
        client.post("/admin/articles", headers=headers, json={"slug": "invalid"}).status_code == 400
    )
    article = client.post("/admin/articles", headers=headers, json=article_payload)
    assert article.status_code == 200
    article_id = article.json()["data"]["id"]
    assert client.get("/articles/test-article").status_code == 200
    assert (
        client.put(
            f"/admin/articles/{article_id}", headers=headers, json=article_payload
        ).status_code
        == 200
    )
    assert client.delete(f"/admin/articles/{article_id}", headers=headers).status_code == 200
    assert (
        client.put("/admin/articles/9999", headers=headers, json=article_payload).status_code == 404
    )
    assert client.delete("/admin/articles/9999", headers=headers).status_code == 404
    restaurant_payload = {
        "slug": "new-restaurant",
        "name": "Nhà hàng",
        "address": "Trần Phú",
        "district": "Hải Châu",
        "lat": 16.0,
        "lng": 108.1,
        "priceLevel": 1,
    }
    restaurant = client.post("/admin/restaurants", headers=headers, json=restaurant_payload)
    assert restaurant.status_code == 200
    restaurant_id = restaurant.json()["data"]["id"]
    assert (
        client.put(
            f"/admin/restaurants/{restaurant_id}", headers=headers, json=restaurant_payload
        ).status_code
        == 200
    )
    assert client.delete(f"/admin/restaurants/{restaurant_id}", headers=headers).status_code == 200
    assert (
        client.put("/admin/restaurants/9999", headers=headers, json=restaurant_payload).status_code
        == 404
    )
    assert client.delete("/admin/restaurants/9999", headers=headers).status_code == 404
    restaurant_payload.update({"slug": "invalid", "lat": 20, "lng": 108})
    assert (
        client.post("/admin/restaurants", headers=headers, json=restaurant_payload).status_code
        == 400
    )


def test_all_protected_routes_reject_missing_auth(client):
    protected = [
        ("GET", "/auth/me", None),
        ("GET", "/search/history", None),
        ("DELETE", "/search/history", None),
        ("POST", f"/restaurants/{client.restaurant_id}/reviews", {"rating": 4, "comment": "Tốt"}),
        ("GET", "/favorites", None),
        ("POST", "/favorites", {"targetType": "FOOD", "targetId": client.food_id}),
        ("DELETE", f"/favorites/FOOD/{client.food_id}", None),
        ("POST", "/itinerary/generate", {}),
        ("GET", "/itinerary/address-suggestions?q=cho+han+da+nang", None),
        ("GET", "/itinerary", None),
        ("GET", "/itinerary/1", None),
        ("DELETE", "/itinerary/1", None),
        ("DELETE", "/itinerary", None),
        ("GET", "/admin/stats", None),
        ("GET", "/admin/users", None),
        ("PATCH", f"/admin/users/{client.user_id}/ban", {"banned": True}),
        (
            "POST",
            "/admin/restaurants",
            {"slug": "x", "name": "x", "address": "x", "district": "x", "lat": 16, "lng": 108},
        ),
        (
            "PUT",
            "/admin/restaurants/1",
            {"slug": "x", "name": "x", "address": "x", "district": "x", "lat": 16, "lng": 108},
        ),
        ("DELETE", "/admin/restaurants/1", None),
        ("POST", "/admin/foods", {"slug": "x", "name": "x", "aiLabel": "x"}),
        ("PUT", "/admin/foods/1", {"slug": "x", "name": "x", "aiLabel": "x"}),
        ("DELETE", "/admin/foods/1", None),
        ("POST", "/admin/articles", {"slug": "x", "title": "x"}),
        ("PUT", "/admin/articles/1", {"slug": "x", "title": "x"}),
        ("DELETE", "/admin/articles/1", None),
    ]
    for method, path, body in protected:
        response = client.request(method, path, json=body)
        assert response.status_code == 401, (method, path, response.text)
        assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_address_suggestions_requires_three_words_and_filters_accurately(client, monkeypatch):
    jwt = token(client)

    too_short = client.get(
        "/itinerary/address-suggestions", params={"q": "k119 nguyễn"}, headers=auth(jwt)
    )
    assert too_short.status_code == 200
    assert too_short.json()["data"] == []

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "features": [
                    {
                        "geometry": {"coordinates": [108.224283, 16.068352]},
                        "properties": {
                            "name": "Chợ Hàn",
                            "housenumber": "119",
                            "street": "Trần Phú",
                            "locality": "Phước Ninh",
                            "district": "Hải Châu",
                            "type": "house",
                        },
                    },
                    {
                        "geometry": {"coordinates": [108.207075, 16.013566]},
                        "properties": {
                            "name": "Chợ Cẩm Lệ",
                            "street": "Hoàng Xuân Hãn",
                            "district": "Cẩm Lệ",
                            "type": "house",
                        },
                    },
                    {
                        "geometry": {"coordinates": [105.85, 21.02]},
                        "properties": {
                            "name": "Chợ Hàn Hà Nội",
                            "district": "Hoàn Kiếm",
                            "type": "house",
                        },
                    },
                ]
            }

    monkeypatch.setattr(api_module.httpx, "get", lambda *args, **kwargs: FakeResponse())
    res = client.get(
        "/itinerary/address-suggestions",
        params={"q": "chợ hàn đà nẵng"},
        headers=auth(jwt),
    )
    assert res.status_code == 200
    items = res.json()["data"]
    assert len(items) == 1
    assert "Chợ Hàn" in items[0]["label"]
    assert items[0]["lat"] == 16.068352
    assert items[0]["lng"] == 108.224283

    monkeypatch.setattr(ai_itinerary, "generate_plan", lambda payload: [])
    gen = client.post(
        "/itinerary/generate",
        headers=auth(jwt),
        json={
            "date": (date.today() + timedelta(days=50)).isoformat(),
            "nearbyAddress": items[0]["label"],
            "nearbyLat": items[0]["lat"],
            "nearbyLng": items[0]["lng"],
        },
    )
    assert gen.status_code == 200
    assert gen.json()["data"]["source"] == "FALLBACK"
