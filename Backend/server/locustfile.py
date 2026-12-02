"""Locust workloads for the Food Guide API.

Run from Backend/server, for example:
  python -m locust -f locustfile.py --headless --tags catalog-ccu \
    --users 20 --spawn-rate 5 --run-time 5m
  python -m locust -f locustfile.py --headless --tags endurance \
    --users 5 --spawn-rate 1 --run-time 60m

Set LOCUST_TOKEN, or LOCUST_EMAIL and LOCUST_PASSWORD, for authenticated workloads.
The requested /api/foods/search route is not currently implemented; the default
food-search workload uses the existing /api/foods?q=... route. Set
LOCUST_FOOD_SEARCH_PATH=/api/foods/search to probe the requested path explicitly.
"""

import os
import random
import struct
import zlib
from datetime import date

from gevent.lock import Semaphore
from locust import HttpUser, between, tag, task


MIB = 1024 * 1024
HOST = os.getenv("LOCUST_HOST", "http://127.0.0.1:8000")
RESTAURANT_ID = os.getenv("LOCUST_RESTAURANT_ID", "1")
FOOD_ID = os.getenv("LOCUST_FOOD_ID", "1")
FOOD_SEARCH_PATH = os.getenv("LOCUST_FOOD_SEARCH_PATH", "/api/foods")
IMAGE_SIZE_MB = float(os.getenv("LOCUST_IMAGE_SIZE_MB", "6"))
IMAGE_SIZE_BYTES = round(IMAGE_SIZE_MB * MIB)
ITINERARY_DATE = os.getenv("LOCUST_ITINERARY_DATE", date.today().isoformat())
WAIT_MIN = float(os.getenv("LOCUST_WAIT_MIN", "0.5"))
WAIT_MAX = float(os.getenv("LOCUST_WAIT_MAX", "1.5"))

if not 5 <= IMAGE_SIZE_MB <= 10:
    raise ValueError("LOCUST_IMAGE_SIZE_MB must be between 5 and 10")
if WAIT_MIN < 0 or WAIT_MAX < WAIT_MIN:
    raise ValueError("LOCUST_WAIT_MIN/MAX must be non-negative and max must be >= min")


def _png_chunk(kind: bytes, data: bytes) -> bytes:
    content = kind + data
    return struct.pack(">I", len(data)) + content + struct.pack(">I", zlib.crc32(content))


def _tiny_png() -> bytes:
    header = struct.pack(">2I5B", 1, 1, 8, 2, 0, 0, 0)
    pixel = zlib.compress(b"\x00\x20\x80\x40")
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", header)
        + _png_chunk(b"IDAT", pixel)
        + _png_chunk(b"IEND", b"")
    )


SMALL_PNG = _tiny_png()
UPLOAD_IMAGE = b"\x89PNG\r\n\x1a\n" + bytes(IMAGE_SIZE_BYTES - 8)
_itinerary_lock = Semaphore()
_warmed_itineraries: set[str] = set()


class FoodGuideUser(HttpUser):
    host = HOST
    wait_time = between(WAIT_MIN, WAIT_MAX)

    def _auth_headers(self) -> dict[str, str]:
        token = os.getenv("LOCUST_TOKEN")
        if token:
            identity = token
        else:
            email = os.getenv("LOCUST_EMAIL")
            password = os.getenv("LOCUST_PASSWORD")
            if not email or not password:
                raise RuntimeError(
                    "Set LOCUST_TOKEN or both LOCUST_EMAIL and LOCUST_PASSWORD "
                    "to run auth/itinerary scenarios"
                )
            if getattr(self, "_jwt", None) is None:
                response = self.client.post(
                    "/auth/login",
                    json={"email": email, "password": password},
                    name="POST /auth/login [token setup]",
                )
                if not response.ok:
                    raise RuntimeError(
                        f"Locust login failed with HTTP {response.status_code}"
                    )
                self._jwt = response.json()["data"]["token"]
            token = self._jwt
            identity = email

        self._auth_identity = identity
        return {"Authorization": f"Bearer {token}"}

    @task
    @tag("single-request")
    def health(self) -> None:
        self.client.get("/health")

    @task
    @tag("catalog-ccu")
    def catalog_reads(self) -> None:
        path = random.choice(
            (
                "/foods?limit=12",
                "/restaurants?limit=12",
                f"/restaurants/{RESTAURANT_ID}",
            )
        )
        self.client.get(path)

    @task
    @tag("auth-jwt")
    def auth_me(self) -> None:
        self.client.get("/auth/me", headers=self._auth_headers())

    @task
    @tag("image-upload")
    def search_by_image(self) -> None:
        with self.client.post(
            "/search/image",
            files={"image": ("load-test.png", UPLOAD_IMAGE, "image/png")},
            catch_response=True,
        ) as response:
            if IMAGE_SIZE_BYTES > 5 * MIB:
                if response.status_code == 400:
                    response.success()
                else:
                    response.failure(
                        f"Expected HTTP 400 for oversized image, got {response.status_code}"
                    )
            elif not response.ok:
                response.failure(f"Unexpected image-search status: {response.status_code}")

    @task
    @tag("itinerary-cache")
    def itinerary_cache_hit(self) -> None:
        headers = self._auth_headers()
        identity = self._auth_identity
        if identity not in _warmed_itineraries:
            with _itinerary_lock:
                if identity not in _warmed_itineraries:
                    with self.client.post(
                        "/itinerary/generate",
                        headers=headers,
                        json={"date": ITINERARY_DATE, "forceNew": False},
                        name="POST /itinerary/generate [cache warm-up]",
                        catch_response=True,
                    ) as warmup:
                        if warmup.ok:
                            _warmed_itineraries.add(identity)
                        else:
                            warmup.failure(
                                f"Cache warm-up failed with HTTP {warmup.status_code}"
                            )

        self.client.post(
            "/itinerary/generate",
            headers=headers,
            json={"date": ITINERARY_DATE, "forceNew": False},
        )

    @task
    @tag("endurance")
    def endurance_catalog_query(self) -> None:
        self.client.get(
            "/foods",
            params={"q": "mi", "category": "noodle", "page": 1, "limit": 12},
        )

    @task
    @tag("predict")
    def predict_food(self) -> None:
        self.client.post(
            "/predict",
            files={"file": ("sample.png", SMALL_PNG, "image/png")},
        )

    @task
    @tag("foods-search-high")
    def filtered_search(self) -> None:
        self.client.get(
            "/restaurants",
            params={
                "q": "quan",
                "district": "Hải Châu",
                "foodId": FOOD_ID,
                "price_level": 2,
                "sort": "rating",
                "page": 1,
                "limit": 12,
            },
        )
        self.client.get(
            FOOD_SEARCH_PATH,
            params={"q": "mi-quang", "category": "noodle", "page": 1, "limit": 12},
            name=f"GET {FOOD_SEARCH_PATH} [food search]",
        )
