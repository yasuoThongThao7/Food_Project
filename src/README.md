# Da Nang Food Guide

Ứng dụng hướng dẫn khám phá ẩm thực Đà Nẵng, với giao diện bản đồ tương tác và API Python hỗ trợ tìm kiếm địa điểm, itinerary và quản trị dữ liệu.

🌐 **Website:** https://food-project-livid.vercel.app

## Công nghệ

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, React Leaflet
- **Backend:** Python, FastAPI
- **Cơ sở dữ liệu:** SQLite
- **Kiểm thử:** Playwright

## Cấu trúc thư mục

```text
Food_Project/
├── Backend/          # API FastAPI
├── client/           # Ứng dụng React + TypeScript
├── e2e/              # Kiểm thử end-to-end bằng Playwright
├── package.json      # Script kiểm tra dự án chung
└── vercel.json       # Cấu hình triển khai Vercel
```

## Yêu cầu

- Node.js 18 trở lên
- npm
- Python 3.10 trở lên

## Cài đặt

### 1. Clone repository

```bash
git clone https://github.com/yasuoThongThao7/Food_Project.git
cd Food_Project
```

### 2. Cấu hình backend

Tạo file môi trường từ mẫu:

```bash
cp .env.example .env
```

Trên Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Tạo môi trường Python và cài dependencies tại thư mục backend:

```bash
cd Backend
python -m venv .venv
```

Kích hoạt môi trường:

- macOS/Linux: `source .venv/bin/activate`
- Windows: `.venv\Scripts\activate`

Sau đó cài FastAPI và uvicorn nếu chưa có trong môi trường:

```bash
pip install fastapi uvicorn[standard] sqlalchemy pydantic python-dotenv python-jose passlib httpx
```

Chạy backend:

```bash
python main.py
```

Backend mặc định chạy tại `http://localhost:8000`.

### 3. Cấu hình frontend

Mở terminal mới tại thư mục gốc dự án:

```bash
cd client
cp .env.example .env
npm install
npm run dev
```

Frontend mặc định chạy tại `http://localhost:5173`.

## Biến môi trường

### Backend — `.env`

| Biến | Mô tả |
|---|---|
| `DATABASE_URL` | Chuỗi kết nối SQLite hoặc cơ sở dữ liệu khác |
| `JWT_SECRET` | Khóa bí mật dùng để ký JWT |
| `ADMIN_EMAIL` | Email tài khoản quản trị |
| `ADMIN_PASSWORD` | Mật khẩu tài khoản quản trị |
| `AI_SEARCH_URL` | Endpoint adapter tìm kiếm AI |
| `AI_SEARCH_KEY` | Khóa truy cập adapter tìm kiếm AI |
| `AI_ITINERARY_URL` | Endpoint adapter tạo lịch trình AI |
| `AI_ITINERARY_KEY` | Khóa truy cập adapter tạo lịch trình AI |
| `AI_TIMEOUT_MS` | Thời gian chờ gọi AI, mặc định `15000` ms |
| `AI_MIN_CONF` | Ngưỡng tin cậy tối thiểu |
| `MOCK_AI` | Bật/tắt dữ liệu AI mô phỏng |
| `CORS_ORIGINS` | Các origin được phép truy cập API |

### Frontend — `client/.env`

```dotenv
VITE_API_URL=http://localhost:8000
```

## Scripts

### Frontend

```bash
cd client
npm run dev       # Chạy development server
npm run build     # Build production
npm run lint      # Kiểm tra lint
npm run preview   # Preview bản build
```

### Kiểm tra đồng bộ và e2e

```bash
npm run check:sync
npm run test:e2e
```

> `npm run check:sync` sử dụng đường dẫn `.venv` dành cho Windows trong script hiện tại. Trên macOS/Linux, có thể kích hoạt môi trường Python rồi chạy trực tiếp các script kiểm tra trong thư mục tương ứng.

## Triển khai

Dự án đã được cấu hình cho Vercel qua `vercel.json`. Frontend có thể build bằng lệnh:

```bash
cd client
npm run build
```

## Đóng góp

1. Fork repository
2. Tạo nhánh mới cho thay đổi
3. Commit và push code
4. Tạo Pull Request mô tả rõ nội dung thay đổi
