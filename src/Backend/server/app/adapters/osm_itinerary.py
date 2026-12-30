import html
import logging
import math
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from urllib.parse import urlencode

import httpx

from app.config import settings
from app.services.itinerary_fallback import SLOTS

logger = logging.getLogger(__name__)

OVERPASS_QUERY = """
[out:json][timeout:15];
nwr(around:12000,16.0544,108.2022)["amenity"~"^(restaurant|fast_food|food_court)$"];
out center tags 80;
nwr(around:12000,16.0544,108.2022)["amenity"~"^(cafe|ice_cream)$"];
out center tags 40;
"""
WIKIMEDIA_API_URL = "https://commons.wikimedia.org/w/api.php"
WIKIMEDIA_USER_AGENT = "DaNangFoodGuide/1.0"
_SIMPLE_OPENING_HOURS = re.compile(r"^(?:Mo-Su\s+)?(\d{2}:\d{2})-(\d{2}:\d{2})$")
_HTML_TAG = re.compile(r"<[^>]*>")
_CACHE_TTL_SECONDS = 300
_cache_lock = threading.Lock()
_cached_at = 0.0
_cached_origin: tuple[float, float] | None = None
_cached_places: list[dict[str, Any]] | None = None


class OSMDataError(Exception):
    """Raised when OpenStreetMap cannot provide itinerary candidates."""


def _opening_hours(value: str) -> tuple[str | None, str | None, list[str]]:
    if value.strip() == "24/7":
        return "00:00", "23:59", list(SLOTS)
    match = _SIMPLE_OPENING_HOURS.fullmatch(value.strip())
    if not match:
        return None, None, []

    opening, closing = match.groups()
    if opening >= closing:
        return None, None, []
    eligible = [
        slot
        for slot, (start, end, _) in SLOTS.items()
        if opening <= start and closing >= end
    ]
    return opening, closing, eligible


def _address(tags: dict[str, Any]) -> str:
    full_address = tags.get("addr:full")
    if isinstance(full_address, str) and full_address.strip():
        return full_address.strip()

    parts = [
        tags.get("addr:housenumber"),
        tags.get("addr:street"),
        tags.get("addr:place"),
        tags.get("addr:suburb"),
        tags.get("addr:district"),
        tags.get("addr:city"),
    ]
    address = ", ".join(str(part).strip() for part in parts if part)
    return address or "Địa chỉ chưa được cung cấp trên OpenStreetMap"


def _place(element: dict[str, Any]) -> dict[str, Any] | None:
    tags = element.get("tags")
    if not isinstance(tags, dict):
        return None
    name = tags.get("name:vi") or tags.get("name")
    if not isinstance(name, str) or not name.strip():
        return None

    location = element.get("center", element)
    if not isinstance(location, dict):
        return None
    try:
        latitude = float(location["lat"])
        longitude = float(location["lon"])
    except (KeyError, TypeError, ValueError):
        return None
    if not math.isfinite(latitude) or not math.isfinite(longitude):
        return None

    osm_type = element.get("type")
    osm_id = element.get("id")
    if osm_type not in {"node", "way", "relation"} or not isinstance(osm_id, int):
        return None

    opening_hours = tags.get("opening_hours", "")
    if not isinstance(opening_hours, str):
        opening_hours = ""
    open_time, close_time, _ = _opening_hours(opening_hours)
    amenity = str(tags.get("amenity") or "restaurant").strip().casefold()
    if amenity in {"cafe", "ice_cream"}:
        default_slots = ["snack"]
    else:
        default_slots = ["lunch", "dinner", "snack"]
    district = next(
        (
            str(tags[key]).strip()
            for key in ("addr:district", "addr:city_district", "addr:suburb", "addr:quarter")
            if tags.get(key)
        ),
        "Đà Nẵng",
    )
    cuisine = tags.get("cuisine", "")
    description = tags.get("description", "")
    if not isinstance(cuisine, str):
        cuisine = ""
    if not isinstance(description, str):
        description = ""

    phone = tags.get("phone") or tags.get("contact:phone")
    if not isinstance(phone, str):
        phone = None

    return {
        "osmType": osm_type,
        "osmId": osm_id,
        "osmUrl": f"https://www.openstreetmap.org/{osm_type}/{osm_id}",
        "name": name.strip(),
        "address": _address(tags),
        "district": district,
        "lat": latitude,
        "lng": longitude,
        "phone": phone,
        "openingHours": opening_hours or None,
        "openTime": open_time,
        "closeTime": close_time,
        "amenity": amenity,
        "mealSlots": default_slots,
        "eligibleSlots": default_slots,
        "hoursKnown": open_time is not None and close_time is not None,
        "priceLevel": None,
        "ratingAvg": None,
        "ratingCount": 0,
        "imageUrl": "",
        "imageAttribution": None,
        "imageSourceUrl": None,
        "googleImageSearchUrl": (
            "https://www.google.com/search?"
            + urlencode({"tbm": "isch", "q": f"{name.strip()} {district} Đà Nẵng"})
        ),
        "description": description or cuisine,
        "isActive": True,
    }


def distance_km(origin: tuple[float, float], latitude: float, longitude: float) -> float:
    origin_lat, origin_lng = map(math.radians, origin)
    target_lat, target_lng = math.radians(latitude), math.radians(longitude)
    lat_delta, lng_delta = target_lat - origin_lat, target_lng - origin_lng
    haversine = (
        math.sin(lat_delta / 2) ** 2
        + math.cos(origin_lat) * math.cos(target_lat) * math.sin(lng_delta / 2) ** 2
    )
    return 6371 * 2 * math.asin(math.sqrt(haversine))


def _overpass_query(origin: tuple[float, float] | None) -> str:
    if origin is None:
        return OVERPASS_QUERY
    latitude, longitude = origin
    return f"""
[out:json][timeout:12];
nwr(around:6000,{latitude:.6f},{longitude:.6f})["amenity"~"^(restaurant|fast_food|food_court)$"];
out center tags 80;
nwr(around:4500,{latitude:.6f},{longitude:.6f})["amenity"~"^(cafe|ice_cream)$"];
out center tags 40;
"""


def _sort_places(
    places: list[dict[str, Any]], origin: tuple[float, float] | None
) -> list[dict[str, Any]]:
    sort_origin = origin or (16.0544, 108.2022)
    return sorted(
        places,
        key=lambda place: (
            distance_km(sort_origin, place["lat"], place["lng"]),
            place["name"].casefold(),
        ),
    )


def search_restaurants(
    origin: tuple[float, float] | None = None,
) -> list[dict[str, Any]]:
    global _cached_at, _cached_origin, _cached_places
    cache_origin = tuple(round(value, 3) for value in origin) if origin else None
    with _cache_lock:
        now = time.monotonic()
        if (
            _cached_places is not None
            and _cached_origin == cache_origin
            and now - _cached_at < _CACHE_TTL_SECONDS
        ):
            return _sort_places([dict(place) for place in _cached_places], origin)

        source = "Overpass"
        try:
            places = _search_overpass(origin)
        except OSMDataError as overpass_error:
            source = "Nominatim"
            logger.warning(
                "Overpass unavailable; retrying through Nominatim (%s)",
                type(overpass_error.__cause__).__name__,
            )
            try:
                places = _search_nominatim(origin)
            except OSMDataError as nominatim_error:
                raise OSMDataError(
                    "Không thể tìm dữ liệu quán ăn từ OpenStreetMap"
                ) from nominatim_error
        if not places:
            source = "Nominatim"
            logger.info("Overpass returned no candidates; retrying through Nominatim")
            places = _search_nominatim(origin)
        if not places:
            raise OSMDataError("OpenStreetMap không tìm thấy quán phù hợp ở Đà Nẵng")

        unique_places: dict[tuple[str, float, float], dict[str, Any]] = {}
        for place in places:
            key = (
                place["name"].casefold(),
                round(place["lat"], 5),
                round(place["lng"], 5),
            )
            unique_places.setdefault(key, place)
        places = list(unique_places.values())
        logger.info("Loaded %d OSM itinerary candidates via %s", len(places), source)
        _cached_places = places
        _cached_at = time.monotonic()
        _cached_origin = cache_origin
        return _sort_places([dict(place) for place in places], origin)


def _plain_text(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return html.unescape(_HTML_TAG.sub("", value)).strip()


def _search_overpass(origin: tuple[float, float] | None = None) -> list[dict[str, Any]]:
    try:
        response = httpx.post(
            settings.osm_overpass_url,
            data={"data": _overpass_query(origin)},
            headers={"User-Agent": settings.osm_user_agent},
            timeout=settings.osm_timeout_ms / 1000,
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.info("Overpass search failed (%s)", type(exc).__name__)
        raise OSMDataError("Overpass không phản hồi") from exc

    elements = payload.get("elements") if isinstance(payload, dict) else None
    if not isinstance(elements, list):
        raise OSMDataError("Overpass trả về dữ liệu không hợp lệ")
    return [
        place
        for element in elements
        if isinstance(element, dict)
        if (place := _place(element))
    ]


def _nominatim_query(
    query: str, origin: tuple[float, float] | None, delta: float
) -> list[dict[str, Any]]:
    params: dict[str, Any] = {
        "q": query,
        "format": "jsonv2",
        "addressdetails": 1,
        "extratags": 1,
        "limit": 40,
    }
    if origin is not None:
        latitude, longitude = origin
        params.update(
            {
                "viewbox": (
                    f"{longitude - delta:.6f},{latitude + delta:.6f},"
                    f"{longitude + delta:.6f},{latitude - delta:.6f}"
                ),
                "bounded": 1,
                "countrycodes": "vn",
            }
        )
    try:
        response = httpx.get(
            settings.osm_nominatim_url,
            params=params,
            headers={"User-Agent": settings.osm_user_agent},
            timeout=settings.osm_timeout_ms / 1000,
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Nominatim search failed (%s)", type(exc).__name__)
        raise OSMDataError("Nominatim không phản hồi") from exc

    if not isinstance(payload, list):
        raise OSMDataError("Nominatim trả về dữ liệu không hợp lệ")

    places = []
    for result in payload:
        if not isinstance(result, dict) or result.get("type") not in {
            "restaurant",
            "fast_food",
            "food_court",
            "cafe",
            "ice_cream",
        }:
            continue
        tags = result.get("extratags")
        tags = dict(tags) if isinstance(tags, dict) else {}
        address = result.get("address")
        if isinstance(address, dict):
            address_tags = {
                "house_number": "addr:housenumber",
                "road": "addr:street",
                "pedestrian": "addr:street",
                "neighbourhood": "addr:suburb",
                "suburb": "addr:suburb",
                "city_district": "addr:district",
                "city": "addr:city",
            }
            for source, target in address_tags.items():
                value = address.get(source)
                if isinstance(value, str) and value.strip():
                    tags.setdefault(target, value)
        name = result.get("name")
        if isinstance(name, str) and name.strip():
            tags["name"] = name
        display_name = result.get("display_name")
        if isinstance(display_name, str) and display_name.strip() and not tags.get("addr:street"):
            cleaned = re.sub(r",\s*Việt Nam\s*$", "", display_name.strip())
            if cleaned.startswith(f"{tags.get('name', '')}, "):
                cleaned = cleaned[len(tags["name"]) + 2 :]
            if cleaned:
                tags.setdefault("addr:full", cleaned)
        tags["amenity"] = result["type"]
        place = _place(
            {
                "type": result.get("osm_type"),
                "id": result.get("osm_id"),
                "lat": result.get("lat"),
                "lon": result.get("lon"),
                "tags": tags,
            }
        )
        if place:
            places.append(place)
    return places


def _search_nominatim(origin: tuple[float, float] | None = None) -> list[dict[str, Any]]:
    if origin is None:
        food_places = _nominatim_query("restaurants in Da Nang, Vietnam", None, 0.05)
        if len(food_places) >= 3:
            return food_places
        cafe_places = _nominatim_query("cafes in Da Nang, Vietnam", None, 0.05)
        return food_places + cafe_places

    places: list[dict[str, Any]] = []
    for delta in (0.045, 0.09):
        food_places = _nominatim_query("restaurant", origin, delta)
        if len(food_places) < 4:
            food_places.extend(_nominatim_query("quán ăn", origin, delta))
        cafe_places = _nominatim_query("cafe", origin, delta)
        places = food_places + cafe_places
        food_count = sum(1 for item in food_places if item.get("amenity") not in {"cafe", "ice_cream"})
        if food_count >= 2 and len(places) >= 3:
            break
    return places


def _commons_image(name: str, district: str) -> dict[str, str] | None:
    try:
        response = httpx.get(
            WIKIMEDIA_API_URL,
            params={
                "action": "query",
                "generator": "search",
                "gsrsearch": f'"{name}" {district} filetype:bitmap',
                "gsrnamespace": 6,
                "gsrlimit": 1,
                "prop": "imageinfo",
                "iiprop": "url|extmetadata",
                "iiurlwidth": 800,
                "format": "json",
                "formatversion": 2,
            },
            headers={"User-Agent": WIKIMEDIA_USER_AGENT},
            timeout=4,
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.info("Wikimedia image lookup failed (%s)", type(exc).__name__)
        return None

    query = payload.get("query") if isinstance(payload, dict) else None
    pages = query.get("pages", []) if isinstance(query, dict) else []
    if not isinstance(pages, list) or not pages:
        return None
    page = pages[0]
    if not isinstance(page, dict):
        return None
    image_info = page.get("imageinfo", [])
    if not isinstance(image_info, list) or not image_info or not isinstance(image_info[0], dict):
        return None
    info = image_info[0]
    metadata = info.get("extmetadata", {})
    if not isinstance(metadata, dict):
        metadata = {}
    image_url = info.get("thumburl") or info.get("url")
    source_url = info.get("descriptionurl")
    license_name = _plain_text(
        metadata.get("LicenseShortName", {}).get("value")
        if isinstance(metadata.get("LicenseShortName"), dict)
        else ""
    )
    artist = _plain_text(
        metadata.get("Artist", {}).get("value")
        if isinstance(metadata.get("Artist"), dict)
        else ""
    )
    if not isinstance(image_url, str) or not image_url.startswith("https://"):
        return None
    if not isinstance(source_url, str) or not source_url.startswith("https://"):
        return None
    if not license_name:
        return None

    attribution = " · ".join(part for part in (artist or "Wikimedia Commons", license_name) if part)
    return {"imageUrl": image_url, "imageSourceUrl": source_url, "imageAttribution": attribution}


def add_commons_images(plan: list[dict[str, Any]]) -> None:
    external_stops = [
        stop
        for stop in plan
        if isinstance(stop.get("restaurant"), dict)
        and stop["restaurant"].get("source") == "OPENSTREETMAP"
    ]
    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(
            executor.map(
                lambda stop: _commons_image(
                    stop["restaurant"]["name"], stop["restaurant"]["district"]
                ),
                external_stops,
            )
        )
    for stop, image in zip(external_stops, results):
        if image:
            stop["restaurant"].update(image)
