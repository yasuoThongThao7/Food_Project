# Tài liệu phân tích dự án Da Nang Food Guide

> **Phiên bản tài liệu:** 1.0  
> **Ngày phân tích:** 24-11-2026  
> **Phạm vi:** Phân tích source hiện có trong `Backend/`, `client/`, `e2e/`, cấu hình và tài liệu dự án.  
> **Quy ước:** “Đã triển khai” nghĩa là có bằng chứng trong source; không mặc định đồng nghĩa đã xác minh trên môi trường production. Những nội dung không có bằng chứng được ghi rõ là chưa xác minh.

## Mục lục

1. [Tổng quan](#1-tổng-quan)
2. [Actors và phạm vi quyền](#2-actors-và-phạm-vi-quyền)
3. [SRS và danh mục chức năng](#3-srs-và-danh-mục-chức-năng)
4. [Quy trình nghiệp vụ](#4-quy-trình-nghiệp-vụ)
5. [Kiến trúc hệ thống](#5-kiến-trúc-hệ-thống)
6. [Tech stack](#6-tech-stack)
7. [Thiết kế Database](#7-thiết-kế-database)
8. [Danh mục API](#8-danh-mục-api)
9. [Frontend và UI/UX](#9-frontend-và-uiux)
10. [Backend và luồng xử lý](#10-backend-và-luồng-xử-lý)
11. [AI/ML](#11-aiml)
12. [Security và quyền riêng tư](#12-security-và-quyền-riêng-tư)
13. [Testing và QA](#13-testing-và-qa)
14. [Triển khai và vận hành](#14-triển-khai-và-vận-hành)
15. [Requirement Traceability Matrix](#15-requirement-traceability-matrix)
16. [Đánh giá hiện trạng](#16-đánh-giá-hiện-trạng)
17. [Đề xuất cải tiến](#17-đề-xuất-cải-tiến)
18. [Tài liệu và source tham chiếu](#18-tài-liệu-và-source-tham-chiếu)

---

## 1. Tổng quan

### 1.1 Nhận diện dự án

| Thuộc tính | Kết luận theo bằng chứng |
|---|---|
| Tên hiển thị | **Da Nang Food Guide** / “Đà Nẵng Food Guide” |
| Tên package | `da-nang-food-guide` |
| Loại ứng dụng | Website hướng dẫn khám phá món ăn, nhà hàng và cẩm nang ẩm thực Đà Nẵng |
| Đối tượng | Khách truy cập; người dùng có tài khoản; quản trị viên |
| Ngôn ngữ giao diện | Tiếng Việt |
| Mục đích thể hiện trong sản phẩm | Tra cứu món ăn/quán, tìm món từ ảnh, lưu yêu thích, đánh giá quán và tạo lịch trình ăn uống |
| Phạm vi địa lý | Nội dung nhà hàng được giới hạn tọa độ trong bounding box Đà Nẵng khi tạo/cập nhật qua API quản trị |

Source cho thấy ý định sản phẩm qua các trang, nội dung giao diện, API và dữ liệu seed. Không tìm thấy bằng chứng xác nhận lịch sử hình thành, chủ sở hữu nghiệp vụ, mô hình doanh thu, quy mô người dùng, dữ liệu production hoặc việc phát hành công khai; các nội dung này **chưa xác minh**.

### 1.2 Cách giải thích dễ hiểu

Khách có thể xem danh sách món và nhà hàng, lọc nhà hàng theo khu vực/món/mức giá, xem bản đồ và bài viết. Người có tài khoản có thể lưu món/quán, đăng đánh giá, xem lịch sử tìm ảnh và yêu cầu hệ thống ghép các quán thành lịch trình một ngày. Quản trị viên quản lý tài khoản và nội dung. Tìm kiếm ảnh có hai đường xử lý AI riêng trong source: adapter dịch vụ AI bên ngoài và một pipeline YOLO/CNN cục bộ; chúng chưa được thống nhất thành một API/luồng phía giao diện.

### 1.3 Product scope

**Có bằng chứng triển khai:** xác thực tài khoản, tìm kiếm ảnh qua adapter, tra cứu món/quán/bài viết, yêu thích, review, lịch sử tìm kiếm, itinerary AI/fallback, trang quản trị, bản đồ OpenStreetMap.

**Giới hạn/điểm chưa xác minh:** chưa có bằng chứng về quản lý thực đơn/quan hệ món-quán trong UI quản trị; chưa thấy luồng upload ảnh nội dung/quán lên storage riêng; chưa thấy trang analytics nâng cao, đặt bàn, thanh toán, chỉ đường tối ưu theo giao thông, ứng dụng mobile hoặc pipeline huấn luyện model. Không được hiểu các mục này là tính năng hiện có.

### 1.4 Product perspective

```mermaid
flowchart LR
  Visitor[Khách truy cập] --> Web[React Web Client]
  User[Người dùng đăng nhập] --> Web
  Admin[Quản trị viên] --> Web
  Web --> API[FastAPI API]
  API --> DB[(SQLite mặc định / PostgreSQL cấu hình được)]
  API --> AI1[AI Search adapter ngoài]
  API --> AI2[AI Itinerary adapter ngoài]
  API --> ML[YOLO + ResNet50-CBAM cục bộ]
  API --> Geo[Nominatim geocoding]
  Web --> OSM[OpenStreetMap tiles / directions]
```

Sơ đồ thể hiện các kết nối có trong code/config; không khẳng định các dịch vụ ngoài đã được cấu hình hoặc vận hành thật.

---

## 2. Actors và phạm vi quyền

| Actor | Loại | Quyền/chức năng có bằng chứng |
|---|---|---|
| Khách chưa đăng nhập | Primary | Xem trang chủ, món, quán, bài viết; gửi tìm món ảnh không cần auth; xem đánh giá; xem bản đồ |
| Người dùng `USER` | Primary | Đăng ký/đăng nhập; hồ sơ `me`; tìm ảnh; xem/xóa lịch sử; CRUD yêu thích; gửi/cập nhật review; tạo/xem itinerary của mình |
| Quản trị viên `ADMIN` | Primary | Quyền người dùng và chức năng admin: thống kê, tìm người dùng, khóa/mở khóa USER, CRUD nhà hàng/món/bài viết |
| Dịch vụ AI tìm món | Secondary | Nhận ảnh qua adapter `/search/image`; trả về label/confidence |
| Dịch vụ AI itinerary | Secondary | Nhận profile/candidate đã được backend lọc; trả về các điểm dừng |
| Nominatim | Secondary | Geocode địa chỉ khi admin không nhập đủ tọa độ |
| OpenStreetMap | Secondary | Cung cấp tiles/bản đồ và liên kết chỉ đường trên client |

Role được lưu trong `users.role`; backend xác thực lại trạng thái tài khoản trong database trên mỗi request có token. Admin không thể tự khóa mình hoặc khóa tài khoản admin khác qua endpoint ban.

### 2.1 Use case chính

| ID | Use case | Actor |
|---|---|---|
| UC-01 | Duyệt/tìm món ăn | Khách, USER |
| UC-02 | Tìm nhà hàng và xem chi tiết/bản đồ | Khách, USER |
| UC-03 | Nhận diện món từ ảnh qua `/search/image` | Khách, USER |
| UC-04 | Đăng ký, đăng nhập, xem tài khoản | Khách, USER |
| UC-05 | Quản lý yêu thích và lịch sử tìm kiếm | USER |
| UC-06 | Đánh giá nhà hàng | USER |
| UC-07 | Tạo/xem lịch trình ăn uống | USER |
| UC-08 | Đọc cẩm nang | Khách, USER |
| UC-09 | Quản lý người dùng và nội dung | ADMIN |
| UC-10 | Nhận diện ảnh qua pipeline model cục bộ `/predict` | Khách, USER; chưa tích hợp client |

### 2.2 Use case diagram

```mermaid
flowchart LR
  Guest[Khách] --> Browse[Tra cứu món/quán/bài viết]
  Guest --> Search[Nhận diện ảnh /search/image]
  User[USER] --> Auth[Đăng ký / đăng nhập]
  User --> Browse
  User --> Search
  User --> Fav[Quản lý yêu thích/lịch sử]
  User --> Review[Đánh giá quán]
  User --> Plan[Tạo lịch trình]
  Admin[ADMIN] --> Manage[Quản lý người dùng và nội dung]
  AI[AI ngoài] --> Search
  AI --> Plan
```

Không có bằng chứng về quan hệ `include`/`extend` được biểu diễn trong hệ thống; sơ đồ chỉ mô tả các tương tác chính.

---

## 3. SRS và danh mục chức năng

### 3.1 Giới thiệu SRS

- **Mục đích:** mô tả chức năng và ràng buộc được chứng minh bởi implementation hiện tại, hỗ trợ bàn giao và truy vết.
- **Phạm vi:** web client React/Vite, FastAPI backend, SQLAlchemy database, adapters AI, model inference cục bộ và cấu hình triển khai.
- **Thuật ngữ:** API (giao diện lập trình); ORM (ánh xạ object-relational); JWT (token xác thực); RBAC (phân quyền theo role); fallback (phương án dự phòng); soft delete (ẩn bằng cờ trạng thái).
- **Tài liệu tham chiếu:** `Backend/docs/CONTRACT.md`, `Backend/docs/PLUG_IN_AI.md`, manifest/package và source implementation.
- **Nguyên tắc trạng thái:** `Đã triển khai` không đồng nghĩa đã chạy production; `Có code, chưa xác minh` chỉ ra chưa có kết quả kiểm thử/runtime trong phiên phân tích.

### 3.2 Mô tả tổng thể

- **Môi trường:** browser hiện đại; client build bằng Vite; backend Python/FastAPI; DB mặc định SQLite, cấu hình có thể dùng PostgreSQL.
- **Giao tiếp:** JSON camelCase trong envelope `{ok,data,meta?}`; lỗi `{ok:false,error:{code,message}}`; upload multipart.
- **Ràng buộc:** ID số nguyên; các khoảng trang ở list APIs thường `page >= 1`, `1 <= limit <= 50`; mật khẩu đăng ký tối thiểu 8 ký tự; itinerary tối đa 5 itinerary mới/user/giờ; dữ liệu địa điểm giới hạn Đà Nẵng qua admin API.
- **Giả định:** nội dung, ảnh và tọa độ do seed/admin cung cấp; nguồn AI bên ngoài chỉ hoạt động khi cấu hình URL/key.
- **Phụ thuộc:** dịch vụ AI được cấu hình, Nominatim khi geocode, OpenStreetMap tiles trên browser.

### 3.3 Functional Requirements

| ID | Chức năng / Actor | Input và xử lý / Output | Quy tắc, ngoại lệ chính | API / dữ liệu / UI | Trạng thái, bằng chứng |
|---|---|---|---|---|---|
| FR-001 | Đăng ký – Khách | email, password, name; kiểm tra email/mật khẩu/tên; tạo USER và JWT | Password 8–128 ký tự; email đúng pattern; email trùng gây conflict | `POST /auth/register`; `users`; Login/Register pages | Đã triển khai; `schemas`, `api.py`, `AccountPages.tsx` |
| FR-002 | Đăng nhập và xác thực – Khách/USER | email/password; kiểm tra hash; trả token và user; các request sau tải lại user từ DB | Token Bearer JWT hết hạn sau 7 ngày; user banned bị từ chối 403 | `POST /auth/login`, `GET /auth/me`; `users`; `security.py`, `deps.py` | Đã triển khai; test API có case đăng nhập/banned |
| FR-003 | Duyệt món – Khách/USER | tìm kiếm q, category, page, limit; chỉ trả món active | category thuộc tập 6 giá trị; giới hạn trang tối đa 50 | `GET /foods`, `/foods/{id}`; `foods`, `restaurant_foods`; Food pages | Đã triển khai |
| FR-004 | Duyệt nhà hàng – Khách/USER | q, district, foodId, priceLevel, sort, paging; trả danh sách hoặc chi tiết và món liên kết | sort chỉ `rating`/`new`; chỉ nhà hàng active | `GET /restaurants`, `/restaurants/{id}`; bảng nhà hàng/món; Restaurant pages + Map | Đã triển khai |
| FR-005 | Tìm món bằng ảnh qua adapter – Khách/USER | field `image`; JPEG/PNG/WebP; gọi adapter; map label thành món; gợi ý tối đa 10 quán/món | tối đa 5MB; MIME và magic bytes phải khớp; confidence threshold; lỗi upstream trả AI_UNAVAILABLE; label lạ vào `unmatched` | `POST /search/image`; `foods`, `restaurants`, `restaurant_foods`; SearchPage | Đã triển khai; mặc định `MOCK_AI=true` |
| FR-006 | Lịch sử tìm kiếm – USER | lấy 20 bản ghi gần nhất hoặc xóa toàn bộ | chỉ truy cập dữ liệu user hiện tại | `GET/DELETE /search/history`; `search_histories`; Favorites/Search UI | Đã triển khai; flow adapter không lưu ảnh |
| FR-007 | Yêu thích – USER | thêm/bỏ FOOD hoặc RESTAURANT; liệt kê theo loại | target hợp lệ, phải tồn tại và active; duplicate không tạo thêm | `GET/POST /favorites`, `DELETE /favorites/{targetType}/{targetId}`; `favorites`; nhiều trang | Đã triển khai |
| FR-008 | Đánh giá nhà hàng – USER | rating 1–5, comment tối đa 500; insert hoặc cập nhật review cũ; tính lại rating tổng | một review/user/restaurant; quán phải active | `GET/POST /restaurants/{id}/reviews`; `reviews`, `restaurants`; RestaurantDetail | Đã triển khai; có test upsert và aggregate |
| FR-009 | Tạo lịch trình – USER | ngày tùy chọn; profile gồm favorites, rating, lịch sử; chọn tối đa 40 quán ứng viên | cache hash theo user/ngày/input; tối đa 5 bản mới/giờ; AI plan phải hợp lệ, nếu không dùng fallback | `POST /itinerary/generate`; `itineraries` và dữ liệu user/food/restaurant/review; ItineraryPage | Đã triển khai; AI thật chưa xác minh |
| FR-010 | Xem lịch trình – USER | lấy 10 lịch trình gần nhất hoặc một itinerary ID | chỉ chủ sở hữu xem được bản ghi đơn | `GET /itinerary`, `/itinerary/{id}`; `itineraries`; ItineraryPage/Map | Đã triển khai |
| FR-011 | Đọc bài viết – Khách/USER | phân trang danh sách bài đã xuất bản hoặc chi tiết theo slug | bài nháp không lộ ra public; không tìm thấy trả 404 | `GET /articles`, `/articles/{slug}`; `articles`; Article pages | Đã triển khai |
| FR-012 | Quản lý admin – ADMIN | xem thống kê, lọc user, ban/unban, tạo/sửa/ẩn quán/món, CRUD bài viết | role ADMIN; không khóa admin; trùng slug/AI label conflict; tọa độ phải thuộc bbox | `/admin/*`; các bảng tương ứng; AdminPage | Đã triển khai; Nominatim chỉ khi thiếu tọa độ |
| FR-013 | Health check – Dịch vụ | kiểm tra tiến trình API còn trả lời | không phải health check phụ thuộc DB/AI | `GET /health`; không ghi DB | Đã triển khai |
| FR-014 | Nhận diện bằng model cục bộ – Khách/USER | upload `file`; YOLO đề xuất box, CNN xác minh có điều kiện; trả confidence và bbox | tối đa 10MB; cần trọng số/model; lưu ảnh/lịch sử nếu có đăng nhập và thành công | `POST /predict`; `ai_service.py`; có lưu `search_histories` và `uploads` | Backend có code; chưa được khai báo trong contract/client; chưa xác minh runtime |

### 3.4 Non-functional requirements và bằng chứng

| Nhóm | Bằng chứng hiện có | Giới hạn chưa chứng minh |
|---|---|---|
| Performance | React lazy-load page modules; query cache client 30 giây; model inference có timer trong payload | Không có SLA, benchmark tải, latency production hoặc quy mô concurrent |
| Security | bcrypt password, JWT, role check, validation Pydantic, upload giới hạn, sanitization Markdown, CORS allowlist | Chưa có security scan/penetration test; token ở localStorage; secret/admin default cần được cấu hình an toàn |
| Reliability | envelope lỗi thống nhất; fallback itinerary; DB session đóng trong `finally`; AI adapter timeout | Chưa có HA, retry policy toàn hệ thống, backup/recovery drill hoặc giám sát production |
| Availability | `GET /health` trả trạng thái process | Endpoint không kiểm tra DB, AI hoặc dependencies; không có uptime evidence |
| Scalability | API stateless ở mức cấu trúc, PostgreSQL driver có trong requirements | Auth rate-limit dùng memory local; sync SQLAlchemy; local model và SQLite mặc định có giới hạn mở rộng |
| Maintainability | router/service/adapter/schema tách riêng; Alembic; check contract | Endpoint `/predict` chưa thống nhất với contract; lẫn hai pipeline AI |
| Usability/accessibility | UI tiếng Việt, responsive CSS, loading/error/empty states, labels/ARIA một số thành phần | Chưa có audit WCAG hoặc kiểm thử thiết bị/browser đầy đủ |
| Compatibility/portability | TypeScript strict; Vite; Vercel routing config; SQLite/Postgres options | E2E path DB hardcoded `D:/Food_Project`; môi trường Windows-specific trong scripts |
| Privacy/data integrity | Search history theo user; xóa lịch sử có xóa file liên quan `/predict`; unique constraints trên một số dữ liệu | `/predict` lưu ảnh và JSON kết quả; retention/consent chưa được mô tả; Favorite target ID không có FK đa hình |

### 3.5 External interface requirements

- **UI:** Browser SPA, map Leaflet/OSM, Markdown articles.
- **Backend interface:** FastAPI/OpenAPI, JSON camelCase, Bearer JWT; `image` và `file` là tên field upload khác nhau ở hai API.
- **External software:** Nominatim qua HTTP GET; AI Search multipart HTTP POST; AI Itinerary JSON HTTP POST; OSM tile server qua browser.
- **Hardware:** không thấy yêu cầu thiết bị riêng; model có thể chọn CUDA, Apple MPS hoặc CPU theo torch runtime.

---

## 4. Quy trình nghiệp vụ

### 4.1 Tìm kiếm món từ ảnh qua adapter

```mermaid
flowchart TD
  U[Khách/USER chọn ảnh] --> V{MIME, chữ ký ảnh, kích thước hợp lệ?}
  V -- Không --> E[400 VALIDATION]
  V -- Có --> AI[AI Search adapter]
  AI --> M[Lọc confidence, loại trùng, tối đa 5]
  M --> D[Đối chiếu Food.ai_label]
  D --> R[Gợi ý tối đa 10 quán active theo rating]
  R --> H{Có user?}
  H -- Có --> S[Lưu detected_food_ids vào lịch sử]
  H -- Không --> O[Trả kết quả không lưu lịch sử]
  S --> O
```

`/search/image` không lưu ảnh gốc. `unmatched` chứa nhãn không tìm thấy món active tương ứng.

### 4.2 Tạo itinerary

```mermaid
flowchart TD
  U[USER gửi ngày hoặc để trống] --> P[Đọc favorites, review >=4, 20 search history gần nhất]
  P --> C[Chọn/xếp tối đa 40 nhà hàng active]
  C --> K{Có itinerary cùng user/ngày/input hash?}
  K -- Có --> CACHE[Trả kết quả cache]
  K -- Không --> L{Đã đạt 5 itinerary mới trong 1 giờ?}
  L -- Có --> LIMIT[429 RATE_LIMIT]
  L -- Không --> AI[AI itinerary adapter]
  AI --> CHECK{Kế hoạch đủ slot, quán/giờ/món hợp lệ?}
  CHECK -- Có --> SAVE[Lưu source=AI]
  CHECK -- Không hoặc lỗi --> FALLBACK[Chọn theo favorite, rating, lịch sử tìm món]
  FALLBACK --> SAVE2[Lưu source=FALLBACK]
```

Lịch trình kỳ vọng bốn slot: breakfast 06–09, lunch 11–13, snack 15–17, dinner 18–21. Fallback có thể trả ít hơn bốn slot nếu không có nhà hàng phù hợp trong candidate list. Backend chỉ kiểm tra uniqueness nhà hàng, giờ mở cửa dạng chuỗi, meal slot, foodId và reason không quá 120 ký tự.

### 4.3 Admin tạo nhà hàng

`ADMIN → nhập dữ liệu → nếu thiếu lat/lng gọi Nominatim → kiểm tra bbox Đà Nẵng → ghi Restaurant → trả dữ liệu`. Geocoding được khóa trong process và giới hạn khoảng cách tối thiểu 1 giây giữa các request. Lỗi geocode/tọa độ trả lỗi validation/service. Xóa nhà hàng/món thực tế chuyển `is_active=false`, không xóa cứng.

---

## 5. Kiến trúc hệ thống

### 5.1 High-level/component diagram

```mermaid
flowchart TB
  subgraph Browser
    Pages[React Pages]
    Query[TanStack Query]
    Http[HTTP client + JWT localStorage]
    Leaflet[Leaflet / React-Leaflet]
    Pages --> Query --> Http
    Pages --> Leaflet
  end
  subgraph FastAPI
    Routes[API Router]
    Deps[Auth/Admin dependencies]
    Schemas[Pydantic schemas]
    Services[AI service / itinerary fallback]
    Adapters[AI adapters]
    ORM[SQLAlchemy models/session]
    Routes --> Deps
    Routes --> Schemas
    Routes --> Services
    Routes --> Adapters
    Routes --> ORM
  end
  Http -->|/api/...| Routes
  ORM --> DB[(SQLite default / configured DB)]
  Adapters --> SearchAI[External search AI]
  Adapters --> PlanAI[External itinerary AI]
  Routes --> Geo[Nominatim]
  Leaflet --> OSM[OpenStreetMap tiles]
  Services --> LocalModels[YOLO + ResNet50-CBAM]
```

### 5.2 Kiểu kiến trúc và luồng request

- Frontend SPA, client-side routing; các page lazy-loaded.
- Backend monolith FastAPI, router-centric; logic nghiệp vụ và một phần truy vấn DB nằm trực tiếp trong `routers/api.py`. Chưa thấy repository layer riêng.
- SQLAlchemy synchronous session được inject qua `get_db`; mỗi request đóng session sau xử lý.
- JSON thành công/lỗi dùng envelope chuẩn; validation FastAPI chuyển thành HTTP 400 thay vì 422.
- App gắn router hai lần: canonical paths trong OpenAPI và `/api` route phụ không có schema. Client gọi `/api`.
- Vercel rewrites `/api/*` đến service server, phần còn lại đến client.

### 5.3 DFD mức cao

```mermaid
flowchart LR
  Actor[Khách / USER / ADMIN] -->|HTTP + Bearer JWT| FE[React Client]
  FE -->|JSON, multipart| BE[FastAPI]
  BE -->|CRUD, transaction| DB[(Database)]
  BE -->|ảnh| SearchAdapter[AI Search]
  BE -->|profile + candidates| PlanAdapter[AI Itinerary]
  BE -->|địa chỉ| Nominatim
  BE -->|ảnh upload thành công /predict| Files[(Backend uploads)]
  BE -->|data + meta hoặc error| FE
```

### 5.4 Deployment diagram

```mermaid
flowchart TD
  Browser --> Vercel[Vercel routing, theo vercel.json]
  Vercel --> ClientService[Vite client service]
  Vercel --> ServerService[FastAPI server service]
  ServerService --> DB[(SQLite mặc định hoặc DATABASE_URL)]
  ServerService --> ExternalAI[AI providers nếu cấu hình]
  ServerService --> Nominatim
  Browser --> OSM[OpenStreetMap]
```

`vercel.json` cho thấy ý định deploy trên Vercel nhưng không chứng minh đã deploy, đã cấu hình variables, DB production hay storage bền vững.

---

## 6. Tech stack

| Thành phần | Công nghệ/phiên bản đã khai báo | Vị trí và vai trò |
|---|---|---|
| Frontend | React 18, TypeScript ~5.8, Vite 6 | SPA và build |
| Routing | React Router 6 | Routes và guards |
| Server state | TanStack Query 5 | Query cache/mutations |
| Bản đồ | Leaflet 1.9, react-leaflet 4, OpenStreetMap | Bản đồ marker/polyline và link chỉ đường |
| Markdown | react-markdown, rehype-sanitize | Hiển thị nội dung bài viết an toàn hơn |
| CSS | Tailwind CSS 3 trong cấu hình, stylesheet ứng dụng | UI styling |
| Backend | Python 3.11+ theo cấu hình, FastAPI, Uvicorn | HTTP API |
| Schema | Pydantic 2, pydantic-settings | Validation, alias camelCase, env |
| ORM/DB | SQLAlchemy 2 sync, SQLite mặc định, psycopg2 PostgreSQL, Alembic | Persistence/migration |
| Auth | PyJWT HS256, bcrypt | Bearer token và password hash |
| HTTP outbound | httpx | AI providers và Nominatim |
| Image/ML | Pillow, PyTorch, torchvision, Ultralytics YOLO | Decode/transform ảnh, model inference cục bộ |
| QA | pytest, FastAPI TestClient, Playwright, Ruff, ESLint, TypeScript | Test/lint/build |
| Deploy | Vercel service/rewrite config | Định tuyến client/backend |

Không tìm thấy Dockerfile, workflow CI, distributed cache, message queue, background job, monitoring SDK hoặc logging service trong cấu trúc đã kiểm tra.

---

## 7. Thiết kế Database

### 7.1 Tổng quan

Có **9 model/table nghiệp vụ** trong `models/__init__.py`: users, foods, restaurants, restaurant_foods, reviews, favorites, search_histories, articles, itineraries. Migrations gồm `0001_initial` tạo từ metadata và `0002_history_prediction` bổ sung `image_path`, `result_json` vào search histories. Có thể DB runtime hiện tại đã có bảng Alembic version; không tính bảng nội bộ Alembic là bảng nghiệp vụ.

### 7.2 Data dictionary

`PK` = primary key; `FK` = foreign key; `NULL` chỉ áp dụng nơi ghi rõ.

| Table | Cột (kiểu Python/SQL, nullability/default) | Khóa/index và mục đích |
|---|---|---|
| `users` | `id` int PK; `email` varchar(255) unique/index; `password_hash` varchar(255); `name` varchar(120); `role` varchar(10), default USER; `is_banned` bool default false; `ban_reason` varchar(500) NULL; `created_at` datetime default UTC | Danh tính, role và trạng thái khóa |
| `foods` | `id` int PK; `slug` varchar(120) unique; `name` varchar(160); `ai_label` varchar(160) unique/index; `description` text default ""; `category` varchar(20) default other; `image_url` varchar(500) default ""; `price_min`, `price_max` int default 0; `is_active` bool default true | Thực thể món và mapping label AI |
| `restaurants` | `id` int PK; `slug` varchar(120) unique; `name` varchar(180); `address` varchar(300); `district` varchar(100) index; `lat/lng` float; `phone` varchar(40) NULL; `open_time/close_time` varchar(5) default 06:00/22:00; `price_level` int default 1; `image_url` varchar(500) default ""; `description` text default ""; `meal_slots` varchar(100) default bốn slot CSV; `rating_avg` float default 0; `rating_count` int default 0; `is_active` bool default true | Nhà hàng; composite index `(is_active,district)` |
| `restaurant_foods` | `restaurant_id` int FK→restaurants ON DELETE CASCADE; `food_id` int FK→foods ON DELETE CASCADE; cả hai là PK; `price` int NULL; `is_signature` bool default false | Join N–N giữa quán và món; giá riêng theo quán |
| `reviews` | `id` int PK; `user_id` FK→users; `restaurant_id` FK→restaurants; `rating` int; `comment` varchar(500) default ""; `created_at` datetime UTC | Unique `(user_id,restaurant_id)`; index restaurant_id; đánh giá và aggregate |
| `favorites` | `id` int PK; `user_id` FK→users; `target_type` varchar(20); `target_id` int; `created_at` datetime UTC | Unique `(user_id,target_type,target_id)`; index user_id; target đa hình, không FK đến Food/Restaurant |
| `search_histories` | `id` int PK; `user_id` FK→users; `detected_food_ids` JSON default list; `image_path` varchar(300) NULL; `result_json` JSON NULL; `created_at` datetime UTC | Index `(user_id,created_at)`; lịch sử, có thể chứa đường dẫn ảnh/kết quả của `/predict` |
| `articles` | `id` int PK; `slug` varchar(160) unique; `title` varchar(200); `summary` varchar(500) default ""; `content` text default ""; `cover_url` varchar(500) default ""; `author_id` FK→users; `is_published` bool default false; `published_at` datetime NULL | Nội dung Markdown, public chỉ lấy bài published |
| `itineraries` | `id` int PK; `user_id` FK→users; `date` varchar(10); `plan_json` JSON default list; `source` varchar(10); `input_hash` varchar(40) index; `created_at` datetime UTC | Index `(user_id,created_at)`; cache/rate count và kết quả itinerary |

**Tính toàn vẹn và quan hệ:**

- `User 1—N Review`, `Restaurant 1—N Review`; unique đảm bảo một review/user/quán.
- `User 1—N Favorite/SearchHistory/Itinerary`; FK được khai báo nhưng không cấu hình cascade delete ở ORM.
- `User 1—N Article` qua author.
- `Restaurant N—N Food` qua `restaurant_foods`; chỉ join table khai báo `ON DELETE CASCADE`.
- Favorite target là polymorphic ID nên không có FK đảm bảo target tồn tại; API kiểm tra ở thời điểm thêm.
- Xóa Food/Restaurant từ admin là soft delete. Xóa Article là hard delete. Xóa lịch sử xóa rows và file gắn `image_path`.
- Rating aggregate được tính lại sau upsert review trong cùng flow transaction; transaction commit ở endpoint.
- Không có database-level check constraints thể hiện trong model cho rating/category/giờ/price; phần lớn kiểm tra tại Pydantic/router.

### 7.3 ERD

```mermaid
erDiagram
  USERS ||--o{ REVIEWS : writes
  RESTAURANTS ||--o{ REVIEWS : receives
  RESTAURANTS ||--o{ RESTAURANT_FOODS : serves
  FOODS ||--o{ RESTAURANT_FOODS : listed_at
  USERS ||--o{ FAVORITES : saves
  USERS ||--o{ SEARCH_HISTORIES : searches
  USERS ||--o{ ITINERARIES : owns
  USERS ||--o{ ARTICLES : authors
  USERS {
    int id PK
    string email UK
    string role
    boolean is_banned
  }
  FOODS {
    int id PK
    string slug UK
    string ai_label UK
    string category
    boolean is_active
  }
  RESTAURANTS {
    int id PK
    string slug UK
    float lat
    float lng
    float rating_avg
    boolean is_active
  }
  RESTAURANT_FOODS {
    int restaurant_id PK,FK
    int food_id PK,FK
    int price
    boolean is_signature
  }
  REVIEWS {
    int id PK
    int user_id FK
    int restaurant_id FK
    int rating
  }
  FAVORITES {
    int id PK
    int user_id FK
    string target_type
    int target_id
  }
  SEARCH_HISTORIES {
    int id PK
    int user_id FK
    json detected_food_ids
  }
  ARTICLES {
    int id PK
    int author_id FK
    string slug UK
    boolean is_published
  }
  ITINERARIES {
    int id PK
    int user_id FK
    string date
    json plan_json
  }
```

---

## 8. Danh mục API

### 8.1 Quy ước

- API canonical không có prefix; client gọi `/api` + canonical path; backend mount cả hai.
- Success: `{ok:true,data,meta?}`. Error: `{ok:false,error:{code,message}}`.
- Auth: `Authorization: Bearer <JWT>`; `/search/image` và `/restaurants/{id}` dùng optional auth.
- Query paging mặc định phổ biến `page=1&limit=12`, giới hạn 50; review giới hạn 50; admin users cố định 12.
- CamelCase trên wire.

### 8.2 Endpoint inventory thực tế

| Module | Method / endpoint | Auth | Input/Output chính và lưu ý |
|---|---|---|---|
| Auth | `POST /auth/register` | Public | `{email,password,name}` → `{token,user}` |
| Auth | `POST /auth/login` | Public | `{email,password}` → `{token,user}`; auth attempt limit trong process |
| Auth | `GET /auth/me` | USER/ADMIN | Trả thông tin user hiện tại |
| Search | `POST /search/image` | Optional | multipart `image`, tối đa 5MB; kết quả foods/unmatched; nếu có auth ghi history |
| Search | `GET /search/history` | USER/ADMIN | 20 bản gần nhất của user |
| Search | `DELETE /search/history` | USER/ADMIN | Xóa history; đồng thời xóa file gắn với bản ghi |
| Foods | `GET /foods` | Public | `q,category,page,limit`; chỉ active |
| Foods | `GET /foods/{id}` | Public | Food + nhà hàng liên quan |
| Restaurants | `GET /restaurants` | Public | `q,district,foodId,priceLevel,sort,page,limit`; sort rating/new |
| Restaurants | `GET /restaurants/{id}` | Optional | Detail + foods + `isFavorite` |
| Reviews | `GET /restaurants/{id}/reviews` | Public | Review phân trang |
| Reviews | `POST /restaurants/{id}/reviews` | USER/ADMIN | `{rating,comment}`; upsert |
| Favorites | `GET /favorites` | USER/ADMIN | foods và restaurants đã lưu, chỉ active |
| Favorites | `POST /favorites` | USER/ADMIN | `{targetType,targetId}` |
| Favorites | `DELETE /favorites/{targetType}/{targetId}` | USER/ADMIN | Xóa bản yêu thích của user |
| Itinerary | `POST /itinerary/generate` | USER/ADMIN | `{date?}`; trả lịch trình và source AI/FALLBACK |
| Itinerary | `GET /itinerary` | USER/ADMIN | 10 itinerary mới nhất |
| Itinerary | `GET /itinerary/{id}` | USER/ADMIN | Owner-only; người khác 403 |
| Articles | `GET /articles` | Public | Bài đã publish, phân trang |
| Articles | `GET /articles/{slug}` | Public | Chi tiết bài published |
| Admin | `GET /admin/stats` | ADMIN | user/restaurant/food/review/search 7 ngày counts |
| Admin | `GET /admin/users` | ADMIN | `q,page`, tìm email/tên |
| Admin | `PATCH /admin/users/{id}/ban` | ADMIN | `{banned,reason?}`; không ban ADMIN hoặc chính mình |
| Admin | `POST /admin/restaurants` | ADMIN | Tạo; tự geocode nếu thiếu lat/lng; bbox check |
| Admin | `PUT /admin/restaurants/{id}` | ADMIN | Thay toàn bộ input nhà hàng |
| Admin | `DELETE /admin/restaurants/{id}` | ADMIN | Soft delete |
| Admin | `POST /admin/foods` | ADMIN | Tạo food; check category/giá và uniqueness |
| Admin | `PUT /admin/foods/{id}` | ADMIN | Cập nhật food |
| Admin | `DELETE /admin/foods/{id}` | ADMIN | Soft delete |
| Admin | `POST /admin/articles` | ADMIN | Tạo bài; có thể publish |
| Admin | `PUT /admin/articles/{id}` | ADMIN | Cập nhật bài |
| Admin | `DELETE /admin/articles/{id}` | ADMIN | Hard delete |
| Health | `GET /health` | Public | `{status:"ok"}`; không kiểm tra dependencies |
| ML local | `POST /predict` | Optional | multipart field `file`, tối đa 10MB; YOLO/CNN; có thể lưu ảnh/history nếu đã đăng nhập |

Các lỗi nghiệp vụ gồm `VALIDATION` 400, `UNAUTHORIZED` 401, `FORBIDDEN`/`BANNED` 403, `NOT_FOUND` 404, `CONFLICT` 409, `RATE_LIMIT` 429, `AI_UNAVAILABLE` 503 và lỗi không dự kiến `INTERNAL` 500.

### 8.3 Sai khác API contract/client

- `Backend/docs/CONTRACT.md` mô tả **33 endpoint**; client source match **33 endpoint** (check client đã chạy thành công).
- Router còn khai báo `POST /predict`, không nằm trong contract và không có client API call tương ứng. Vì vậy contract checker backend dự kiến báo endpoint dư nếu import app thành công.
- `/predict` khác `/search/image`: field upload `file` thay vì `image`, giới hạn 10MB thay vì 5MB, dùng model cục bộ và có lưu ảnh/kết quả.
- Tài liệu contract nói search không lưu ảnh, phù hợp `/search/image`, nhưng không mô tả đường lưu ảnh riêng của `/predict`.

---

## 9. Frontend và UI/UX

### 9.1 Sitemap

```mermaid
flowchart TD
  Home["/"] --> Search["/search"]
  Home --> Foods["/foods"]
  Foods --> Food["/foods/:id"]
  Home --> Restaurants["/restaurants"]
  Restaurants --> Restaurant["/restaurants/:id"]
  Home --> Articles["/articles"]
  Articles --> Article["/articles/:slug"]
  Home --> Login["/login"]
  Login --> Register["/register"]
  Login --> Favorites["/favorites (auth)"]
  Login --> Itinerary["/itinerary (auth)"]
  Login --> Admin["/admin (ADMIN)"]
  Any[Route khác] --> NotFound[404]
```

| Page | Mục tiêu/chức năng | API chính |
|---|---|---|
| Home `/` | Giới thiệu, preview món/quán/bài | GET foods/restaurants/articles |
| Search `/search` | Upload ảnh adapter, chọn món nhận diện, hiển thị quán phù hợp, lịch sử | POST search/image; GET/DELETE history; favorites |
| Food list/detail | Lọc món, xem mô tả/giá/quán, favorite | GET foods; POST/DELETE favorites |
| Restaurant list/detail | Tìm/lọc/quận/mức giá, map, thông tin món, review và favorite | GET restaurants/reviews; POST review; favorites |
| Article list/detail | Đọc nội dung đã xuất bản | GET articles |
| Login/Register | Xác thực và lưu JWT; login điều hướng về route yêu cầu | POST auth |
| Favorites `/favorites` | Tab món, quán, lịch sử; xóa yêu thích/xóa lịch sử | GET favorites/history; DELETE |
| Itinerary `/itinerary` | Tạo, xem lại, hiển thị tuyến trên bản đồ | POST/GET itinerary; favorites/history |
| Admin `/admin` | Dashboard, users, restaurants, foods, articles; modal CRUD | `/admin/*`, GET public lists |
| Not found / forbidden / banned | Trạng thái điều hướng và quyền | Không có API riêng; ban được phát hiện từ response |

### 9.2 UI behavior và trạng thái

- Route modules dùng `React.lazy`/`Suspense`; trang hiển thị trạng thái tải.
- TanStack Query quản lý server state; `staleTime=30s`, không refetch khi focus, retry query 1 lần.
- `DataState` thể hiện loading, error + retry và empty state.
- Mutations hiển thị lỗi gần form/section; một số mutation invalidate query cache sau thành công.
- Auth guard và admin guard bảo vệ các route phía client, nhưng backend cũng kiểm tra quyền.
- Token lưu trong `localStorage` key `dnfg_token`; 401 xóa token và điều hướng login; banned phát event hiển thị trang khóa.
- Leaflet dùng OSM tiles, marker và polyline. Không có route optimization engine; polyline nối thứ tự các điểm.
- Bài viết Markdown render qua `rehype-sanitize`.
- Responsive/mobile menu tồn tại trong navbar; chưa có audit accessibility.
- **Chưa tích hợp:** UI search hiện gọi `/search/image`; không thấy UI/client call `/predict`.

---

## 10. Backend và luồng xử lý

### 10.1 Module

| Module | Vai trò |
|---|---|
| `app/main.py` | Khởi tạo FastAPI, CORS, exception handlers, router canonical và `/api`, static uploads |
| `app/routers/api.py` | Tất cả endpoint, query/business logic, pagination, geocoding, itinerary |
| `app/schemas/` | Pydantic input validation, alias camelCase, cấm extra fields |
| `app/models/` | 9 SQLAlchemy models |
| `app/db.py` | Engine, session factory, dependency quản lý session |
| `app/core/deps.py` | Optional/current/admin user; JWT validation và DB ban check |
| `app/core/security.py` | Password hash/verify và JWT creation |
| `app/core/errors.py`, `envelope.py` | Chuẩn hóa response lỗi/thành công |
| `app/adapters/ai_search.py` | External AI search request/response mapping và mock |
| `app/adapters/ai_itinerary.py` | External itinerary request/response mapping và mock |
| `app/services/itinerary_fallback.py` | Chọn quán fallback theo favorite/review/history/rating |
| `app/services/ai_service.py` | Local YOLO + CNN image inference |
| `alembic/` | Migration schema |
| `scripts/` | Seed, kiểm tra database và đồng bộ API contract |

### 10.2 Luồng request

`HTTP Request → FastAPI route → Pydantic/dependency injection → auth/role check (nếu cần) → query/update SQLAlchemy → commit khi ghi → serialize camelCase/envelope → HTTP response`.

Lỗi validation được handler chuyển sang 400; lỗi không dự kiến trả 500 với message tổng quát. Có logging cho prediction và lỗi lưu lịch sử prediction; không thấy hệ thống logging tập trung.

### 10.3 Thiết kế/maintainability observations

- Có tách adapter/service/schema/model, nhưng router dài và chứa trực tiếp truy vấn/logic nhiều module.
- Database session là synchronous; API handlers `def` synchronous, phù hợp với pattern hiện tại.
- `_page()` tải toàn bộ kết quả `query.all()` rồi cắt trang trong Python; có thể tốn bộ nhớ/thời gian khi dữ liệu tăng.
- Admin UI lấy foods/restaurants/articles qua public list endpoints; các list này lọc active/published, nên không thể thấy dễ dàng bản ghi soft-deleted hoặc article draft để khôi phục/chỉnh sửa. Đây là giới hạn quan sát được từ route/query/UI.
- `/predict` có import `process_image_and_predict` ở đầu router; `ai_service.py` nạp YOLO model module-level. Điều này có thể làm import/app startup phụ thuộc model/torch dù helper `_run_prediction` có mô tả nạp lười. Cần xác minh runtime thật.

---

## 11. AI/ML

### 11.1 Hai pipeline độc lập

| Pipeline | Đầu vào/đầu ra | Hiện trạng |
|---|---|---|
| External Search adapter | ảnh multipart → label/confidence; lọc ngưỡng, dedupe, top 5; map sang `Food.ai_label` | `/search/image`; `MOCK_AI=true` mặc định trả deterministic labels; real URL/key chưa xác minh |
| External itinerary adapter | date, slots, profile và candidates → plan | Backend kiểm tra plan; invalid/error sẽ fallback; real endpoint chưa xác minh |
| Local image inference | ảnh → YOLO boxes, CNN cross-check có điều kiện, class/confidence/bbox | Model files `.pt` và `.pth` hiện diện; endpoint `/predict`; chưa có UI integration |

### 11.2 Local inference details có trong source

- Model YOLO11 (`model_yolov11_v1.pt`) đề xuất vùng ảnh, ngưỡng proposal 0.25, IoU 0.45.
- CNN ResNet50 + CBAM (`model_resnet50_v1.pth`) xác minh một số vùng ảnh theo độ tin cậy/nhóm class/kích thước.
- Image preprocessing: EXIF transpose, RGB; crop padding 5%; resize 256, center crop 224, ImageNet normalization.
- Ngưỡng hiển thị cuối 0.35; output chứa class, confidence phần trăm, source model, bounding box, tọa độ phần trăm và thời gian inference.
- Ưu tiên CUDA, sau đó MPS, cuối cùng CPU; inference được lock để tránh cùng lúc chạy model.
- Nếu không có CNN, có thể giữ kết quả YOLO-only theo logic service; nếu không có YOLO weights, module hiện tại có thể raise khi import.

### 11.3 Những gì chưa có bằng chứng

Không tìm thấy dataset, training scripts, train/validation split, optimizer/loss config, model card, confusion matrix, benchmark chính xác, precision/recall/mAP hoặc log thực nghiệm. Không thể kết luận model đạt chất lượng nào chỉ dựa vào file trọng số. Model inference và mock adapter là hai cơ chế khác nhau; không gộp kết quả/độ chính xác của chúng.

---

## 12. Security và quyền riêng tư

Đây là nhận xét dựa trên source được khảo sát, không thay thế penetration test hay security review chuyên dụng.

| Hạng mục | Bằng chứng/đánh giá |
|---|---|
| Authentication | Bearer JWT HS256; exp 7 ngày; password hash bằng bcrypt (đầu vào được SHA-256 trước bcrypt) |
| Authorization | USER/ADMIN; backend dependency `admin_user`; owner check itinerary; re-check banned user từ DB mỗi request |
| Brute-force/rate limit | Login/register limiter 20 request/IP/60s trong process; itinerary 5 itinerary mới/user/giờ DB-backed. Login limiter không chia sẻ giữa nhiều worker và map memory có thể tăng |
| Secrets | `.env.example` có placeholder; config có development secret và admin credentials mặc định. Secret check chỉ cưỡng chế khi `MOCK_AI=false`; cần thay tất cả credentials trước production |
| CORS | Danh sách origin cấu hình được; mặc định localhost. CORS không tự thay thế CSRF protection |
| Token storage | localStorage dễ bị đọc nếu xảy ra XSS; hiện client không dùng cookie auth |
| SQL injection | Query được xây bằng SQLAlchemy expressions/parameters; không thấy ghép input vào SQL nghiệp vụ (trừ script kiểm tra tên table lấy từ DB metadata) |
| Validation | Pydantic extra-forbid, email/password/rating/price/category/time/meal slots; upload `/search/image` kiểm tra MIME + magic bytes |
| File upload | `/search/image` 5MB và allowlist JPEG/PNG/WebP; `/predict` 10MB, kiểm tra MIME prefix và Pillow decode nhưng không áp dụng cùng allowlist/signature check |
| Image/data privacy | `/search/image` không ghi ảnh. `/predict` lưu file và raw result khi user đăng nhập; files phục vụ qua static `/uploads`. History deletion xóa file liên kết. Chưa thấy retention policy hoặc consent |
| XSS/Markdown | Bài Markdown phía client được sanitize; không thấy CSP/security headers trong source cấu hình đã kiểm tra |
| Rate/resource abuse | Giới hạn kích thước ảnh và itinerary; `/predict` có global lock. Chưa thấy rate limit chung cho upload/search hay API reads |
| Dependencies | Có manifest pin/range; chưa có kết quả audit CVE/license/dependency vulnerability scan |

**Ưu tiên security:** thay secret/admin default; quyết định có hỗ trợ `/predict` hay bỏ; áp dụng retention/access policy cho ảnh; xem xét token storage/XSS defense; triển khai rate limiting bền vững ở deployment nhiều worker; chạy dependency scan và kiểm thử upload.

---

## 13. Testing và QA

### 13.1 Test assets

| Nhóm | Files/công cụ | Coverage thể hiện |
|---|---|---|
| API/integration | `Backend/server/tests/test_api.py`, pytest + FastAPI TestClient | Auth/validation, banned, public data, search labels, history/favorites, review aggregate, itinerary cache/fallback/rate limit, admin CRUD/authorization |
| AI adapter | `Backend/server/tests/test_ai_adapters.py` | Local stub HTTP server, alternate response mapping và adapter calls |
| E2E | `e2e/app.spec.ts`, Playwright Chromium | route guards/404, role guard, mock image search, itinerary render/map |
| E2E setup | `e2e/globalSetup.ts` | Xóa DB e2e cụ thể, migrate và seed |
| API contract | `Backend/server/scripts/check_contract.py` | So sánh CONTRACT với OpenAPI |
| Client contract | `client/scripts/check-client.ts` | So sánh client endpoint literals với CONTRACT |
| DB QA | `Backend/server/scripts/check_database.py` | đếm bảng, AI labels, bounding box, số quán theo slot |
| Build/lint | TypeScript/Vite, ESLint, Ruff | scripts trong package/project config |

### 13.2 Kết quả kiểm tra đã chạy trong phiên

- `npm run build --prefix client` — **PASS**, TypeScript build và Vite production build hoàn thành.
- `npx tsx .\client\scripts\check-client.ts` — **PASS**, client match 33 endpoint trong CONTRACT.
- `npm run check:sync` — **BLOCKED** trước khi chạy contract checker: môi trường Python thiếu module `PIL` (`ModuleNotFoundError`). Không cài dependency trong quá trình này.
- Backend pytest và Playwright E2E — **chưa chạy** trong phiên; không báo PASS.
- Static comparison cho thấy `/predict` là route dư so với contract; cần chạy checker trong môi trường backend đầy đủ để ghi nhận chính thức.

Không có coverage report, benchmark hiệu năng, security test, model quality test hay production smoke test được cung cấp.

---

## 14. Triển khai và vận hành

### 14.1 Cấu hình môi trường

Biến cấu hình đọc từ `.env`/environment:

| Variable | Mục đích | Giá trị mặc định/ghi chú |
|---|---|---|
| `DATABASE_URL` | DB connection | `sqlite:///./food_guide.db` |
| `JWT_SECRET` | Ký JWT | code có development-only secret; phải thay khi triển khai |
| `CORS_ORIGINS` | Allowed origins | localhost 5173/4173 |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Tạo admin seed | admin@example.com / change-me-now |
| `AI_SEARCH_URL`, `AI_SEARCH_KEY` | AI nhận diện ngoài | trống |
| `AI_ITINERARY_URL`, `AI_ITINERARY_KEY` | AI itinerary ngoài | trống |
| `AI_TIMEOUT_MS` | Timeout AI | 15000 |
| `AI_MIN_CONF` | Ngưỡng confidence search | 0.4 |
| `MOCK_AI` | Mock adapter AI | true |
| `VITE_API_URL` | Base API URL client | mặc định rỗng, client nối `/api` |
| `YOLO_MODEL_PATH`, `CNN_MODEL_PATH` | Đường dẫn model local | mặc định files trong `Backend/server/app` |

### 14.2 Lệnh phát triển (PowerShell)

```powershell
cd D:\Food_Project\Backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r .\server\requirements.txt
cd .\server
alembic upgrade head
python .\scripts\seed.py
uvicorn app.main:app --reload
```

Frontend, ở terminal khác:

```powershell
cd D:\Food_Project\client
npm install
npm run dev
```

Các lệnh QA có trong cấu hình:

```powershell
cd D:\Food_Project\Backend\server
pytest -q
ruff check .

cd D:\Food_Project
npm run check:sync
npm run test:e2e
```

Lệnh root `check:sync` đang trỏ tới `Backend\.venv\Scripts\python.exe`; cần dùng đúng virtual environment và cài dependencies trước. E2E config dùng SQLite riêng và MOCK_AI, nhưng có đường dẫn Windows hardcoded; cần sửa/parameterize trước khi chuyển môi trường.

### 14.3 Deployment/operation gaps

- Vercel services/rewrite đã cấu hình; không có bằng chứng deployment thành công.
- Không thấy Docker, CI/CD workflow, secret manager, centralized logs, metrics, alerting, backup hoặc recovery scripts.
- SQLite và filesystem upload không phù hợp chia sẻ dữ liệu giữa nhiều instance nếu không có volume/storage bền vững.
- `/health` chỉ xác nhận route trả lời, không xác nhận database/model/provider.
- Nếu bật `MOCK_AI=false`, cần thiết lập AI URLs/keys và `JWT_SECRET`; AI itinerary adapter lỗi/plan không hợp lệ sẽ fallback theo endpoint flow.
- Alembic migration và seed script có sẵn; seed tạo demo users và dữ liệu ví dụ, không nên coi là dữ liệu thật.

---

## 15. Requirement Traceability Matrix

| Requirement | Use case | Frontend | API | Backend | Database | Test | Status |
|---|---|---|---|---|---|---|---|
| FR-001/002 Auth | UC-04 | `AccountPages.tsx`, `App.tsx` | auth register/login/me | schemas, security, deps, router | users | `test_register_login...`, banned test, E2E login | Có triển khai; build pass, API tests chưa chạy tại phiên |
| FR-003 Food catalog | UC-01 | `PublicPages.tsx` | foods list/detail | router serializers/query | foods, restaurant_foods | public foods test | Có triển khai |
| FR-004 Restaurant catalog | UC-02 | `PublicPages.tsx`, MapView | restaurants/details/reviews | router | restaurants, restaurant_foods, reviews | public listings/review tests | Có triển khai |
| FR-005 Adapter image search | UC-03 | SearchPage | `/search/image` | ai_search adapter + router | foods, restaurants, search_histories | API mapping + Playwright mock search | Có triển khai; real AI chưa xác minh |
| FR-006 Search history | UC-05 | FavoritesPage/SearchPage | history GET/DELETE | router | search_histories | history/favorites test | Có triển khai |
| FR-007 Favorites | UC-05 | PublicPages/AccountPages | favorites CRUD | router | favorites | history/favorites test | Có triển khai |
| FR-008 Reviews | UC-06 | RestaurantDetail | reviews GET/POST | router + ReviewInput | reviews, restaurants aggregate | review upsert test | Có triển khai |
| FR-009/010 Itinerary | UC-07 | ItineraryPage | itinerary generate/list/detail | itinerary adapter, validation, fallback | itineraries + profile tables | fallback/cache/rate tests; Playwright itinerary | Có triển khai; adapter thật chưa xác minh |
| FR-011 Articles | UC-08 | PublicPages | articles list/detail | router | articles | public article test | Có triển khai |
| FR-012 Admin | UC-09 | AdminPage | admin stats/users/ban/CRUD | admin_user + router | users/restaurants/foods/articles | admin CRUD/authorization tests | Có triển khai |
| FR-013 Health | N/A | API helper exists | `/health` | `health()` | Không truy cập DB | health check trong test API | Có triển khai |
| FR-014 Local ML | UC-10 | Chưa có client integration | `/predict` | `ai_service.py`, router | search_histories + uploads filesystem | Chưa thấy test riêng endpoint/model | Backend code có; chưa xác minh |

---

## 16. Đánh giá hiện trạng

### 16.1 Số lượng theo cách đếm

| Chỉ số | Số lượng | Cách tính |
|---|---:|---|
| Module nghiệp vụ backend | 9 nhóm chính | auth, search, foods, restaurants/reviews, favorites, itinerary, articles, admin, health/local prediction |
| Model/table nghiệp vụ | 9 | Class khai báo trong `models/__init__.py` |
| Endpoint canonical | 34 | Route decorator trong router; gồm `/predict` |
| Endpoint trong CONTRACT/client | 33 | Contract checker/client script; `/predict` không có |
| Page screens | 13 + 404 | Đếm route screens: home/search/food list/detail/restaurant list/detail/article list/detail/login/register/favorites/itinerary/admin = 13; thêm wildcard 404 |
| Actor | 7 loại | Guest, USER, ADMIN, AI Search, AI Itinerary, Nominatim, OpenStreetMap |
| Use cases | 10 | Bảng UC ở mục 2.1 |
| Test files | 3 nhóm chính | `test_api.py`, `test_ai_adapters.py`, `e2e/app.spec.ts` |

Các tổng số là số lượng static source đã khảo sát, không phải số liệu runtime. **Không tính tỷ lệ hoàn thiện** vì chưa có baseline backlog/acceptance criteria và không thể suy ra chỉ từ số route.

### 16.2 Hoàn thiện và vấn đề đã xác định

**Có bằng chứng triển khai:** API CRUD chính, frontend route flows, admin, auth, adapters/fallback, schema/migrations, test suites và deployment config.

**Chưa hoàn thiện/chưa xác minh:** real AI configuration; local `/predict` chưa gắn UI/contract; deployment production, database/storage production, model evaluation, performance/security test và monitoring chưa có bằng chứng.

**Điểm cần xử lý:**

1. `/predict` không có trong CONTRACT/client; check contract có thể thất bại với route dư.
2. Router import `ai_service` cấp module; service load model khi import, có thể khiến startup phụ thuộc model files/dependencies.
3. `/search/image` và `/predict` có hai validation/size/storage behavior khác nhau.
4. Pagination lấy toàn bộ rows rồi cắt tại Python.
5. Một số public list endpoints chỉ trả active/published; Admin UI dùng lại chúng nên không quản lý được bản ghi đã ẩn/nháp từ danh sách.
6. `SearchHistory` schema/contract không đồng nhất về lưu ảnh: adapter search không lưu ảnh nhưng local predict có lưu.
7. Auth rate limiter là process-local; không đủ để chia sẻ state giữa nhiều worker/instance.
8. Default development secrets và admin password phải được thay trước production.

---

## 17. Đề xuất cải tiến

### Critical

- Chốt đường nhận diện ảnh chính: hoặc chính thức hóa `/predict` vào contract/client và có test, hoặc loại endpoint/unused imports nếu không còn mục đích. Đồng nhất field name, MIME validation, size limit và lịch sử.
- Thiết lập `JWT_SECRET`, admin credentials, AI keys và CORS production bằng secret management; loại bỏ cấu hình mặc định khỏi production process.
- Kiểm tra model import/startup: lazy-load thực sự nếu muốn app chạy không có local model; thêm smoke test startup thiếu model và đủ model.

### High

- Chạy contract checker và toàn bộ backend tests trong Python env cài dependencies; bổ sung test `/predict`, upload malformed/oversize, image cleanup, owner access và rate limiter nhiều worker.
- Chuyển pagination xuống DB bằng `OFFSET/LIMIT` và `COUNT`, kiểm thử query ở dataset lớn.
- Tách admin list endpoints có quyền admin để truy cập nội dung draft/inactive và phục hồi bản ghi nếu đó là nghiệp vụ mong muốn.
- Xác định retention/consent, private access và lifecycle cho ảnh `/predict`; dùng object storage bền vững nếu deploy nhiều instance.
- Bổ sung health readiness kiểm tra DB và model/provider tùy cấu hình; logging/metrics/alerting và backup/restore.

### Medium

- Tách router theo module, đưa nghiệp vụ/DB access khỏi route handlers khi mở rộng.
- Thay auth limiter memory bằng shared store/gateway rate limiting.
- Thêm migration/database integrity constraints phù hợp; cân nhắc FK/valid target strategy cho favorites.
- Audit accessibility, security headers/CSP, dependency vulnerabilities và performance.
- Parameterize đường dẫn DB E2E để chạy được ngoài `D:\Food_Project`.

### Low

- Bổ sung tài liệu vận hành production, sơ đồ environment và runbook sự cố.
- Thêm model card, dataset lineage, metrics, test fixtures versioned và quy trình cập nhật weights.
- Bổ sung UI quản lý quan hệ RestaurantFood nếu nghiệp vụ cần admin duy trì danh sách món/giá/signature tại quán.

---

## 18. Tài liệu và source tham chiếu

- [Backend API router](Backend/server/app/routers/api.py)
- [FastAPI app và middleware](Backend/server/app/main.py)
- [Database models](Backend/server/app/models/__init__.py)
- [Database setup](Backend/server/app/db.py)
- [Input schemas](Backend/server/app/schemas/__init__.py)
- [Authentication dependencies](Backend/server/app/core/deps.py)
- [Password/JWT security](Backend/server/app/core/security.py)
- [API error envelope](Backend/server/app/core/errors.py)
- [AI search adapter](Backend/server/app/adapters/ai_search.py)
- [AI itinerary adapter](Backend/server/app/adapters/ai_itinerary.py)
- [Itinerary fallback](Backend/server/app/services/itinerary_fallback.py)
- [Local AI inference](Backend/server/app/services/ai_service.py)
- [Client routes](client/src/App.tsx)
- [Client API endpoints](client/src/api/endpoints.ts)
- [Client HTTP/auth handling](client/src/api/http.ts)
- [Public pages](client/src/pages/PublicPages.tsx)
- [Account pages](client/src/pages/AccountPages.tsx)
- [Admin page](client/src/pages/AdminPage.tsx)
- [Map component](client/src/components/MapView.tsx)
- [Backend tests](Backend/server/tests/test_api.py)
- [AI adapter tests](Backend/server/tests/test_ai_adapters.py)
- [E2E tests](e2e/app.spec.ts)
- [Playwright config](playwright.config.ts)
- [Vercel routing config](vercel.json)
- [API contract](Backend/docs/CONTRACT.md)

### Phần chưa xác minh

Không có quyền/bằng chứng trong source hiện tại để kết luận về production deployment, dữ liệu production, AI provider credentials/responses, nguồn và chất lượng dataset, huấn luyện model, hiệu năng thực tế, uptime, backup, tải người dùng, CVE status hay mức độ tuân thủ pháp lý/privacy. Các mục này cần xác minh ở môi trường và tài liệu vận hành tương ứng.
