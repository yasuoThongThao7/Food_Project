import hashlib
import hmac
import json
import re
import threading
import time
import unicodedata
from datetime import date as date_type
from datetime import timedelta
from typing import Any
import logging
import httpx
from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
import io
import uuid
from pathlib import Path
from PIL import Image, ImageOps
from app.adapters import ai_itinerary, ai_search
from app.adapters import osm_itinerary
from app.config import settings
from app.core.deps import admin_user, current_user, optional_user
from app.core.envelope import Envelope
from app.core.errors import ApiError
from app.core.security import create_token, hash_password, verify_password
from app.db import get_db
from app.models import (
    Article,
    Favorite,
    Food,
    Itinerary,
    Restaurant,
    RestaurantFood,
    Review,
    SearchHistory,
    User,
    utcnow,
)
from app.schemas import (
    ArticleInput,
    BanInput,
    FavoriteInput,
    FoodInput,
    ItineraryInput,
    LoginInput,
    RegisterInput,
    RestaurantInput,
    ReviewInput,
)
from app.services.itinerary_fallback import SLOTS
# Import hàm xử lý AI đã được tách ra
from app.services.ai_service import process_image_and_predict

router = APIRouter()
auth_attempts: dict[str, list[float]] = {}
_geocode_lock = threading.Lock()
_last_geocode = 0.0
_geocode_cache: dict[str, tuple[float, tuple[float, float]]] = {}
_BBOX = (15.9, 16.2, 107.9, 108.35)
_MAX_GROQ_CANDIDATES = 12
_GROQ_CANDIDATES_PER_SLOT = 3
logger = logging.getLogger(__name__)


def success(data: Any, meta: dict[str, int] | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"ok": True, "data": data}
    if meta is not None:
        result["meta"] = meta
    return result


def user_json(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "role": user.role,
        "isBanned": user.is_banned,
        "banReason": user.ban_reason,
        "createdAt": user.created_at.isoformat(),
    }


def food_json(food: Food) -> dict[str, Any]:
    return {
        "id": food.id,
        "slug": food.slug,
        "name": food.name,
        "aiLabel": food.ai_label,
        "description": food.description,
        "category": food.category,
        "imageUrl": food.image_url,
        "priceMin": food.price_min,
        "priceMax": food.price_max,
        "isActive": food.is_active,
    }


def restaurant_json(restaurant: Restaurant) -> dict[str, Any]:
    return {
        "id": restaurant.id,
        "slug": restaurant.slug,
        "name": restaurant.name,
        "address": restaurant.address,
        "district": restaurant.district,
        "lat": restaurant.lat,
        "lng": restaurant.lng,
        "phone": restaurant.phone,
        "openTime": restaurant.open_time,
        "closeTime": restaurant.close_time,
        "priceLevel": restaurant.price_level,
        "imageUrl": restaurant.image_url,
        "description": restaurant.description,
        "mealSlots": restaurant.meal_slots.split(","),
        "ratingAvg": restaurant.rating_avg,
        "ratingCount": restaurant.rating_count,
        "isActive": restaurant.is_active,
    }


def article_json(article: Article) -> dict[str, Any]:
    return {
        "id": article.id,
        "slug": article.slug,
        "title": article.title,
        "summary": article.summary,
        "content": article.content,
        "coverUrl": article.cover_url,
        "authorId": article.author_id,
        "isPublished": article.is_published,
        "publishedAt": article.published_at.isoformat() if article.published_at else None,
    }


def get_or_404(
    db: Session, model: Any, item_id: int, message: str = "Không tìm thấy dữ liệu"
) -> Any:
    value = db.get(model, item_id)
    if value is None:
        raise ApiError(404, "NOT_FOUND", message)
    return value


def _auth_rate_limit(request: Request) -> None:
    now = time.time()
    ip = request.client.host if request.client else "unknown"
    recent = [item for item in auth_attempts.get(ip, []) if now - item < 60]
    if len(recent) >= 20:
        raise ApiError(429, "RATE_LIMIT", "Quá nhiều yêu cầu, vui lòng thử lại sau")
    recent.append(now)
    auth_attempts[ip] = recent


def _page(query: Any, page: int, limit: int) -> tuple[list[Any], dict[str, int]]:
    all_items = query.all()
    total = len(all_items)
    items = all_items[(page - 1) * limit : page * limit]
    return items, {"page": page, "limit": limit, "total": total}


_DANANG_DISTRICTS_RE = re.compile(
    r",?\s*(?:quận\s+|huyện\s+)?(?:hải châu|sơn trà|thanh khê|ngũ hành sơn|liên chiểu|cẩm lệ|hòa vang)\b",
    re.IGNORECASE,
)
_TRAILING_CITY_RE = re.compile(
    r"(?:,\s*|\s+)(?:đà\s*nẵng|da\s*nang|việt\s*nam|vietnam)\s*$",
    re.IGNORECASE,
)
_LEADING_KIET_RE = re.compile(r"^[Kk](\d+)(?:/\d+[A-Za-z]?)?\s+(.+)$")
_LEADING_HOUSE_RE = re.compile(r"^(?:số\s+|lô\s+)?\d+[A-Za-z]?(?:/\d+[A-Za-z]?)?\s+(.+)$", re.IGNORECASE)


def _strip_city(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text.strip()).strip(" ,")
    while True:
        updated = _TRAILING_CITY_RE.sub("", cleaned).strip(" ,")
        if updated == cleaned:
            break
        cleaned = updated
    return cleaned


def _geocode_queries(address: str) -> tuple[list[str], str | None, list[str]]:
    base = _strip_city(address)
    if not base:
        return [], None, []

    number_token: str | None = None
    kiet_match = _LEADING_KIET_RE.match(base)
    house_match = re.match(r"^(?:số\s+|lô\s+)?(\d+[A-Za-z]?)(?:/\d+[A-Za-z]?)?\s+", base, re.IGNORECASE)
    if kiet_match:
        number_token = kiet_match.group(1)
    elif house_match:
        number_token = house_match.group(1)

    district_hints = [
        d.lower()
        for d in ("Hải Châu", "Sơn Trà", "Thanh Khê", "Ngũ Hành Sơn", "Liên Chiểu", "Cẩm Lệ", "Hòa Vang")
        if d.lower() in address.lower()
    ]

    candidates: list[str] = [f"{base}, Đà Nẵng, Việt Nam"]
    if kiet_match:
        num, rest = kiet_match.groups()
        candidates.append(f"Kiệt {num} {rest}, Đà Nẵng, Việt Nam")
        candidates.append(f"{num} {rest}, Đà Nẵng, Việt Nam")
        candidates.append(f"{rest}, Đà Nẵng, Việt Nam")
    else:
        no_district = _DANANG_DISTRICTS_RE.sub("", base).strip(" ,")
        if no_district and no_district != base:
            candidates.append(f"{no_district}, Đà Nẵng, Việt Nam")
        street_only = _LEADING_HOUSE_RE.sub(r"\1", no_district or base).strip(" ,")
        if street_only and street_only not in (base, no_district):
            candidates.append(f"Đường {street_only}, Đà Nẵng, Việt Nam")
            candidates.append(f"{street_only}, Đà Nẵng, Việt Nam")

    seen: set[str] = set()
    unique: list[str] = []
    for item in candidates:
        key = item.casefold()
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique[:4], number_token, district_hints


def _score_geocode_candidate(
    item: dict[str, Any], number_token: str | None, district_hints: list[str]
) -> tuple[int, int, float]:
    try:
        lat = float(item["lat"])
        lng = float(item["lon"])
    except (KeyError, TypeError, ValueError):
        return (-1, -1, -1.0)
    if not (_BBOX[0] <= lat <= _BBOX[1] and _BBOX[2] <= lng <= _BBOX[3]):
        return (-1, -1, -1.0)

    display = str(item.get("display_name", "")).casefold()
    addr = item.get("address") if isinstance(item.get("address"), dict) else {}
    house = str(addr.get("house_number", "")).casefold()
    road = str(addr.get("road", "")).casefold()

    score = 0
    if number_token:
        num_low = number_token.casefold()
        if house == num_low or f"k{num_low}" in display or f"kiệt {num_low}" in display:
            score += 50
        elif re.search(rf"(?:^|\b){re.escape(num_low)}(?:\b|/)", display):
            score += 30
    for hint in district_hints:
        if hint in display:
            score += 15
    if road:
        score += 5
    specificity = 1 if item.get("type") in {"house", "building", "residential", "university", "restaurant", "cafe"} else 0
    importance = float(item.get("importance") or 0.0)
    return (score, specificity, importance)


_PHOTON_URL = "https://photon.komoot.io/api"
_DANANG_STREET_FALLBACK: tuple[tuple[str, tuple[float, float]], ...] = (
    ("nguyễn lương bằng", (16.073696, 108.149584)),
    ("tôn đức thắng", (16.072772, 108.152153)),
    ("trần bình trọng", (16.065961, 108.218679)),
    ("hải phòng", (16.071000, 108.211000)),
    ("lê duẩn", (16.071363, 108.220264)),
    ("hùng vương", (16.067200, 108.214500)),
    ("hoàng diệu", (16.058855, 108.216440)),
    ("ông ích khiêm", (16.061983, 108.216348)),
    ("võ nguyên giáp", (16.065000, 108.247000)),
    ("nguyễn văn linh", (16.060902, 108.221727)),
    ("trần kế xương", (16.067135, 108.216869)),
    ("lê lợi", (16.078290, 108.219432)),
    ("lê thanh nghị", (16.041718, 108.215705)),
    ("hà thị thân", (16.059710, 108.231565)),
    ("phan đăng lưu", (16.036924, 108.217727)),
    ("nguyễn văn thoại", (16.057331, 108.243617)),
    ("trần quang khải", (16.104195, 108.251751)),
    ("nguyễn hữu thọ", (16.019188, 108.211557)),
    ("trần hưng đạo", (16.077345, 108.228861)),
    ("nguyễn chí thanh", (16.073790, 108.221697)),
    ("cách mạng tháng tám", (16.015393, 108.201325)),
    ("ngô quyền", (16.090701, 108.242762)),
    ("phạm văn đồng", (16.070565, 108.237094)),
    ("nguyễn tất thành", (16.074238, 108.203489)),
    ("trưng nữ vương", (16.059020, 108.221313)),
    ("trần phú", (16.065006, 108.223517)),
    ("phan châu trinh", (16.057249, 108.219059)),
    ("liên chiểu", (16.073700, 108.150000)),
    ("hải châu", (16.067800, 108.220800)),
    ("sơn trà", (16.077000, 108.237000)),
    ("thanh khê", (16.066000, 108.198000)),
    ("ngũ hành sơn", (16.041700, 108.242500)),
    ("cẩm lệ", (16.017000, 108.205000)),
)


def _photon_geocode(
    queries: list[str], number_token: str | None, district_hints: list[str]
) -> tuple[float, float] | None:
    results: list[dict[str, Any]] = []
    for query in queries[:2]:
        try:
            response = httpx.get(
                _PHOTON_URL,
                params={
                    "q": query,
                    "lat": 16.0544,
                    "lon": 108.2022,
                    "limit": 5,
                    "bbox": f"{_BBOX[2]},{_BBOX[0]},{_BBOX[3]},{_BBOX[1]}",
                },
                headers={"User-Agent": settings.osm_user_agent},
                timeout=settings.osm_timeout_ms / 1000,
            )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError):
            continue
        features = payload.get("features") if isinstance(payload, dict) else None
        if not isinstance(features, list):
            continue
        for feature in features:
            if not isinstance(feature, dict):
                continue
            geom = feature.get("geometry")
            props = feature.get("properties")
            coords = geom.get("coordinates") if isinstance(geom, dict) else None
            if not isinstance(coords, list) or len(coords) < 2 or not isinstance(props, dict):
                continue
            lon, lat = coords[0], coords[1]
            display_parts = [
                props.get("name"),
                props.get("housenumber"),
                props.get("street"),
                props.get("district"),
                props.get("city"),
            ]
            item = {
                "lat": lat,
                "lon": lon,
                "display_name": ", ".join(str(p) for p in display_parts if p),
                "address": {
                    "house_number": props.get("housenumber") or "",
                    "road": props.get("street") or props.get("name") or "",
                },
                "type": props.get("osm_value") or "",
                "importance": 0.1 if props.get("housenumber") else 0.05,
            }
            if _score_geocode_candidate(item, number_token, district_hints)[0] >= 0:
                results.append(item)
        if results:
            break
    if not results:
        return None
    best = max(
        results,
        key=lambda item: _score_geocode_candidate(item, number_token, district_hints),
    )
    return float(best["lat"]), float(best["lon"])


def _fold_vi(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D"))
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", stripped).strip().casefold()


def _meaningful_query_tokens(address: str) -> tuple[list[str], list[str], str | None, list[str]]:
    base = _strip_city(address)
    kiet_match = _LEADING_KIET_RE.match(base)
    house_match = re.match(r"^(?:số\s+|lô\s+)?(\d+[A-Za-z]?)(?:/\d+[A-Za-z]?)?\s+(.+)$", base, re.IGNORECASE)
    number_token: str | None = None
    street_part = base
    if kiet_match:
        number_token = kiet_match.group(1)
        street_part = kiet_match.group(2)
    elif house_match:
        number_token = house_match.group(1)
        street_part = house_match.group(2)

    district_hints = [
        d.lower()
        for d in ("Hải Châu", "Sơn Trà", "Thanh Khê", "Ngũ Hành Sơn", "Liên Chiểu", "Cẩm Lệ", "Hòa Vang")
        if d.lower() in address.lower()
    ]
    cleaned_street = re.sub(r"[,\./\-]+", " ", street_part)
    raw_words = [w for w in cleaned_street.split() if len(w) >= 2]
    folded_words = [_fold_vi(w) for w in raw_words]
    while folded_words and folded_words[-1] in {"da", "nang", "viet", "nam"}:
        folded_words.pop()
        raw_words.pop()

    tokens = [tok for tok in folded_words if tok]
    accented_tokens = [
        unicodedata.normalize("NFC", raw).casefold()
        for raw in raw_words
        if not raw.isascii()
    ]
    return tokens, accented_tokens, number_token, district_hints


def _format_photon_suggestion(props: dict[str, Any]) -> tuple[str, str]:
    name = str(props.get("name") or "").strip()
    house = str(props.get("housenumber") or "").strip()
    street = str(props.get("street") or "").strip()
    locality = str(props.get("locality") or "").strip()
    district = str(props.get("district") or "").strip()

    main_parts: list[str] = []
    if house and street:
        if name and name.casefold() != street.casefold() and not name.startswith(house):
            main_parts.append(name)
        main_parts.append(f"{house} {street}")
    elif name:
        main_parts.append(name)
        if street and street.casefold() not in name.casefold():
            main_parts.append(street)
    elif street:
        main_parts.append(street)

    area_parts = [p for p in (locality, district, "Đà Nẵng") if p]
    dedup_area: list[str] = []
    for part in area_parts:
        if not dedup_area or part.casefold() not in dedup_area[-1].casefold():
            if not any(part.casefold() in m.casefold() for m in main_parts):
                dedup_area.append(part)

    label = ", ".join(main_parts + dedup_area)
    detail = ", ".join(dedup_area) if dedup_area else "Đà Nẵng"
    return label, detail


def _suggest_addresses(query: str) -> list[dict[str, Any]]:
    cleaned = re.sub(r"\s+", " ", query.strip())
    words = [w for w in cleaned.split(" ") if w]
    if len(words) < 3:
        return []

    tokens, accented_tokens, number_token, district_hints = _meaningful_query_tokens(cleaned)
    if not tokens:
        return []

    base = _strip_city(cleaned)
    if base.casefold().endswith(" đà"):
        base = base[:-3].strip(" ,")
    kiet_match = _LEADING_KIET_RE.match(base)
    photon_query = f"Kiệt {kiet_match.group(1)} {kiet_match.group(2)}" if kiet_match else base
    if not photon_query:
        return []

    suggestions: list[dict[str, Any]] = []
    seen_labels: set[str] = set()
    photon_failed = False

    for q in dict.fromkeys(
        [
            f"{photon_query}, Đà Nẵng",
            *(
                [f"{kiet_match.group(2)}, Đà Nẵng"]
                if kiet_match
                else []
            ),
        ]
    ):
        try:
            response = httpx.get(
                _PHOTON_URL,
                params={
                    "q": q,
                    "lat": 16.0544,
                    "lon": 108.2022,
                    "limit": 10,
                    "bbox": f"{_BBOX[2]},{_BBOX[0]},{_BBOX[3]},{_BBOX[1]}",
                },
                headers={"User-Agent": settings.osm_user_agent},
                timeout=min(settings.osm_timeout_ms / 1000, 6.0),
            )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError):
            photon_failed = True
            continue

        features = payload.get("features") if isinstance(payload, dict) else None
        if not isinstance(features, list):
            continue
        for feature in features:
            if not isinstance(feature, dict):
                continue
            geom = feature.get("geometry")
            props = feature.get("properties")
            coords = geom.get("coordinates") if isinstance(geom, dict) else None
            if not isinstance(coords, list) or len(coords) < 2 or not isinstance(props, dict):
                continue
            try:
                lng, lat = float(coords[0]), float(coords[1])
            except (TypeError, ValueError):
                continue
            if not (_BBOX[0] <= lat <= _BBOX[1] and _BBOX[2] <= lng <= _BBOX[3]):
                continue
            if props.get("osm_value") in {"bus_stop", "platform"}:
                continue

            label, detail = _format_photon_suggestion(props)
            if not label or _fold_vi(label) in {"da nang", "thanh pho da nang"}:
                continue

            raw_haystack = " ".join(
                str(props.get(k) or "")
                for k in ("name", "housenumber", "street", "locality", "district")
            )
            folded_haystack = _fold_vi(raw_haystack)
            if not all(
                re.search(rf"(?<![a-z0-9]){re.escape(tok)}(?![a-z0-9])", folded_haystack)
                for tok in tokens
            ):
                continue
            nfc_haystack = unicodedata.normalize("NFC", raw_haystack).casefold()
            if accented_tokens and not all(
                re.search(rf"(?<!\w){re.escape(acc_tok)}(?!\w)", nfc_haystack)
                for acc_tok in accented_tokens
            ):
                continue
            if district_hints and not any(hint in nfc_haystack for hint in district_hints):
                continue

            dedup_key = label.casefold()
            if dedup_key in seen_labels:
                continue
            seen_labels.add(dedup_key)

            house_val = str(props.get("housenumber") or "").casefold()
            score = 0
            if number_token and (
                house_val == number_token.casefold()
                or re.search(rf"(?:^|\b){re.escape(number_token.casefold())}(?:\b|/)", folded_haystack)
            ):
                score += 50
            for hint in district_hints:
                if hint in label.casefold():
                    score += 15
            if props.get("type") == "house":
                score += 10

            suggestions.append(
                {
                    "label": label,
                    "detail": detail,
                    "lat": round(lat, 6),
                    "lng": round(lng, 6),
                    "_score": score,
                }
            )
        if suggestions:
            break

    if not suggestions and photon_failed:
        folded_input = _fold_vi(cleaned)
        for key, (lat, lng) in _DANANG_STREET_FALLBACK:
            if _fold_vi(key) in folded_input:
                title = key.title()
                suggestions.append(
                    {
                        "label": f"{title}, Đà Nẵng",
                        "detail": "Đà Nẵng",
                        "lat": lat,
                        "lng": lng,
                        "_score": 1,
                    }
                )

    suggestions.sort(key=lambda item: -item["_score"])
    final: list[dict[str, Any]] = []
    for item in suggestions[:6]:
        entry = {k: v for k, v in item.items() if k != "_score"}
        cache_key = hmac.new(
            settings.secret_key.encode(),
            entry["label"].casefold().encode(),
            hashlib.sha256,
        ).hexdigest()
        _geocode_cache[cache_key] = (time.monotonic(), (entry["lat"], entry["lng"]))
        final.append(entry)
    return final


def _geocode(address: str) -> tuple[float, float]:
    global _last_geocode
    normalized_address = address.strip()
    cache_key = hmac.new(
        settings.secret_key.encode(),
        normalized_address.casefold().encode(),
        hashlib.sha256,
    ).hexdigest()
    if not _geocode_lock.acquire(timeout=20):
        raise ApiError(503, "AI_UNAVAILABLE", "Dịch vụ định vị tạm thời không khả dụng")
    request_started = False
    try:
        cached = _geocode_cache.get(cache_key)
        if cached and time.monotonic() - cached[0] < 600:
            return cached[1]
        queries, number_token, district_hints = _geocode_queries(normalized_address)
        if not queries:
            raise ApiError(400, "VALIDATION", "Địa chỉ không hợp lệ")

        all_results: list[dict[str, Any]] = []
        nominatim_error: Exception | None = None
        for query in queries:
            wait = 1.0 - (time.monotonic() - _last_geocode)
            if wait > 0:
                time.sleep(wait)
            request_started = True
            try:
                response = httpx.get(
                    settings.osm_nominatim_url,
                    params={
                        "q": query,
                        "format": "jsonv2",
                        "limit": 5,
                        "countrycodes": "vn",
                        "viewbox": f"{_BBOX[2]},{_BBOX[1]},{_BBOX[3]},{_BBOX[0]}",
                        "bounded": 1,
                        "addressdetails": 1,
                    },
                    headers={"User-Agent": settings.osm_user_agent},
                    timeout=settings.osm_timeout_ms / 1000,
                )
                _last_geocode = time.monotonic()
                response.raise_for_status()
                batch = response.json()
            except (httpx.HTTPError, ValueError) as exc:
                nominatim_error = exc
                break
            if isinstance(batch, list):
                in_bounds = [
                    item
                    for item in batch
                    if isinstance(item, dict)
                    and _score_geocode_candidate(item, number_token, district_hints)[0] >= 0
                ]
                all_results.extend(in_bounds)
                if in_bounds:
                    best_score = max(
                        _score_geocode_candidate(item, number_token, district_hints)[0]
                        for item in in_bounds
                    )
                    if not number_token or best_score >= 30:
                        break

        coordinates: tuple[float, float] | None = None
        if all_results:
            best = max(
                all_results,
                key=lambda item: _score_geocode_candidate(item, number_token, district_hints),
            )
            coordinates = float(best["lat"]), float(best["lon"])
        else:
            coordinates = _photon_geocode(queries, number_token, district_hints)

        if coordinates is None:
            lowered = normalized_address.casefold()
            for key, fallback_coords in _DANANG_STREET_FALLBACK:
                if key in lowered:
                    coordinates = fallback_coords
                    break

        if coordinates is None:
            if nominatim_error is not None:
                raise ApiError(400, "VALIDATION", "Không thể xác định tọa độ địa chỉ") from nominatim_error
            raise ApiError(400, "VALIDATION", "Không tìm thấy địa chỉ tại Đà Nẵng")

        _geocode_cache[cache_key] = (time.monotonic(), coordinates)
        if len(_geocode_cache) > 500:
            cutoff = time.monotonic() - 600
            for key, (timestamp, _) in list(_geocode_cache.items()):
                if timestamp < cutoff:
                    _geocode_cache.pop(key, None)
        return coordinates
    except (ValueError, KeyError) as exc:
        raise ApiError(400, "VALIDATION", "Không thể xác định tọa độ địa chỉ") from exc
    finally:
        if request_started:
            _last_geocode = time.monotonic()
        _geocode_lock.release()


def _validate_coordinates(lat: float, lng: float) -> None:
    if not (_BBOX[0] <= lat <= _BBOX[1] and _BBOX[2] <= lng <= _BBOX[3]):
        raise ApiError(400, "VALIDATION", "Tọa độ phải nằm trong phạm vi thành phố Đà Nẵng")


@router.post("/auth/register", tags=["auth"], response_model=Envelope[dict[str, Any]])
def register(
    payload: RegisterInput, request: Request, db: Session = Depends(get_db)
) -> dict[str, Any]:
    _auth_rate_limit(request)
    if db.scalar(select(User).where(User.email == payload.email.lower())):
        raise ApiError(409, "CONFLICT", "Email đã được sử dụng")
    user = User(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        name=payload.name,
    )
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "CONFLICT", "Email đã được sử dụng") from exc
    return success({"token": create_token(user.id), "user": user_json(user)})


@router.post("/auth/login", tags=["auth"], response_model=Envelope[dict[str, Any]])
def login(payload: LoginInput, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    _auth_rate_limit(request)
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise ApiError(401, "UNAUTHORIZED", "Email hoặc mật khẩu không chính xác")
    if user.is_banned:
        raise ApiError(
            403, "BANNED", f"Tài khoản đã bị khóa: {user.ban_reason or 'Không có lý do'}"
        )
    return success({"token": create_token(user.id), "user": user_json(user)})


@router.get("/auth/me", tags=["auth"], response_model=Envelope[dict[str, Any]])
def me(user: User = Depends(current_user)) -> dict[str, Any]:
    return success(user_json(user))


@router.post("/search/image", tags=["search"], response_model=Envelope[dict[str, Any]])
def search_image(
    image: UploadFile = File(...),
    user: User | None = Depends(optional_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    allowed = {
        "image/jpeg": (b"\xff\xd8\xff",),
        "image/png": (b"\x89PNG\r\n\x1a\n",),
        "image/webp": (b"RIFF",),
    }
    if image.content_type not in allowed:
        raise ApiError(400, "VALIDATION", "Chỉ chấp nhận ảnh JPEG, PNG hoặc WebP")
    data = image.file.read(5 * 1024 * 1024 + 1)
    if not data or len(data) > 5 * 1024 * 1024:
        raise ApiError(400, "VALIDATION", "Ảnh phải có dung lượng tối đa 5MB")
    valid_magic = data.startswith(allowed[image.content_type][0])
    if image.content_type == "image/webp":
        valid_magic = len(data) >= 12 and data.startswith(b"RIFF") and data[8:12] == b"WEBP"
    if not valid_magic:
        raise ApiError(400, "VALIDATION", "Định dạng nội dung ảnh không hợp lệ")
    predictions = ai_search.detect_foods(data, image.content_type)
    mapped: list[dict[str, Any]] = []
    unmatched: list[str] = []
    saved_ids: list[int] = []
    for prediction in predictions:
        label = str(prediction["label"])
        food = db.scalar(select(Food).where(Food.ai_label == label, Food.is_active.is_(True)))
        if food is None:
            unmatched.append(label)
            continue
        saved_ids.append(food.id)
        links = db.execute(
            select(RestaurantFood, Restaurant)
            .join(Restaurant, Restaurant.id == RestaurantFood.restaurant_id)
            .where(RestaurantFood.food_id == food.id, Restaurant.is_active.is_(True))
            .order_by(Restaurant.rating_avg.desc())
            .limit(10)
        ).all()
        mapped.append(
            {
                "food": food_json(food),
                "confidence": float(prediction["confidence"]),
                "restaurants": [
                    {
                        **restaurant_json(restaurant),
                        "price": link.price,
                        "isSignature": link.is_signature,
                    }
                    for link, restaurant in links
                ],
            }
        )
    if user:
        db.add(SearchHistory(user_id=user.id, detected_food_ids=saved_ids))
        db.commit()
    return success({"foods": mapped, "unmatched": unmatched})


@router.get("/search/history", tags=["search"], response_model=Envelope[list[dict[str, Any]]])
def search_history(
    db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    rows = db.scalars(
        select(SearchHistory)
        .where(SearchHistory.user_id == user.id)
        .order_by(SearchHistory.created_at.desc())
        .limit(20)
    ).all()
    return success(
        [
            {
                "id": row.id,
                "createdAt": row.created_at.isoformat(),
                "foods": [
                    food_json(food)
                    for food_id in row.detected_food_ids
                    if (food := db.get(Food, food_id)) is not None
                ],
                "imageUrl": f"/uploads/{row.image_path}" if row.image_path else None,
                "result": row.result_json,
            }
            for row in rows
        ]
    )


@router.delete("/search/history", tags=["search"], response_model=Envelope[dict[str, int]])
def clear_search_history(
    db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    rows = db.scalars(select(SearchHistory).where(SearchHistory.user_id == user.id)).all()
    image_paths = [row.image_path for row in rows if row.image_path]
    for row in rows:
        db.delete(row)
    db.commit()
    for path in image_paths:
        (UPLOAD_ROOT / path).unlink(missing_ok=True)
    return success({"deleted": len(rows)})


@router.get("/foods", tags=["foods"], response_model=Envelope[list[dict[str, Any]]])
def list_foods(
    q: str | None = None,
    category: str | None = None,
    page: int = Query(1, ge=1),
    limit: int = Query(12, ge=1, le=50),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    query = select(Food).where(Food.is_active.is_(True))
    if category and category not in {"noodle", "seafood", "snack", "dessert", "drink", "other"}:
        raise ApiError(400, "VALIDATION", "Danh mục món ăn không hợp lệ")
    if q:
        query = query.where(or_(Food.name.ilike(f"%{q}%"), Food.description.ilike(f"%{q}%")))
    if category:
        query = query.where(Food.category == category)
    stmt = db.scalars(query.order_by(Food.name))
    items, meta = _page(stmt, page, limit)
    return success([food_json(food) for food in items], meta)


@router.get("/foods/{id}", tags=["foods"], response_model=Envelope[dict[str, Any]])
def get_food(id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    food = get_or_404(db, Food, id)
    if not food.is_active:
        raise ApiError(404, "NOT_FOUND", "Không tìm thấy món ăn")
    links = db.execute(
        select(RestaurantFood, Restaurant)
        .join(Restaurant, Restaurant.id == RestaurantFood.restaurant_id)
        .where(RestaurantFood.food_id == id, Restaurant.is_active.is_(True))
        .order_by(RestaurantFood.is_signature.desc(), Restaurant.rating_avg.desc(), Restaurant.id.asc())
    ).all()
    return success(
        {
            **food_json(food),
            "restaurants": [
                {
                    **restaurant_json(restaurant),
                    "price": link.price,
                    "isSignature": link.is_signature,
                }
                for link, restaurant in links
            ],
        }
    )


@router.get("/restaurants", tags=["restaurants"], response_model=Envelope[list[dict[str, Any]]])
def list_restaurants(
    q: str | None = None,
    district: str | None = None,
    food_id: int | None = Query(None, alias="foodId"),
    price_level: int | None = Query(None, ge=1, le=3),
    sort: str = "rating",
    page: int = Query(1, ge=1),
    limit: int = Query(12, ge=1, le=50),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    query = select(Restaurant).where(Restaurant.is_active.is_(True))
    if q:
        query = query.where(
            or_(Restaurant.name.ilike(f"%{q}%"), Restaurant.address.ilike(f"%{q}%"))
        )
    if district:
        query = query.where(Restaurant.district.ilike(f"%{district}%"))
    if price_level:
        query = query.where(Restaurant.price_level == price_level)
    if food_id:
        query = query.join(RestaurantFood, RestaurantFood.restaurant_id == Restaurant.id).where(
            RestaurantFood.food_id == food_id
        )
    if sort not in {"rating", "new"}:
        raise ApiError(400, "VALIDATION", "Giá trị sort không hợp lệ")
    ordering = Restaurant.rating_avg.desc() if sort == "rating" else Restaurant.id.desc()
    result = db.scalars(query.order_by(ordering).distinct())
    items, meta = _page(result, page, limit)
    return success([restaurant_json(item) for item in items], meta)


@router.get("/restaurants/{id}", tags=["restaurants"], response_model=Envelope[dict[str, Any]])
def get_restaurant(
    id: int, db: Session = Depends(get_db), user: User | None = Depends(optional_user)
) -> dict[str, Any]:
    restaurant = get_or_404(db, Restaurant, id)
    if not restaurant.is_active:
        raise ApiError(404, "NOT_FOUND", "Không tìm thấy nhà hàng")
    links = db.execute(
        select(RestaurantFood, Food)
        .join(Food, Food.id == RestaurantFood.food_id)
        .where(RestaurantFood.restaurant_id == id, Food.is_active.is_(True))
        .order_by(RestaurantFood.is_signature.desc(), Food.id.asc())
    ).all()
    favorite = bool(
        user
        and db.scalar(
            select(Favorite.id).where(
                Favorite.user_id == user.id,
                Favorite.target_type == "RESTAURANT",
                Favorite.target_id == id,
            )
        )
    )
    return success(
        {
            **restaurant_json(restaurant),
            "foods": [
                {**food_json(food), "price": link.price, "isSignature": link.is_signature}
                for link, food in links
            ],
            "isFavorite": favorite,
        }
    )


@router.get(
    "/restaurants/{id}/reviews", tags=["reviews"], response_model=Envelope[list[dict[str, Any]]]
)
def list_reviews(
    id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(12, ge=1, le=50),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    restaurant = get_or_404(db, Restaurant, id)
    if not restaurant.is_active:
        raise ApiError(404, "NOT_FOUND", "Không tìm thấy nhà hàng")
    query = select(Review).where(Review.restaurant_id == id).order_by(Review.created_at.desc())
    items, meta = _page(db.scalars(query), page, limit)
    return success(
        [
            {
                "id": review.id,
                "rating": review.rating,
                "comment": review.comment,
                "createdAt": review.created_at.isoformat(),
                "user": (lambda person: {"id": person.id, "name": person.name})(
                    get_or_404(db, User, review.user_id)
                ),
            }
            for review in items
        ],
        meta,
    )


@router.post("/restaurants/{id}/reviews", tags=["reviews"], response_model=Envelope[dict[str, Any]])
def upsert_review(
    id: int, payload: ReviewInput, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    restaurant = get_or_404(db, Restaurant, id)
    if not restaurant.is_active:
        raise ApiError(404, "NOT_FOUND", "Không tìm thấy nhà hàng")
    review = db.scalar(select(Review).where(Review.user_id == user.id, Review.restaurant_id == id))
    if review:
        review.rating, review.comment, review.created_at = payload.rating, payload.comment, utcnow()
    else:
        review = Review(
            user_id=user.id, restaurant_id=id, rating=payload.rating, comment=payload.comment
        )
        db.add(review)
    db.flush()
    aggregate = db.execute(
        select(func.avg(Review.rating), func.count(Review.id)).where(Review.restaurant_id == id)
    ).one()
    restaurant.rating_avg, restaurant.rating_count = float(aggregate[0] or 0), int(aggregate[1])
    db.commit()
    db.refresh(review)
    return success(
        {
            "id": review.id,
            "rating": review.rating,
            "comment": review.comment,
            "createdAt": review.created_at.isoformat(),
        }
    )


@router.get("/favorites", tags=["favorites"], response_model=Envelope[dict[str, Any]])
def list_favorites(
    db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    rows = db.scalars(select(Favorite).where(Favorite.user_id == user.id)).all()
    foods = [
        food_json(food)
        for row in rows
        if row.target_type == "FOOD"
        and (food := db.get(Food, row.target_id)) is not None
        and food.is_active
    ]
    restaurants = [
        restaurant_json(item)
        for row in rows
        if row.target_type == "RESTAURANT"
        and (item := db.get(Restaurant, row.target_id)) is not None
        and item.is_active
    ]
    return success({"foods": foods, "restaurants": restaurants})


@router.post("/favorites", tags=["favorites"], response_model=Envelope[dict[str, Any]])
def add_favorite(
    payload: FavoriteInput, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    model = Food if payload.target_type == "FOOD" else Restaurant
    target = get_or_404(db, model, payload.target_id)
    if not target.is_active:
        raise ApiError(404, "NOT_FOUND", "Không tìm thấy dữ liệu")
    favorite = db.scalar(
        select(Favorite).where(
            Favorite.user_id == user.id,
            Favorite.target_type == payload.target_type,
            Favorite.target_id == payload.target_id,
        )
    )
    if favorite is None:
        favorite = Favorite(
            user_id=user.id, target_type=payload.target_type, target_id=payload.target_id
        )
        db.add(favorite)
        db.commit()
        db.refresh(favorite)
    return success(
        {"id": favorite.id, "targetType": favorite.target_type, "targetId": favorite.target_id}
    )


@router.delete(
    "/favorites/{targetType}/{targetId}",
    tags=["favorites"],
    response_model=Envelope[dict[str, bool]],
)
def remove_favorite(
    targetType: str,
    targetId: int,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> dict[str, Any]:
    if targetType not in {"FOOD", "RESTAURANT"}:
        raise ApiError(400, "VALIDATION", "targetType phải là FOOD hoặc RESTAURANT")
    favorite = db.scalar(
        select(Favorite).where(
            Favorite.user_id == user.id,
            Favorite.target_type == targetType,
            Favorite.target_id == targetId,
        )
    )
    if favorite is None:
        raise ApiError(404, "NOT_FOUND", "Không tìm thấy mục yêu thích")
    db.delete(favorite)
    db.commit()
    return success({"deleted": True})


def _candidate_profile(
    db: Session, user: User
) -> tuple[dict[str, Any], set[int], set[int], list[int]]:
    favorites = db.scalars(select(Favorite).where(Favorite.user_id == user.id)).all()
    favorite_restaurants = {row.target_id for row in favorites if row.target_type == "RESTAURANT"}
    favorite_food_ids = {row.target_id for row in favorites if row.target_type == "FOOD"}
    favorite_foods = [
        food_json(food)
        for food_id in favorite_food_ids
        if (food := db.get(Food, food_id)) is not None
    ]
    ratings = db.execute(
        select(Review.restaurant_id).where(Review.user_id == user.id, Review.rating >= 4)
    ).all()
    rated = {int(row[0]) for row in ratings}
    histories = db.scalars(
        select(SearchHistory)
        .where(SearchHistory.user_id == user.id)
        .order_by(SearchHistory.created_at.desc())
        .limit(20)
    ).all()
    searched = list(
        dict.fromkeys(food_id for row in histories for food_id in row.detected_food_ids)
    )
    avg_price = db.scalar(
        select(func.avg(Restaurant.price_level))
        .join(Favorite, Favorite.target_id == Restaurant.id)
        .where(Favorite.user_id == user.id, Favorite.target_type == "RESTAURANT")
    )
    profile = {
        "favFoods": [{"id": food["id"], "name": food["name"]} for food in favorite_foods],
        "favRestaurantIds": list(favorite_restaurants),
        "topRatedRestaurantIds": list(rated),
        "recentSearchFoodIds": searched,
        "avgPriceLevel": float(avg_price) if avg_price is not None else None,
    }
    return profile, favorite_restaurants, rated, searched


def _candidate_payload(db: Session, user: User) -> dict[str, Any]:
    profile, favorite_restaurants, rated, searched = _candidate_profile(db, user)
    search_match_ids: set[int] = set(searched)
    restaurants = db.scalars(
        select(Restaurant)
        .where(Restaurant.is_active.is_(True))
        .order_by(Restaurant.rating_avg.desc())
    ).all()
    enriched: list[dict[str, Any]] = []
    for restaurant in restaurants:
        links = db.execute(
            select(RestaurantFood, Food)
            .join(Food, Food.id == RestaurantFood.food_id)
            .where(RestaurantFood.restaurant_id == restaurant.id, Food.is_active.is_(True))
            .limit(3)
        ).all()
        enriched.append(
            {
                "id": restaurant.id,
                "name": restaurant.name,
                "district": restaurant.district,
                "priceLevel": restaurant.price_level,
                "open": restaurant.open_time,
                "close": restaurant.close_time,
                "mealSlots": restaurant.meal_slots.split(","),
                "foods": [food.name for _, food in links],
                "foodIds": [food.id for _, food in links],
                "foodDetails": [
                    {
                        **food_json(food),
                        "price": link.price,
                        "isSignature": link.is_signature,
                    }
                    for link, food in links
                ],
                "restaurant": restaurant_json(restaurant),
                "rating": restaurant.rating_avg,
                "isFav": restaurant.id in favorite_restaurants,
                "rated": restaurant.id in rated,
                "matchesSearch": bool({food.id for _, food in links} & search_match_ids),
            }
        )
    enriched.sort(
        key=lambda row: (
            not row["isFav"],
            not row["rated"],
            not row["matchesSearch"],
            -row["rating"],
        )
    )
    candidates = enriched[:40]
    return {"profile": profile, "candidates": candidates}


def _osm_candidate_payload(
    db: Session, user: User, nearby_origin: tuple[float, float] | None = None
) -> dict[str, Any]:
    profile, _, _, _ = _candidate_profile(db, user)
    try:
        places = osm_itinerary.search_restaurants(nearby_origin)
    except osm_itinerary.OSMDataError as exc:
        raise ApiError(503, "AI_UNAVAILABLE", str(exc)) from exc

    eateries = [p for p in places if p.get("amenity") not in {"cafe", "ice_cream"}]
    drink_spots = [p for p in places if p.get("amenity") in {"cafe", "ice_cream"}]
    balanced_places = eateries[:28] + drink_spots[:12]
    if len(balanced_places) < 40:
        seen_keys = {(p["osmType"], p["osmId"]) for p in balanced_places}
        for place in places:
            if (place["osmType"], place["osmId"]) not in seen_keys:
                balanced_places.append(place)
                seen_keys.add((place["osmType"], place["osmId"]))
                if len(balanced_places) >= 40:
                    break

    candidates: list[dict[str, Any]] = []
    for index, place in enumerate(balanced_places, start=1):
        candidate_id = -index
        restaurant = {
            **place,
            "id": candidate_id,
            "slug": f"osm-{place['osmType']}-{place['osmId']}",
            "source": "OPENSTREETMAP",
        }
        candidates.append(
            {
                "id": candidate_id,
                "name": place["name"],
                "district": place["district"],
                "priceLevel": None,
                "open": place["openTime"] or "00:00",
                "close": place["closeTime"] or "23:59",
                "mealSlots": place["eligibleSlots"],
                "hoursKnown": place["hoursKnown"],
                "foods": [],
                "foodIds": [],
                "foodDetails": [],
                "restaurant": restaurant,
                "rating": None,
                "isFav": False,
                "rated": False,
                "matchesSearch": False,
            }
        )

    if not candidates:
        raise ApiError(
            503, "AI_UNAVAILABLE", "OpenStreetMap hiện không có quán phù hợp để tạo lộ trình"
        )
    return {"profile": profile, "candidates": candidates}


def _groq_candidates(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    selected: list[dict[str, Any]] = []
    selected_ids: set[int] = set()

    for slot in SLOTS:
        for _ in range(_GROQ_CANDIDATES_PER_SLOT):
            candidate = next(
                (
                    row
                    for row in candidates
                    if row["id"] not in selected_ids and slot in row["mealSlots"]
                ),
                None,
            )
            if candidate is None:
                candidate = next(
                    (row for row in candidates if row["id"] not in selected_ids),
                    None,
                )
            if candidate is None or len(selected) >= _MAX_GROQ_CANDIDATES:
                break
            selected.append(candidate)
            selected_ids.add(candidate["id"])
        if len(selected) >= _MAX_GROQ_CANDIDATES:
            break

    return selected


def _groq_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    restaurant = candidate["restaurant"]
    restaurant_details = {
        key: restaurant[key]
        for key in (
            "id",
            "name",
            "address",
            "district",
            "lat",
            "lng",
            "openTime",
            "closeTime",
            "priceLevel",
            "ratingAvg",
            "description",
        )
    }
    restaurant_details["description"] = restaurant_details["description"][:160]
    food_details = [
        {
            key: food[key]
            for key in ("id", "name", "category", "description")
        }
        | {"price": food["price"], "isSignature": food["isSignature"]}
        for food in candidate["foodDetails"]
    ]
    for food in food_details:
        food["description"] = food["description"][:100]
    eligible_slots = [slot for slot in SLOTS if slot in candidate["mealSlots"]] or list(SLOTS)
    result = {
        "id": candidate["id"],
        "restaurant": restaurant_details,
        "foodDetails": food_details,
        "foodIds": candidate["foodIds"],
        "eligibleSlots": eligible_slots,
        "hoursKnown": candidate.get("hoursKnown", True),
        "rating": candidate["rating"],
        "isFav": candidate["isFav"],
        "rated": candidate["rated"],
        "matchesSearch": candidate["matchesSearch"],
    }
    if "distanceFromAddressKm" in candidate:
        result["distanceFromAddressKm"] = candidate["distanceFromAddressKm"]
    return result


def _ai_plan_validation_error(
    plan: list[dict[str, object]], candidates: list[dict[str, Any]]
) -> str | None:
    candidate_map = {int(row["id"]): row for row in candidates}
    if len(plan) != len(SLOTS):
        return f"expected {len(SLOTS)} stops, got {len(plan)}"
    slots = [row.get("slot") for row in plan]
    if any(not isinstance(slot, str) for slot in slots) or set(slots) != set(SLOTS):
        return "plan must contain each required meal slot exactly once"

    restaurants: set[int] = set()
    for row in plan:
        try:
            rid = int(row["restaurantId"])
            slot = str(row["slot"])
            candidate = candidate_map.get(rid)
            reason = row["reason"]
            if candidate is None:
                return f"restaurantId {rid} is not in the database candidates"
            if rid in restaurants:
                return f"restaurantId {rid} is used more than once"
            if not isinstance(reason, str) or len(reason) > 120:
                return f"reason for {slot} must be a string of at most 120 characters"
            if slot not in candidate["mealSlots"] and slot not in SLOTS:
                return f"restaurantId {rid} does not serve the {slot} meal slot"
            food_id = row.get("foodId")
            if food_id is not None and int(food_id) not in candidate["foodIds"]:
                return f"foodId {food_id} does not belong to restaurantId {rid}"
            restaurants.add(rid)
        except (KeyError, TypeError, ValueError):
            return "plan contains an invalid restaurantId, slot, or foodId"
    return None


def _snapshot_plan(
    plan: list[dict[str, object]], candidates: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    candidate_map = {int(row["id"]): row for row in candidates}
    snapshots: list[dict[str, Any]] = []
    for row in plan:
        candidate = candidate_map[int(row["restaurantId"])]
        snapshot: dict[str, Any] = {
            "slot": row["slot"],
            "restaurant": candidate["restaurant"],
            "reason": row["reason"],
        }
        food_id = row.get("foodId")
        if food_id is not None:
            food = next(
                (item for item in candidate["foodDetails"] if item["id"] == int(food_id)),
                None,
            )
            if food is None:
                raise ValueError("Selected food is missing from restaurant candidate")
            snapshot["food"] = food
        snapshots.append(snapshot)
    return snapshots


@router.get("/itinerary/address-suggestions", tags=["itinerary"], response_model=Envelope[list[dict[str, Any]]])
def suggest_itinerary_addresses(
    q: str = Query(default="", max_length=240),
    user: User = Depends(current_user),
) -> dict[str, Any]:
    return success(_suggest_addresses(q))


@router.post("/itinerary/generate", tags=["itinerary"], response_model=Envelope[dict[str, Any]])
def generate_itinerary(
    payload: ItineraryInput, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    try:
        chosen_date = date_type.fromisoformat(payload.date) if payload.date else date_type.today()
    except ValueError as exc:
        raise ApiError(400, "VALIDATION", "Ngày không hợp lệ") from exc
    if payload.date and chosen_date.isoformat() != payload.date:
        raise ApiError(400, "VALIDATION", "Ngày phải theo định dạng YYYY-MM-DD")
    nearby_origin = None
    if payload.nearby_lat is not None and payload.nearby_lng is not None:
        _validate_coordinates(payload.nearby_lat, payload.nearby_lng)
        nearby_origin = (payload.nearby_lat, payload.nearby_lng)
    elif payload.nearby_address:
        nearby_origin = _geocode(payload.nearby_address)
        _validate_coordinates(*nearby_origin)

    use_backend_data = settings.ai_itinerary_use_backend_data
    context = (
        _candidate_payload(db, user)
        if use_backend_data
        else _osm_candidate_payload(db, user, nearby_origin)
    )
    candidate_pool = context["candidates"]
    if nearby_origin:
        candidate_pool = [
            {
                **candidate,
                "distanceFromAddressKm": round(
                    osm_itinerary.distance_km(
                        nearby_origin,
                        candidate["restaurant"]["lat"],
                        candidate["restaurant"]["lng"],
                    ),
                    2,
                ),
            }
            for candidate in candidate_pool
        ]
        candidate_pool.sort(key=lambda candidate: candidate["distanceFromAddressKm"])
    selected_candidates = _groq_candidates(candidate_pool)
    if not use_backend_data and len(selected_candidates) < len(SLOTS):
        raise ApiError(
            503,
            "AI_UNAVAILABLE",
            "OpenStreetMap chưa có đủ quán để ghép các khung giờ trong lộ trình",
        )
    ai_payload: dict[str, Any] = {
        "date": chosen_date.isoformat(),
        "slots": list(SLOTS),
        "profile": {
            **context["profile"],
            **({"prioritizeNearby": True} if nearby_origin else {}),
        },
        "prioritizeNearby": nearby_origin is not None,
        "candidates": [_groq_candidate(row) for row in selected_candidates],
    }
    hash_payload = {"date": chosen_date.isoformat(), "slots": list(SLOTS), **context}
    if nearby_origin:
        hash_payload = {
            "date": chosen_date.isoformat(),
            "slots": list(SLOTS),
            "profile": context["profile"],
            "useBackendData": use_backend_data,
        }
    encoded = json.dumps(hash_payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    hash_input = f"{user.id}{chosen_date.isoformat()}{encoded}"
    if nearby_origin:
        location_fingerprint = hmac.new(
            settings.secret_key.encode(),
            f"{user.id}:{nearby_origin[0]:.4f}:{nearby_origin[1]:.4f}".encode(),
            hashlib.sha256,
        ).hexdigest()
        hash_input += location_fingerprint
    if payload.force_new:
        hash_input += uuid.uuid4().hex
    input_hash = hashlib.sha1(hash_input.encode()).hexdigest()
    cached = db.scalar(
        select(Itinerary).where(
            Itinerary.user_id == user.id,
            Itinerary.date == chosen_date.isoformat(),
            Itinerary.input_hash == input_hash,
        )
    )
    if cached:
        logger.info("Returning cached %s itinerary id=%s", cached.source, cached.id)
        return success(_itinerary_json(db, cached))
    since = utcnow() - timedelta(hours=1)
    count = (
        db.scalar(
            select(func.count(Itinerary.id)).where(
                Itinerary.user_id == user.id, Itinerary.created_at >= since
            )
        )
        or 0
    )
    if count >= 5:
        raise ApiError(429, "RATE_LIMIT", "Bạn đã tạo tối đa 5 lịch trình trong một giờ")
    try:
        selected_plan = ai_itinerary.generate_plan(ai_payload)
        validation_error = _ai_plan_validation_error(selected_plan, context["candidates"])
        if validation_error:
            logger.warning(
                "AI itinerary plan rejected by backend validation (%s): %s",
                validation_error,
                json.dumps(selected_plan, ensure_ascii=False, separators=(",", ":")),
            )
            raise ValueError(validation_error)
        logger.info(
            "AI itinerary plan accepted: %s",
            json.dumps(selected_plan, ensure_ascii=False, separators=(",", ":")),
        )
        source = "AI"
    except (ApiError, ValueError, TypeError, KeyError) as exc:
        logger.warning(
            "Itinerary AI failed or returned an invalid plan (%s): %s; using FALLBACK",
            type(exc).__name__,
            getattr(exc, "message", str(exc)),
        )
        from app.services.itinerary_fallback import build_fallback

        fallback_payload = hash_payload
        if nearby_origin:
            fallback_payload = {
                **hash_payload,
                "profile": {**context["profile"], "prioritizeNearby": True},
                "candidates": candidate_pool,
            }
        selected_plan = build_fallback(fallback_payload)
        source = "FALLBACK"
    plan = _snapshot_plan(selected_plan, context["candidates"])
    if not use_backend_data:
        osm_itinerary.add_commons_images(plan)
    itinerary = Itinerary(
        user_id=user.id,
        date=chosen_date.isoformat(),
        plan_json=plan,
        source=source,
        input_hash=input_hash,
    )
    db.add(itinerary)
    db.commit()
    db.refresh(itinerary)
    return success(_itinerary_json(db, itinerary))


def _itinerary_json(db: Session, itinerary: Itinerary) -> dict[str, Any]:
    plan: list[dict[str, Any]] = []
    for row in itinerary.plan_json:
        restaurant_snapshot = row.get("restaurant")
        if isinstance(restaurant_snapshot, dict):
            item: dict[str, Any] = {
                "slot": row["slot"],
                "restaurant": restaurant_snapshot,
                "reason": row["reason"],
            }
            if isinstance(row.get("food"), dict):
                item["food"] = row["food"]
            plan.append(item)
            continue
        restaurant = db.get(Restaurant, int(row["restaurantId"]))
        if restaurant is None:
            continue
        item: dict[str, Any] = {
            "slot": row["slot"],
            "restaurant": restaurant_json(restaurant),
            "reason": row["reason"],
        }
        if row.get("foodId") is not None and (food := db.get(Food, int(row["foodId"]))) is not None:
            item["food"] = food_json(food)
        plan.append(item)
    return {"id": itinerary.id, "date": itinerary.date, "source": itinerary.source, "plan": plan}


@router.get("/itinerary", tags=["itinerary"], response_model=Envelope[list[dict[str, Any]]])
def list_itineraries(
    db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    rows = db.scalars(
        select(Itinerary)
        .where(Itinerary.user_id == user.id)
        .order_by(Itinerary.created_at.desc())
        .limit(10)
    ).all()
    return success([_itinerary_json(db, row) for row in rows])


@router.get("/itinerary/{id}", tags=["itinerary"], response_model=Envelope[dict[str, Any]])
def get_itinerary(
    id: int, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    itinerary = get_or_404(db, Itinerary, id)
    if itinerary.user_id != user.id:
        raise ApiError(403, "FORBIDDEN", "Bạn không có quyền xem lịch trình này")
    return success(_itinerary_json(db, itinerary))


@router.delete("/itinerary", tags=["itinerary"], response_model=Envelope[dict[str, int]])
def delete_itineraries(
    db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    result = db.execute(delete(Itinerary).where(Itinerary.user_id == user.id))
    db.commit()
    return success({"deletedCount": max(result.rowcount or 0, 0)})


@router.delete(
    "/itinerary/{id}", tags=["itinerary"], response_model=Envelope[dict[str, bool]]
)
def delete_itinerary(
    id: int, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    itinerary = get_or_404(db, Itinerary, id)
    if itinerary.user_id != user.id:
        raise ApiError(403, "FORBIDDEN", "Bạn không có quyền xóa lịch trình này")
    db.delete(itinerary)
    db.commit()
    return success({"deleted": True})


@router.get("/articles", tags=["articles"], response_model=Envelope[list[dict[str, Any]]])
def list_articles(
    page: int = Query(1, ge=1), limit: int = Query(12, ge=1, le=50), db: Session = Depends(get_db)
) -> dict[str, Any]:
    query = (
        select(Article).where(Article.is_published.is_(True)).order_by(Article.published_at.desc())
    )
    items, meta = _page(db.scalars(query), page, limit)
    return success([article_json(item) for item in items], meta)


@router.get("/articles/{slug}", tags=["articles"], response_model=Envelope[dict[str, Any]])
def get_article(slug: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    item = db.scalar(select(Article).where(Article.slug == slug, Article.is_published.is_(True)))
    if item is None:
        raise ApiError(404, "NOT_FOUND", "Không tìm thấy bài viết")
    return success(article_json(item))


@router.get("/admin/stats", tags=["admin"], response_model=Envelope[dict[str, int]])
def admin_stats(db: Session = Depends(get_db), user: User = Depends(admin_user)) -> dict[str, Any]:
    since = utcnow() - timedelta(days=7)
    return success(
        {
            "users": int(db.scalar(select(func.count(User.id))) or 0),
            "restaurants": int(
                db.scalar(select(func.count(Restaurant.id)).where(Restaurant.is_active.is_(True)))
                or 0
            ),
            "foods": int(
                db.scalar(select(func.count(Food.id)).where(Food.is_active.is_(True))) or 0
            ),
            "reviews": int(db.scalar(select(func.count(Review.id))) or 0),
            "searches7d": int(
                db.scalar(
                    select(func.count(SearchHistory.id)).where(SearchHistory.created_at >= since)
                )
                or 0
            ),
        }
    )


@router.get("/admin/users", tags=["admin"], response_model=Envelope[list[dict[str, Any]]])
def admin_users(
    q: str | None = None,
    page: int = Query(1, ge=1),
    db: Session = Depends(get_db),
    user: User = Depends(admin_user),
) -> dict[str, Any]:
    query = select(User)
    if q:
        query = query.where(or_(User.email.ilike(f"%{q}%"), User.name.ilike(f"%{q}%")))
    items, meta = _page(db.scalars(query.order_by(User.id)), page, 12)
    return success([user_json(item) for item in items], meta)


@router.patch("/admin/users/{id}/ban", tags=["admin"], response_model=Envelope[dict[str, Any]])
def ban_user(
    id: int, payload: BanInput, db: Session = Depends(get_db), user: User = Depends(admin_user)
) -> dict[str, Any]:
    target = get_or_404(db, User, id)
    if target.id == user.id or target.role == "ADMIN":
        raise ApiError(403, "FORBIDDEN", "Không thể khóa tài khoản quản trị viên")
    target.is_banned = payload.banned
    target.ban_reason = payload.reason if payload.banned else None
    db.commit()
    return success(user_json(target))


def _restaurant_values(payload: RestaurantInput) -> dict[str, Any]:
    values = payload.model_dump()
    lat, lng = values.get("lat"), values.get("lng")
    if lat is None or lng is None:
        lat, lng = _geocode(payload.address)
    _validate_coordinates(float(lat), float(lng))
    values["lat"], values["lng"] = float(lat), float(lng)
    values["meal_slots"] = ",".join(payload.meal_slots)
    return values


@router.post("/admin/restaurants", tags=["admin"], response_model=Envelope[dict[str, Any]])
def create_restaurant(
    payload: RestaurantInput, db: Session = Depends(get_db), user: User = Depends(admin_user)
) -> dict[str, Any]:
    restaurant = Restaurant(**_restaurant_values(payload))
    db.add(restaurant)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "CONFLICT", "Slug nhà hàng đã tồn tại") from exc
    db.refresh(restaurant)
    return success(restaurant_json(restaurant))


@router.put("/admin/restaurants/{id}", tags=["admin"], response_model=Envelope[dict[str, Any]])
def update_restaurant(
    id: int,
    payload: RestaurantInput,
    db: Session = Depends(get_db),
    user: User = Depends(admin_user),
) -> dict[str, Any]:
    restaurant = get_or_404(db, Restaurant, id)
    for key, value in _restaurant_values(payload).items():
        setattr(restaurant, key, value)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "CONFLICT", "Slug nhà hàng đã tồn tại") from exc
    return success(restaurant_json(restaurant))


@router.delete("/admin/restaurants/{id}", tags=["admin"], response_model=Envelope[dict[str, bool]])
def delete_restaurant(
    id: int, db: Session = Depends(get_db), user: User = Depends(admin_user)
) -> dict[str, Any]:
    restaurant = get_or_404(db, Restaurant, id)
    restaurant.is_active = False
    db.commit()
    return success({"deleted": True})


@router.post("/admin/foods", tags=["admin"], response_model=Envelope[dict[str, Any]])
def create_food(
    payload: FoodInput, db: Session = Depends(get_db), user: User = Depends(admin_user)
) -> dict[str, Any]:
    if (
        payload.category not in {"noodle", "seafood", "snack", "dessert", "drink", "other"}
        or payload.price_max < payload.price_min
    ):
        raise ApiError(400, "VALIDATION", "Thông tin món ăn không hợp lệ")
    food = Food(**payload.model_dump())
    db.add(food)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "CONFLICT", "Slug hoặc nhãn AI đã tồn tại") from exc
    db.refresh(food)
    return success(food_json(food))


@router.put("/admin/foods/{id}", tags=["admin"], response_model=Envelope[dict[str, Any]])
def update_food(
    id: int, payload: FoodInput, db: Session = Depends(get_db), user: User = Depends(admin_user)
) -> dict[str, Any]:
    food = get_or_404(db, Food, id)
    if (
        payload.category not in {"noodle", "seafood", "snack", "dessert", "drink", "other"}
        or payload.price_max < payload.price_min
    ):
        raise ApiError(400, "VALIDATION", "Thông tin món ăn không hợp lệ")
    for key, value in payload.model_dump().items():
        setattr(food, key, value)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "CONFLICT", "Slug hoặc nhãn AI đã tồn tại") from exc
    return success(food_json(food))


@router.delete("/admin/foods/{id}", tags=["admin"], response_model=Envelope[dict[str, bool]])
def delete_food(
    id: int, db: Session = Depends(get_db), user: User = Depends(admin_user)
) -> dict[str, Any]:
    food = get_or_404(db, Food, id)
    food.is_active = False
    db.commit()
    return success({"deleted": True})


def _save_article(
    payload: ArticleInput, author_id: int, existing: Article | None = None
) -> Article:
    values = payload.model_dump()
    if existing is None:
        existing = Article(
            **values, author_id=author_id, published_at=utcnow() if payload.is_published else None
        )
    else:
        for key, value in values.items():
            setattr(existing, key, value)
        existing.published_at = (
            utcnow()
            if payload.is_published and existing.published_at is None
            else existing.published_at
        )
    return existing


@router.post("/admin/articles", tags=["admin"], response_model=Envelope[dict[str, Any]])
def create_article(
    payload: ArticleInput, db: Session = Depends(get_db), user: User = Depends(admin_user)
) -> dict[str, Any]:
    article = _save_article(payload, user.id)
    db.add(article)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "CONFLICT", "Slug bài viết đã tồn tại") from exc
    db.refresh(article)
    return success(article_json(article))


@router.put("/admin/articles/{id}", tags=["admin"], response_model=Envelope[dict[str, Any]])
def update_article(
    id: int, payload: ArticleInput, db: Session = Depends(get_db), user: User = Depends(admin_user)
) -> dict[str, Any]:
    article = get_or_404(db, Article, id)
    _save_article(payload, user.id, article)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(409, "CONFLICT", "Slug bài viết đã tồn tại") from exc
    return success(article_json(article))


@router.delete("/admin/articles/{id}", tags=["admin"], response_model=Envelope[dict[str, bool]])
def delete_article(
    id: int, db: Session = Depends(get_db), user: User = Depends(admin_user)
) -> dict[str, Any]:
    article = get_or_404(db, Article, id)
    db.delete(article)
    db.commit()
    return success({"deleted": True})


@router.get("/health", tags=["health"], response_model=Envelope[dict[str, str]])
def health() -> dict[str, Any]:
    return success({"status": "ok"})


UPLOAD_ROOT = Path(__file__).resolve().parents[2] / "uploads"   # server/uploads
PREDICTION_DIR = UPLOAD_ROOT / "predictions"
MAX_PREDICT_IMAGE_BYTES = 10 * 1024 * 1024
_ai_lock = threading.Lock()


def _run_prediction(
    image_bytes: bytes,
    yolo_model: str | None = None,
    cnn_model: str | None = None,
) -> dict[str, Any]:
    # Nạp lười: thiếu file model thì chỉ endpoint này lỗi 503, app vẫn khởi động bình thường
    try:
        from app.services.ai_service import process_image_and_predict
    except (FileNotFoundError, ImportError) as exc:
        logger.error("AI service unavailable: %s", exc)
        raise ApiError(503, "AI_UNAVAILABLE", "Dịch vụ nhận diện tạm thời không khả dụng") from exc
    with _ai_lock:  # tránh nhiều luồng cùng chạy YOLO/CNN một lúc
        return process_image_and_predict(
            image_bytes,
            yolo_model_id=yolo_model,
            cnn_model_id=cnn_model,
        )


@router.get("/models", tags=["search"], response_model=Envelope[dict[str, Any]])
def list_ai_models() -> dict[str, Any]:
    try:
        from app.services.ai_service import get_available_models
    except (FileNotFoundError, ImportError) as exc:
        logger.error("AI service unavailable: %s", exc)
        raise ApiError(503, "AI_UNAVAILABLE", "Dịch vụ nhận diện tạm thời không khả dụng") from exc
    return success(get_available_models())


def _save_prediction_image(image_bytes: bytes) -> str:
    PREDICTION_DIR.mkdir(parents=True, exist_ok=True)
    image = ImageOps.exif_transpose(Image.open(io.BytesIO(image_bytes))).convert("RGB")
    name = f"{uuid.uuid4().hex}.jpg"
    image.save(PREDICTION_DIR / name, "JPEG", quality=90, optimize=True)
    return f"predictions/{name}"


@router.post("/predict", tags=["search"], response_model=Envelope[dict[str, Any]])
def predict_food(
    file: UploadFile = File(...),
    yolo_model: str | None = Form(None),
    cnn_model: str | None = Form(None),
    yolo_model_q: str | None = Query(None, alias="yolo_model"),
    cnn_model_q: str | None = Query(None, alias="cnn_model"),
    user: User | None = Depends(optional_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    # 1. Kiểm tra định dạng file
    if not file.content_type or not file.content_type.startswith("image/"):
        raise ApiError(400, "VALIDATION", "Vui lòng tải lên file hình ảnh hợp lệ.")

    # 2. Đọc file dưới dạng bytes (giới hạn 10MB)
    image_bytes = file.file.read(MAX_PREDICT_IMAGE_BYTES + 1)
    if len(image_bytes) > MAX_PREDICT_IMAGE_BYTES:
        raise ApiError(400, "VALIDATION", "Ảnh phải có dung lượng tối đa 10MB")

    selected_yolo = yolo_model or yolo_model_q
    selected_cnn = cnn_model or cnn_model_q

    # 3. Gọi hàm xử lý AI từ service
    try:
        result = _run_prediction(
            image_bytes,
            yolo_model=selected_yolo,
            cnn_model=selected_cnn,
        )
    except ValueError as exc:  # lỗi đọc ảnh từ ai_service
        raise ApiError(400, "VALIDATION", str(exc)) from exc
    except ApiError:
        raise
    except Exception as exc:
        logger.exception("Prediction error")
        raise ApiError(500, "INTERNAL", "Đã có lỗi xảy ra trong quá trình nhận diện.") from exc

    # 4. Đã đăng nhập và nhận diện được món -> lưu lịch sử (khử trùng food_id theo lớp khi có nhiều đĩa cùng món)
    if user and result.get("success"):
        image_path: str | None = None
        try:
            unique_names = list(dict.fromkeys(dish["class_name"] for dish in result["dishes"]))
            food_ids = {
                food.ai_label: food.id
                for food in db.scalars(
                    select(Food).where(Food.ai_label.in_(unique_names), Food.is_active.is_(True))
                )
            }
            image_path = _save_prediction_image(image_bytes)
            history = SearchHistory(
                user_id=user.id,
                detected_food_ids=[food_ids[name] for name in unique_names if name in food_ids],
                image_path=image_path,
                result_json=result,
            )
            db.add(history)
            db.commit()
            db.refresh(history)
            result = {**result, "history_id": history.id, "image_url": f"/uploads/{image_path}"}
        except Exception:
            db.rollback()
            if image_path:
                (UPLOAD_ROOT / image_path).unlink(missing_ok=True)
            logger.exception("Could not save prediction history")

    return success(result)