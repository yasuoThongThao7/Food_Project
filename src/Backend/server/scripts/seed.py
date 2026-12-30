import sys
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings
from app.core.security import hash_password
from app.db import Base, SessionLocal, engine
from app.models import Article, Food, Restaurant, RestaurantFood, Review, User, utcnow

FOOD_DATA = [
    ("mi-quang", "Mì Quảng", "noodle"),
    ("banh-trang-cuon-thit-heo", "Bánh tráng cuốn thịt heo", "snack"),
    ("bun-cha-ca", "Bún chả cá", "noodle"),
    ("banh-xeo", "Bánh xèo", "snack"),
    ("bun-mam-nem", "Bún mắm nêm", "noodle"),
    ("banh-beo", "Bánh bèo", "snack"),
    ("nem-lui", "Nem lụi", "snack"),
    ("hai-san", "Hải sản", "seafood"),
    ("che", "Chè", "dessert"),
    ("ca-phe-muoi", "Cà phê muối", "drink"),
    ("cao-lau", "Cao lầu", "noodle"),
    ("banh-nam", "Bánh nậm", "snack"),
    ("goi-ca-nam-o", "Gỏi cá Nam Ô", "seafood"),
    ("oc-hut", "Ốc hút", "seafood"),
    ("my-quang-ech", "Mì Quảng ếch", "noodle"),
    ("banh-canh", "Bánh canh", "noodle"),
    ("kem-bo", "Kem bơ", "dessert"),
    ("sua-chua-muon", "Sữa chua muối", "dessert"),
    ("nuoc-mia", "Nước mía", "drink"),
    ("banh-mi", "Bánh mì", "snack"),
]
RESTAURANT_LOCATIONS: list[tuple[str, str, str, float, float]] = [
    ("Quán Bà Mua", "19 Trần Bình Trọng, Hải Châu, Đà Nẵng", "Hải Châu", 16.065961, 108.218679),
    ("Mì Quảng 1A", "1A Hải Phòng, Hải Châu, Đà Nẵng", "Hải Châu", 16.072056, 108.215793),
    ("Bếp Trần", "11 Nguyễn Văn Linh, Hải Châu, Đà Nẵng", "Hải Châu", 16.060902, 108.221727),
    ("Bún Chả Cá Bà Lữ", "319 Hùng Vương, Thanh Khê, Đà Nẵng", "Thanh Khê", 16.066662, 108.211143),
    ("Bánh Xèo Bà Dưỡng", "K280/23 Hoàng Diệu, Hải Châu, Đà Nẵng", "Hải Châu", 16.058855, 108.21644),
    ("Mì Quảng Ếch Bếp Trang", "441 Ông Ích Khiêm, Hải Châu, Đà Nẵng", "Hải Châu", 16.061983, 108.216348),
    ("Hải Sản Bé Mặn", "Lô 8 Võ Nguyên Giáp, Sơn Trà, Đà Nẵng", "Sơn Trà", 16.081365, 108.247222),
    ("Chè Liên", "175 Hải Phòng, Thanh Khê, Đà Nẵng", "Thanh Khê", 16.069809, 108.205685),
    ("Bánh Bèo Bà Tiên", "K164/1 Hoàng Diệu, Hải Châu, Đà Nẵng", "Hải Châu", 16.055589, 108.214952),
    ("Nem Lụi Bà Hạnh", "205 Hùng Vương, Hải Châu, Đà Nẵng", "Hải Châu", 16.067895, 108.21721),
    ("Bún Mắm Vân", "K23/14 Trần Kế Xương, Hải Châu, Đà Nẵng", "Hải Châu", 16.067135, 108.216869),
    ("Cao Lầu Phố Hội", "168 Lê Lợi, Hải Châu, Đà Nẵng", "Hải Châu", 16.07829, 108.219432),
    ("Ốc Hút Cô Ta", "120 Lê Thanh Nghị, Hải Châu, Đà Nẵng", "Hải Châu", 16.033031, 108.218611),
    ("Gỏi Cá Nam Ô", "972 Nguyễn Lương Bằng, Liên Chiểu, Đà Nẵng", "Liên Chiểu", 16.081894, 108.146353),
    ("Bánh Canh Ruộng", "20 Hà Thị Thân, Sơn Trà, Đà Nẵng", "Sơn Trà", 16.05971, 108.231565),
    ("Kem Bơ Cô Vân", "Chợ Bắc Mỹ An, Ngũ Hành Sơn, Đà Nẵng", "Ngũ Hành Sơn", 16.041682, 108.242477),
    ("Bánh Mì Đồng Tiến", "75 Phan Đăng Lưu, Hải Châu, Đà Nẵng", "Hải Châu", 16.036924, 108.217727),
    ("Cà Phê Muối Nhà", "88 Nguyễn Văn Thoại, Ngũ Hành Sơn, Đà Nẵng", "Ngũ Hành Sơn", 16.057331, 108.243617),
    ("Hải Sản Năm Đảnh", "K139/H59/38 Trần Quang Khải, Sơn Trà, Đà Nẵng", "Sơn Trà", 16.104195, 108.251751),
    ("Quán Ăn Nhà", "125 Nguyễn Hữu Thọ, Cẩm Lệ, Đà Nẵng", "Cẩm Lệ", 16.019188, 108.211557),
    ("Mì Quảng Cô Sáu", "397 Trần Hưng Đạo, Sơn Trà, Đà Nẵng", "Sơn Trà", 16.077345, 108.228861),
    ("Bún Chả Cá Ông Tạ", "113A Nguyễn Chí Thanh, Hải Châu, Đà Nẵng", "Hải Châu", 16.07379, 108.221697),
    ("Bếp Miền Trung", "52 Cách Mạng Tháng Tám, Cẩm Lệ, Đà Nẵng", "Cẩm Lệ", 16.015393, 108.201325),
    ("Quán Đặc Sản Đà Thành", "102 Tôn Đức Thắng, Liên Chiểu, Đà Nẵng", "Liên Chiểu", 16.072772, 108.152153),
    ("Bánh Xèo Miền Trung", "45 Ngô Quyền, Sơn Trà, Đà Nẵng", "Sơn Trà", 16.090701, 108.242762),
    ("Ăn Vặt Sơn Trà", "210 Phạm Văn Đồng, Sơn Trà, Đà Nẵng", "Sơn Trà", 16.070565, 108.237094),
    ("Hải Sản Thanh Hiền", "15 Nguyễn Tất Thành, Thanh Khê, Đà Nẵng", "Thanh Khê", 16.074238, 108.203489),
    ("Chè Xoa Xoa", "46 Trần Bình Trọng, Hải Châu, Đà Nẵng", "Hải Châu", 16.066053, 108.218475),
    ("Bánh Tráng Cuốn Đại Lộc", "97 Trưng Nữ Vương, Hải Châu, Đà Nẵng", "Hải Châu", 16.05902, 108.221313),
    ("Quán Ngon Hải Châu", "60 Lê Thanh Nghị, Hải Châu, Đà Nẵng", "Hải Châu", 16.041718, 108.215705),
]
RESTAURANT_NAMES = [item[0] for item in RESTAURANT_LOCATIONS]
SLOTS = ["breakfast", "lunch", "snack", "dinner"]
RESTAURANT_MENUS: dict[str, list[tuple[str, int, bool]]] = {
    "da-nang-quan-01": [("mi-quang", 45000, True), ("my-quang-ech", 55000, False), ("banh-trang-cuon-thit-heo", 75000, False)],
    "da-nang-quan-02": [("mi-quang", 45000, True), ("my-quang-ech", 55000, False), ("nuoc-mia", 15000, False)],
    "da-nang-quan-03": [("banh-trang-cuon-thit-heo", 85000, True), ("mi-quang", 50000, False), ("banh-xeo", 65000, False)],
    "da-nang-quan-04": [("bun-cha-ca", 40000, True), ("banh-canh", 35000, False), ("nuoc-mia", 15000, False)],
    "da-nang-quan-05": [("banh-xeo", 60000, True), ("nem-lui", 50000, True), ("bun-mam-nem", 35000, False)],
    "da-nang-quan-06": [("my-quang-ech", 65000, True), ("mi-quang", 50000, False), ("banh-trang-cuon-thit-heo", 80000, False)],
    "da-nang-quan-07": [("hai-san", 180000, True), ("oc-hut", 55000, False), ("goi-ca-nam-o", 110000, False)],
    "da-nang-quan-08": [("che", 30000, True), ("kem-bo", 35000, False), ("sua-chua-muon", 20000, False)],
    "da-nang-quan-09": [("banh-beo", 25000, True), ("banh-nam", 25000, True), ("nuoc-mia", 15000, False)],
    "da-nang-quan-10": [("nem-lui", 45000, True), ("banh-xeo", 55000, False), ("bun-mam-nem", 35000, False)],
    "da-nang-quan-11": [("bun-mam-nem", 35000, True), ("nem-lui", 45000, False), ("nuoc-mia", 15000, False)],
    "da-nang-quan-12": [("cao-lau", 45000, True), ("mi-quang", 45000, False), ("che", 25000, False)],
    "da-nang-quan-13": [("oc-hut", 40000, True), ("hai-san", 120000, False), ("sua-chua-muon", 18000, False)],
    "da-nang-quan-14": [("goi-ca-nam-o", 95000, True), ("hai-san", 140000, False), ("oc-hut", 45000, False)],
    "da-nang-quan-15": [("banh-canh", 30000, True), ("bun-cha-ca", 35000, False), ("nuoc-mia", 15000, False)],
    "da-nang-quan-16": [("kem-bo", 30000, True), ("che", 25000, False), ("sua-chua-muon", 18000, False)],
    "da-nang-quan-17": [("banh-mi", 25000, True), ("ca-phe-muoi", 25000, False), ("nuoc-mia", 15000, False)],
    "da-nang-quan-18": [("ca-phe-muoi", 28000, True), ("banh-mi", 25000, False), ("sua-chua-muon", 20000, False)],
    "da-nang-quan-19": [("hai-san", 150000, True), ("oc-hut", 50000, False), ("goi-ca-nam-o", 100000, False)],
    "da-nang-quan-20": [("mi-quang", 45000, True), ("cao-lau", 45000, False), ("bun-mam-nem", 35000, False)],
    "da-nang-quan-21": [("mi-quang", 40000, True), ("my-quang-ech", 55000, False), ("cao-lau", 45000, False)],
    "da-nang-quan-22": [("bun-cha-ca", 42000, True), ("banh-canh", 38000, False), ("sua-chua-muon", 18000, False)],
    "da-nang-quan-23": [("banh-beo", 28000, True), ("banh-nam", 28000, False), ("bun-mam-nem", 38000, False)],
    "da-nang-quan-24": [("banh-trang-cuon-thit-heo", 80000, True), ("mi-quang", 48000, False), ("banh-xeo", 60000, False)],
    "da-nang-quan-25": [("banh-xeo", 55000, True), ("nem-lui", 45000, False), ("nuoc-mia", 15000, False)],
    "da-nang-quan-26": [("oc-hut", 35000, True), ("sua-chua-muon", 18000, False), ("kem-bo", 30000, False), ("banh-mi", 22000, False)],
    "da-nang-quan-27": [("hai-san", 160000, True), ("goi-ca-nam-o", 105000, False), ("oc-hut", 50000, False)],
    "da-nang-quan-28": [("che", 25000, True), ("kem-bo", 30000, False), ("sua-chua-muon", 18000, False)],
    "da-nang-quan-29": [("banh-trang-cuon-thit-heo", 75000, True), ("banh-beo", 25000, False), ("banh-nam", 25000, False)],
    "da-nang-quan-30": [("cao-lau", 45000, True), ("bun-cha-ca", 40000, False), ("banh-mi", 25000, False), ("ca-phe-muoi", 28000, False)],
}


def run_seed() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        admin = db.scalar(select(User).where(User.email == settings.admin_email.lower()))
        if admin is None:
            admin = User(
                email=settings.admin_email.lower(),
                password_hash=hash_password(settings.admin_password),
                name="Quản trị viên",
                role="ADMIN",
            )
            db.add(admin)
        else:
            admin.role = "ADMIN"
        demo_users = []
        for email, name in [("demo1@example.com", "Minh Anh"), ("demo2@example.com", "Hoàng Nam")]:
            user = db.scalar(select(User).where(User.email == email))
            if user is None:
                user = User(
                    email=email, password_hash=hash_password("demo-password-123"), name=name
                )
                db.add(user)
            demo_users.append(user)
        db.flush()
        foods = []
        for slug, name, category in FOOD_DATA:
            food = db.scalar(select(Food).where(Food.slug == slug))
            if food is None:
                food = Food(
                    slug=slug,
                    ai_label=slug,
                    name=name,
                    category=category,
                    description=f"{name} đặc sản Đà Nẵng.",
                    image_url=f"https://example.com/foods/{slug}.jpg",
                    price_min=15000,
                    price_max=90000,
                )
                db.add(food)
            foods.append(food)
        db.flush()
        restaurants = []
        for index, (name, address, district, lat, lng) in enumerate(RESTAURANT_LOCATIONS):
            slug = f"da-nang-quan-{index + 1:02d}"
            restaurant = db.scalar(select(Restaurant).where(Restaurant.slug == slug))
            if restaurant is None:
                slot = SLOTS[index % len(SLOTS)]
                opening = {
                    "breakfast": ("06:00", "14:00"),
                    "lunch": ("10:00", "16:00"),
                    "snack": ("14:00", "22:00"),
                    "dinner": ("17:00", "23:00"),
                }[slot]
                restaurant = Restaurant(
                    slug=slug,
                    name=name,
                    address=address,
                    district=district,
                    lat=lat,
                    lng=lng,
                    phone=f"090500{index:04d}",
                    open_time=opening[0],
                    close_time=opening[1],
                    price_level=index % 3 + 1,
                    image_url=f"https://example.com/restaurants/{slug}.jpg",
                    description=f"Địa điểm ăn uống được yêu thích tại Đà Nẵng: {name}.",
                    meal_slots=",".join(SLOTS),
                    rating_avg=4.0 + (index % 10) / 10,
                    rating_count=0,
                )
                db.add(restaurant)
            restaurants.append(restaurant)
        db.flush()
        food_by_slug = {food.slug: food for food in foods}
        for index, restaurant in enumerate(restaurants):
            menu = RESTAURANT_MENUS.get(restaurant.slug)
            if menu:
                items = [
                    (food_by_slug[food_slug], price, is_sig)
                    for food_slug, price, is_sig in menu
                    if food_slug in food_by_slug
                ]
            else:
                items = [
                    (food, 25000 + index * 1000, food.id % 3 == 0)
                    for food in foods[index % len(foods) : (index % len(foods)) + 3]
                ]
            for food, price, is_sig in items:
                link = db.get(RestaurantFood, (restaurant.id, food.id))
                if link is None:
                    db.add(
                        RestaurantFood(
                            restaurant_id=restaurant.id,
                            food_id=food.id,
                            price=price,
                            is_signature=is_sig,
                        )
                    )
        db.flush()
        for index in range(40):
            reviewer = demo_users[index // len(restaurants)]
            restaurant = restaurants[index % len(restaurants)]
            review = db.scalar(
                select(Review).where(
                    Review.user_id == reviewer.id, Review.restaurant_id == restaurant.id
                )
            )
            if review is None:
                db.add(
                    Review(
                        user_id=reviewer.id,
                        restaurant_id=restaurant.id,
                        rating=4 + index % 2,
                        comment="Món ăn ngon, sẽ quay lại.",
                    )
                )
        db.flush()
        for restaurant in restaurants:
            rows = db.execute(
                select(Review.rating).where(Review.restaurant_id == restaurant.id)
            ).all()
            if rows:
                restaurant.rating_avg = sum(row[0] for row in rows) / len(rows)
                restaurant.rating_count = len(rows)
        for index in range(5):
            slug = f"cam-nang-am-thuc-da-nang-{index + 1}"
            if db.scalar(select(Article.id).where(Article.slug == slug)) is None:
                db.add(
                    Article(
                        slug=slug,
                        title=f"Cẩm nang ẩm thực Đà Nẵng {index + 1}",
                        summary="Khám phá món ngon và địa chỉ ẩm thực địa phương.",
                        content="## Hương vị Đà Nẵng\n\nThưởng thức những món ngon đặc sắc của thành phố.",
                        cover_url=f"https://example.com/articles/{slug}.jpg",
                        author_id=admin.id,
                        is_published=True,
                        published_at=utcnow(),
                    )
                )
        db.commit()


if __name__ == "__main__":
    run_seed()
