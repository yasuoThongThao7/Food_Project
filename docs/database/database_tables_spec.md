# ĐẶC TẢ CHI TIẾT CƠ SỞ DỮ LIỆU – HỆ THỐNG DA NANG FOOD GUIDE (PBL6)

> **Nguồn đối chiếu:** Trích xuất trực tiếp 100% từ mã nguồn ORM SQLAlchemy (`Backend/server/app/models/__init__.py`), các tệp migration Alembic (`0001_initial.py`, `0002_history_prediction.py`) và cơ sở dữ liệu thực tế `food_guide.db` (gồm **9 bảng nghiệp vụ**; không tính bảng hệ thống `alembic_version`).  
> **Sơ đồ quan hệ thực thể (ERD):** Xem tệp Draw.io chuẩn tại `docs/database/erd_food_project.drawio` và ảnh xem trước tại `docs/database/erd_preview.png`.

---

## 1. Danh mục Use Case hệ thống (Tham chiếu cột UC liên quan)

Do kho mã nguồn chưa có tài liệu mã hóa Use Case riêng, bảng dưới đây chuẩn hóa danh mục 15 Use Case cốt lõi tương ứng với toàn bộ các nhóm API thực tế của hệ thống:

| Mã UC | Tên Use Case | Tác nhân chính |
| :---: | :--- | :--- |
| **UC01** | Đăng ký tài khoản | Khách vãng lai |
| **UC02** | Đăng nhập & xác thực phiên (JWT) | Người dùng / Quản trị viên |
| **UC03** | Tra cứu & xem chi tiết món ăn | Tất cả người dùng |
| **UC04** | Tra cứu, lọc & xem chi tiết quán ăn / bản đồ | Tất cả người dùng |
| **UC05** | Nhận diện món ăn bằng hình ảnh (AI YOLO + CNN) | Tất cả người dùng |
| **UC06** | Xem & xóa lịch sử tìm kiếm hình ảnh | Người dùng đã đăng nhập |
| **UC07** | Viết & cập nhật đánh giá quán ăn | Người dùng đã đăng nhập |
| **UC08** | Quản lý danh sách món ăn & quán ăn yêu thích | Người dùng đã đăng nhập |
| **UC09** | Tạo, xem & xóa lộ trình ăn uống trong ngày (AI / Fallback) | Người dùng đã đăng nhập |
| **UC10** | Đọc cẩm nang ẩm thực Đà Nẵng | Tất cả người dùng |
| **UC11** | Quản trị người dùng & khóa tài khoản | Quản trị viên (Admin) |
| **UC12** | Quản trị danh mục món ăn (Thêm / Sửa / Ẩn) | Quản trị viên (Admin) |
| **UC13** | Quản trị danh mục quán ăn & thực đơn quán (Thêm / Sửa / Ẩn) | Quản trị viên (Admin) |
| **UC14** | Quản trị bài viết cẩm nang (Thêm / Sửa / Xuất bản / Xóa) | Quản trị viên (Admin) |
| **UC15** | Xem thống kê tổng quan hệ thống (Dashboard Admin) | Quản trị viên (Admin) |

---

## 2. Đặc tả chi tiết 9 bảng cơ sở dữ liệu

### 2.1. Bảng `users` (Người dùng hệ thống)

Lưu trữ thông tin tài khoản, phân quyền (`USER` / `ADMIN`) và trạng thái khóa của người dùng.

| Tên trường | Kiểu dữ liệu | Khóa | Bắt buộc | Mô tả chi tiết | UC liên quan |
| :--- | :--- | :---: | :---: | :--- | :--- |
| `id` | `INTEGER` (AUTO_INCREMENT) | PK | Có | Mã định danh duy nhất của người dùng. | UC01, UC02, UC11, UC15 |
| `email` | `VARCHAR(255)` | UK, IDX | Có | Địa chỉ email đăng nhập (lưu dạng chữ thường, duy nhất, đánh chỉ mục). | UC01, UC02, UC11 |
| `password_hash` | `VARCHAR(255)` | — | Có | Chuỗi mật khẩu đã băm bảo mật phục vụ xác thực đăng nhập. | UC01, UC02 |
| `name` | `VARCHAR(120)` | — | Có | Họ tên hiển thị của người dùng trên hệ thống và bình luận đánh giá. | UC01, UC02, UC07, UC11 |
| `role` | `VARCHAR(10)` | — | Có | Vai trò phân quyền; mặc định `'USER'`, giá trị hợp lệ: `'USER'`, `'ADMIN'`. | UC02, UC11–UC15 |
| `is_banned` | `BOOLEAN` | — | Có | Cờ đánh dấu tài khoản bị khóa (`True`) hoặc đang hoạt động (`False`, mặc định). | UC02, UC11 |
| `ban_reason` | `VARCHAR(500)` | — | Không | Lý do khóa tài khoản do quản trị viên nhập (`NULL` nếu không bị khóa). | UC02, UC11 |
| `created_at` | `DATETIME` | — | Có | Thời điểm tạo tài khoản (UTC, mặc định thời gian hiện tại). | UC01, UC11, UC15 |

---

### 2.2. Bảng `foods` (Danh mục món ăn)

Lưu trữ thông tin các món ăn ẩm thực Việt Nam và đặc sản Đà Nẵng, kèm nhãn ánh xạ trực tiếp với mô hình AI nhận diện 43 lớp.

| Tên trường | Kiểu dữ liệu | Khóa | Bắt buộc | Mô tả chi tiết | UC liên quan |
| :--- | :--- | :---: | :---: | :--- | :--- |
| `id` | `INTEGER` (AUTO_INCREMENT) | PK | Có | Mã định danh duy nhất của món ăn. | UC03, UC05, UC08, UC12 |
| `slug` | `VARCHAR(120)` | UK | Có | Chuỗi đường dẫn thân thiện SEO, duy nhất cho từng món ăn. | UC03, UC12 |
| `name` | `VARCHAR(160)` | — | Có | Tên hiển thị tiếng Việt của món ăn (ví dụ: *Mì Quảng*, *Cơm gà Hội An*). | UC03, UC05, UC12 |
| `ai_label` | `VARCHAR(160)` | UK, IDX | Có | Nhãn lớp chuẩn khớp với đầu ra mô hình AI 43 lớp (ví dụ: `com_ga_hoi_an`, `banh_trang_kep`), duy nhất và đánh chỉ mục. | UC05, UC06, UC12 |
| `description` | `TEXT` | — | Có | Mô tả chi tiết hương vị, nguyên liệu và nguồn gốc món ăn (mặc định chuỗi rỗng `""`). | UC03, UC12 |
| `category` | `VARCHAR(20)` | — | Có | Phân loại món ăn; mặc định `'other'`, giá trị hợp lệ: `'noodle'`, `'seafood'`, `'snack'`, `'dessert'`, `'drink'`, `'other'`. | UC03, UC12 |
| `image_url` | `VARCHAR(500)` | — | Có | Đường dẫn ảnh đại diện của món ăn (mặc định `""`). | UC03, UC12 |
| `price_min` | `INTEGER` | — | Có | Mức giá tham khảo tối thiểu (VNĐ, mặc định `0`). | UC03, UC12 |
| `price_max` | `INTEGER` | — | Có | Mức giá tham khảo tối đa (VNĐ, mặc định `0`, ràng buộc nghiệp vụ `>= price_min`). | UC03, UC12 |
| `is_active` | `BOOLEAN` | — | Có | Trạng thái hiển thị món ăn (`True` đang hoạt động, `False` đã ẩn/xóa mềm; mặc định `True`). | UC03, UC05, UC12, UC15 |

---

### 2.3. Bảng `restaurants` (Danh mục quán ăn)

Lưu trữ thông tin địa chỉ, tọa độ bản đồ, khung giờ phục vụ, mức giá và điểm đánh giá tổng hợp của các quán ăn tại Đà Nẵng. Có chỉ mục tổng hợp `ix_restaurants_active_district(is_active, district)`.

| Tên trường | Kiểu dữ liệu | Khóa | Bắt buộc | Mô tả chi tiết | UC liên quan |
| :--- | :--- | :---: | :---: | :--- | :--- |
| `id` | `INTEGER` (AUTO_INCREMENT) | PK | Có | Mã định danh duy nhất của quán ăn. | UC04, UC07, UC08, UC09, UC13 |
| `slug` | `VARCHAR(120)` | UK | Có | Chuỗi đường dẫn thân thiện SEO, duy nhất cho từng quán ăn. | UC04, UC13 |
| `name` | `VARCHAR(180)` | — | Có | Tên hiển thị của quán ăn / nhà hàng. | UC04, UC09, UC13 |
| `address` | `VARCHAR(300)` | — | Có | Địa chỉ chi tiết tại thành phố Đà Nẵng. | UC04, UC09, UC13 |
| `district` | `VARCHAR(100)` | IDX | Có | Quận/huyện tại Đà Nẵng (ví dụ: *Hải Châu*, *Sơn Trà*, *Ngũ Hành Sơn*), đánh chỉ mục để lọc nhanh. | UC04, UC13 |
| `lat` | `FLOAT` | — | Có | Vĩ độ địa lý trong phạm vi Đà Nẵng (`15.9` đến `16.2`) phục vụ hiển thị bản đồ OpenStreetMap. | UC04, UC09, UC13 |
| `lng` | `FLOAT` | — | Có | Kinh độ địa lý trong phạm vi Đà Nẵng (`107.9` đến `108.35`) phục vụ chỉ đường và định vị. | UC04, UC09, UC13 |
| `phone` | `VARCHAR(40)` | — | Không | Số điện thoại liên hệ của quán ăn (cho phép `NULL`). | UC04, UC13 |
| `open_time` | `VARCHAR(5)` | — | Có | Giờ mở cửa định dạng `HH:MM` (mặc định `'06:00'`). | UC04, UC09, UC13 |
| `close_time` | `VARCHAR(5)` | — | Có | Giờ đóng cửa định dạng `HH:MM` (mặc định `'22:00'`). | UC04, UC09, UC13 |
| `price_level` | `INTEGER` | — | Có | Phân khúc mức giá từ `1` đến `3` (`1`: Bình dân, `2`: Vừa phải, `3`: Cao cấp; mặc định `1`). | UC04, UC09, UC13 |
| `image_url` | `VARCHAR(500)` | — | Có | Đường dẫn ảnh đại diện quán ăn (mặc định `""`). | UC04, UC13 |
| `description` | `TEXT` | — | Có | Mô tả không gian, phong cách phục vụ và điểm nổi bật của quán (mặc định `""`). | UC04, UC13 |
| `meal_slots` | `VARCHAR(100)` | — | Có | Các khung bữa ăn phục vụ, phân cách bằng dấu phẩy (mặc định `'breakfast,lunch,snack,dinner'`). | UC09, UC13 |
| `rating_avg` | `FLOAT` | — | Có | Điểm đánh giá trung bình được cập nhật tự động từ bảng `reviews` (mặc định `0`). | UC04, UC07, UC09 |
| `rating_count` | `INTEGER` | — | Có | Tổng số lượt đánh giá hợp lệ của quán (mặc định `0`). | UC04, UC07, UC15 |
| `is_active` | `BOOLEAN` | IDX | Có | Trạng thái hoạt động (`True` hiển thị, `False` ẩn/xóa mềm; mặc định `True`). | UC04, UC13, UC15 |

---

### 2.4. Bảng `restaurant_foods` (Liên kết Quán ăn – Món ăn, quan hệ N–M)

Bảng trung gian giải quyết quan hệ nhiều–nhiều giữa `restaurants` và `foods`, lưu giá bán thực tế và đánh dấu món đặc trưng tại từng quán.

| Tên trường | Kiểu dữ liệu | Khóa | Bắt buộc | Mô tả chi tiết | UC liên quan |
| :--- | :--- | :---: | :---: | :--- | :--- |
| `restaurant_id` | `INTEGER` | PK, FK (`-> restaurants.id`) | Có | Khóa ngoại tham chiếu quán ăn (`ON DELETE CASCADE`), hợp thành khóa chính kép. | UC03, UC04, UC05, UC09, UC13 |
| `food_id` | `INTEGER` | PK, FK (`-> foods.id`) | Có | Khóa ngoại tham chiếu món ăn (`ON DELETE CASCADE`), hợp thành khóa chính kép. | UC03, UC04, UC05, UC09, UC13 |
| `price` | `INTEGER` | — | Không | Giá bán cụ thể của món ăn tại quán đó (VNĐ, cho phép `NULL` nếu chưa cập nhật). | UC03, UC04, UC05, UC13 |
| `is_signature` | `BOOLEAN` | — | Có | Đánh dấu món đặc trưng / bán chạy nhất của quán (mặc định `False`). | UC04, UC09, UC13 |

---

### 2.5. Bảng `reviews` (Đánh giá quán ăn)

Lưu trữ điểm sao và nhận xét của người dùng cho từng quán ăn. Có ràng buộc duy nhất `uq_review_user_restaurant(user_id, restaurant_id)` (mỗi người dùng có 1 bản ghi đánh giá cho mỗi quán, gửi lại sẽ cập nhật) và chỉ mục `ix_reviews_restaurant_id(restaurant_id)`.

| Tên trường | Kiểu dữ liệu | Khóa | Bắt buộc | Mô tả chi tiết | UC liên quan |
| :--- | :--- | :---: | :---: | :--- | :--- |
| `id` | `INTEGER` (AUTO_INCREMENT) | PK | Có | Mã định danh duy nhất của lượt đánh giá. | UC07, UC15 |
| `user_id` | `INTEGER` | FK (`-> users.id`), UK | Có | Mã người dùng thực hiện đánh giá; kết hợp `restaurant_id` tạo ràng buộc duy nhất. | UC07, UC09 |
| `restaurant_id` | `INTEGER` | FK (`-> restaurants.id`), UK, IDX | Có | Mã quán ăn được đánh giá; đánh chỉ mục tối ưu truy vấn danh sách đánh giá theo quán. | UC04, UC07 |
| `rating` | `INTEGER` | — | Có | Số sao đánh giá (thang điểm nguyên từ `1` đến `5`). | UC04, UC07, UC09 |
| `comment` | `VARCHAR(500)` | — | Có | Nội dung nhận xét chi tiết của thực khách (tối đa 500 ký tự, mặc định `""`). | UC04, UC07 |
| `created_at` | `DATETIME` | — | Có | Thời điểm tạo hoặc cập nhật lần cuối của đánh giá (UTC). | UC04, UC07 |

---

### 2.6. Bảng `favorites` (Danh sách yêu thích)

Lưu trữ các món ăn hoặc quán ăn mà người dùng đã đánh dấu yêu thích theo mô hình đa hình (`target_type` + `target_id`). Có ràng buộc duy nhất `uq_favorite_target(user_id, target_type, target_id)` và chỉ mục `ix_favorites_user_id(user_id)`.

| Tên trường | Kiểu dữ liệu | Khóa | Bắt buộc | Mô tả chi tiết | UC liên quan |
| :--- | :--- | :---: | :---: | :--- | :--- |
| `id` | `INTEGER` (AUTO_INCREMENT) | PK | Có | Mã định danh duy nhất của mục yêu thích. | UC08 |
| `user_id` | `INTEGER` | FK (`-> users.id`), UK, IDX | Có | Mã người dùng sở hữu mục yêu thích. | UC08, UC09 |
| `target_type` | `VARCHAR(20)` | UK | Có | Loại đối tượng được lưu; giá trị hợp lệ: `'FOOD'` hoặc `'RESTAURANT'`. | UC08, UC09 |
| `target_id` | `INTEGER` | UK | Có | Mã định danh đối tượng tương ứng (`foods.id` nếu `target_type = 'FOOD'`, hoặc `restaurants.id` nếu `target_type = 'RESTAURANT'`). | UC08, UC09 |
| `created_at` | `DATETIME` | — | Có | Thời điểm thêm vào danh sách yêu thích (UTC). | UC08 |

---

### 2.7. Bảng `search_histories` (Lịch sử nhận diện món ăn bằng hình ảnh)

Lưu lại lịch sử các lần nhận diện món ăn bằng AI của người dùng đã đăng nhập, bao gồm ảnh đã tải lên và toàn bộ kết quả JSON dự đoán. Có chỉ mục tổng hợp `ix_search_histories_user_created(user_id, created_at)`.

| Tên trường | Kiểu dữ liệu | Khóa | Bắt buộc | Mô tả chi tiết | UC liên quan |
| :--- | :--- | :---: | :---: | :--- | :--- |
| `id` | `INTEGER` (AUTO_INCREMENT) | PK | Có | Mã định danh duy nhất của bản ghi lịch sử tìm kiếm. | UC05, UC06, UC15 |
| `user_id` | `INTEGER` | FK (`-> users.id`), IDX | Có | Mã người dùng thực hiện tìm kiếm hình ảnh. | UC05, UC06, UC09 |
| `detected_food_ids` | `JSON` | — | Có | Mảng JSON chứa danh sách `foods.id` đã khớp từ kết quả AI (mặc định `[]`). | UC05, UC06, UC09 |
| `image_path` | `VARCHAR(300)` | — | Không | Đường dẫn tương đối tới tệp ảnh đã lưu trong thư mục uploads (cho phép `NULL`). | UC05, UC06 |
| `result_json` | `JSON` | — | Không | Toàn bộ đối tượng JSON kết quả suy luận AI (danh sách khung bao, độ tin cậy, cặp model, độ trễ; cho phép `NULL`). | UC05, UC06 |
| `created_at` | `DATETIME` | IDX | Có | Thời điểm thực hiện nhận diện (UTC), dùng để sắp xếp mới nhất và thống kê 7 ngày gần nhất. | UC06, UC15 |

---

### 2.8. Bảng `articles` (Bài viết cẩm nang ẩm thực)

Lưu trữ các bài viết giới thiệu, review và cẩm nang du lịch ẩm thực Đà Nẵng do quản trị viên biên tập.

| Tên trường | Kiểu dữ liệu | Khóa | Bắt buộc | Mô tả chi tiết | UC liên quan |
| :--- | :--- | :---: | :---: | :--- | :--- |
| `id` | `INTEGER` (AUTO_INCREMENT) | PK | Có | Mã định danh duy nhất của bài viết. | UC10, UC14 |
| `slug` | `VARCHAR(160)` | UK | Có | Đường dẫn thân thiện SEO duy nhất dùng để truy cập trang chi tiết bài viết. | UC10, UC14 |
| `title` | `VARCHAR(200)` | — | Có | Tiêu đề bài viết cẩm nang. | UC10, UC14 |
| `summary` | `VARCHAR(500)` | — | Có | Đoạn tóm tắt ngắn hiển thị ở danh sách bài viết và trang chủ (mặc định `""`). | UC10, UC14 |
| `content` | `TEXT` | — | Có | Nội dung chi tiết bài viết hỗ trợ định dạng Markdown (mặc định `""`). | UC10, UC14 |
| `cover_url` | `VARCHAR(500)` | — | Có | Đường dẫn ảnh bìa của bài viết (mặc định `""`). | UC10, UC14 |
| `author_id` | `INTEGER` | FK (`-> users.id`) | Có | Mã người dùng (quản trị viên) tạo bài viết. | UC14 |
| `is_published` | `BOOLEAN` | — | Có | Trạng thái xuất bản (`True` hiển thị công khai, `False` bản nháp; mặc định `False`). | UC10, UC14 |
| `published_at` | `DATETIME` | — | Không | Thời điểm bài viết được xuất bản lần đầu (UTC, cho phép `NULL` khi ở trạng thái nháp). | UC10, UC14 |

---

### 2.9. Bảng `itineraries` (Lộ trình ẩm thực trong ngày)

Lưu trữ các lịch trình ăn uống 4 khung bữa (`breakfast`, `lunch`, `snack`, `dinner`) được sinh cá nhân hóa bởi AI hoặc bộ máy dự phòng (Fallback). Có chỉ mục tổng hợp `ix_itineraries_user_created(user_id, created_at)`.

| Tên trường | Kiểu dữ liệu | Khóa | Bắt buộc | Mô tả chi tiết | UC liên quan |
| :--- | :--- | :---: | :---: | :--- | :--- |
| `id` | `INTEGER` (AUTO_INCREMENT) | PK | Có | Mã định danh duy nhất của lộ trình. | UC09 |
| `user_id` | `INTEGER` | FK (`-> users.id`), IDX | Có | Mã người dùng sở hữu lộ trình. | UC09 |
| `date` | `VARCHAR(10)` | — | Có | Ngày áp dụng lộ trình theo định dạng `YYYY-MM-DD`. | UC09 |
| `plan_json` | `JSON` | — | Có | Mảng JSON lưu chi tiết từng điểm dừng (khung bữa, quán ăn, món gợi ý, lý do đề xuất; mặc định `[]`). | UC09 |
| `source` | `VARCHAR(10)` | — | Có | Nguồn sinh lộ trình; giá trị hợp lệ: `'AI'` hoặc `'FALLBACK'`. | UC09 |
| `input_hash` | `VARCHAR(40)` | IDX | Có | Mã băm SHA-1 của tham số đầu vào và hồ sơ sở thích người dùng, hỗ trợ tái sử dụng kết quả (cache). | UC09 |
| `created_at` | `DATETIME` | IDX | Có | Thời điểm sinh và lưu lộ trình (UTC). | UC09 |

---

## 3. Tóm tắt quan hệ giữa các bảng (Tổng hợp cho ERD)

1. **`users (1) — (0..N) search_histories`** (`search_histories.user_id -> users.id`): Một người dùng có thể thực hiện nhiều lượt tìm kiếm món ăn bằng hình ảnh.
2. **`users (1) — (0..N) favorites`** (`favorites.user_id -> users.id`): Một người dùng có thể lưu nhiều món ăn hoặc quán ăn yêu thích (ràng buộc duy nhất theo bộ ba `user_id, target_type, target_id`).
3. **`users (1) — (0..N) itineraries`** (`itineraries.user_id -> users.id`): Một người dùng có thể tạo và lưu nhiều lộ trình ẩm thực theo ngày.
4. **`users (1) — (0..N) articles`** (`articles.author_id -> users.id`): Một quản trị viên có thể biên tập nhiều bài viết cẩm nang.
5. **`users (1) — (0..N) reviews`** và **`restaurants (1) — (0..N) reviews`** (`reviews.user_id -> users.id`, `reviews.restaurant_id -> restaurants.id`): Mỗi người dùng có tối đa một đánh giá cho mỗi quán ăn.
6. **`restaurants (1) — (0..N) restaurant_foods`** và **`foods (1) — (0..N) restaurant_foods`** (`ON DELETE CASCADE`): Thể hiện quan hệ **N–M** giữa quán ăn và món ăn kèm thông tin giá bán và món đặc trưng.
