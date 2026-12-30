from typing import Any

SLOTS = {
    "lunch": ("11:00", "13:00", "Thưởng thức bữa trưa món ngon địa phương."),
    "snack": ("15:00", "17:00", "Dừng chân thưởng thức thức uống và món nhẹ buổi chiều."),
    "dinner": ("18:00", "21:00", "Khép lại ngày bằng một bữa tối đáng nhớ."),
}

_DRINK_AMENITIES = {"cafe", "ice_cream"}
_FOOD_AMENITIES = {"restaurant", "fast_food", "food_court"}
_DRINK_KEYWORDS = ("cafe", "cà phê", "coffee", "trà sữa", "trà chanh", "chè", "kem", "sinh tố", "nước ép", "drink")


def _is_drink_venue(row: dict[str, Any]) -> bool:
    restaurant = row.get("restaurant") if isinstance(row.get("restaurant"), dict) else {}
    amenity = str(restaurant.get("amenity") or "").casefold()
    if amenity in _DRINK_AMENITIES:
        return True
    if amenity in _FOOD_AMENITIES:
        return False

    food_details = row.get("foodDetails") if isinstance(row.get("foodDetails"), list) else []
    if food_details:
        categories = {str(item.get("category") or "") for item in food_details if isinstance(item, dict)}
        if categories and categories <= {"drink", "dessert"}:
            return True
        if categories - {"drink", "dessert"}:
            return False

    name = str(row.get("name") or restaurant.get("name") or "").casefold()
    return any(keyword in name for keyword in _DRINK_KEYWORDS)


def build_fallback(payload: dict[str, Any]) -> list[dict[str, Any]]:
    profile = payload.get("profile", {})
    candidates = payload.get("candidates", [])
    if not isinstance(profile, dict) or not isinstance(candidates, list):
        return []
    favorites = set(profile.get("favRestaurantIds", []))
    rated = set(profile.get("topRatedRestaurantIds", []))
    search_ids = set(profile.get("recentSearchFoodIds", []))
    used: set[int] = set()
    plan: list[dict[str, Any]] = []
    for slot in SLOTS:
        unused = [
            row
            for row in candidates
            if isinstance(row, dict) and row.get("id") not in used
        ]
        options = [row for row in unused if slot in row.get("mealSlots", [])] or unused
        if not options:
            continue

        def venue_priority(row: dict[str, Any]) -> int:
            is_drink = _is_drink_venue(row)
            if slot == "snack":
                return 1 if is_drink else 0
            return 0 if is_drink else 1

        def score(row: dict[str, Any]) -> float:
            if profile.get("prioritizeNearby"):
                return -float(row.get("distanceFromAddressKm") or 0)
            restaurant_id = row["id"]
            matching_foods = set(row.get("foodIds", [])) & search_ids
            return (
                3 * (restaurant_id in favorites)
                + 2 * (restaurant_id in rated)
                + bool(matching_foods)
                + float(row.get("rating") or 0) / 5
            )

        selected = max(
            options,
            key=lambda row: (
                venue_priority(row),
                score(row),
                float(row.get("rating") or 0),
                -int(row["id"]),
            ),
        )
        selected_id = int(selected["id"])
        used.add(selected_id)
        matching = [
            int(food_id) for food_id in selected.get("foodIds", []) if int(food_id) in search_ids
        ]
        plan.append(
            {
                "slot": slot,
                "restaurantId": selected_id,
                "foodId": matching[0] if matching else (selected.get("foodIds") or [None])[0],
                "reason": SLOTS[slot][2],
            }
        )
    return plan
