# AGENTS.md – Project Instructions & AI Agent Guidelines

## 1. Tổng quan dự án
- **Tên dự án:** Hệ thống Nhận diện và Gợi ý Ẩm thực Đà Nẵng (`PBL6-Food-Detector`)
- **Tài liệu bối cảnh bắt buộc:** Đọc `docs/CONTEXT.md` trước khi tạo notebook mới, đối sánh mô hình hoặc viết báo cáo để nắm rõ lịch sử Data Pipeline, kiến trúc lai (`Smart Conditional Cascade + Semantic Veto`) và các mốc thực nghiệm cũ.
- **Mục tiêu:** Huấn luyện, đánh giá và so sánh hiệu năng các mô hình **CNN** (phân loại tinh vùng ảnh món ăn) và **YOLO** (phát hiện đa món ăn trong ảnh), chuẩn hóa kết quả và tự động tổng hợp báo cáo thực nghiệm.
- **Môi trường huấn luyện:** Google Colab (GPU NVIDIA Tesla T4, giới hạn ~3–5 giờ/lần chạy). AI Agent tại máy cục bộ chịu trách nhiệm viết/chuẩn hóa notebook, chạy `scripts/compare.py`, tổng hợp metrics, vẽ biểu đồ so sánh và viết báo cáo.
- **Thông tin Dataset cố định (43 lớp = 35 món Việt Nam ID `0–34` + 8 đặc sản Đà Nẵng ID `35–42`):**
  - **Nhánh YOLO (Object Detection):** `Dataset-43class-Danang` — `Train: 16.873 | Val: 4.399 | Test: 2.202` ảnh gốc.
  - **Nhánh CNN (Image Classification):** `Dataset-CNN-43class` (cắt từ ground-truth, `CONTEXT_PADDING = 0.05`, `EXIF transpose`, lọc box `<32×32 px` & tỷ lệ `>5.0`, Zero Data Leakage) — `Train: 24.663 | Val: 5.772 | Test: 2.832` ảnh cắt (riêng 8 đặc sản Đà Nẵng: `1.849` train / `515` val / `238` test).
  - **Hạt giống ngẫu nhiên (Seed):** Cố định `SEED = 42` cho mọi thử nghiệm CNN mới.
  - **Nhóm 8 lớp đặc sản Đà Nẵng trọng tâm (ID `35–42`):** `banh_bot_loc`, `banh_trang_cuon_thit_heo`, `banh_trang_kep`, `be_thui`, `com_ga_hoi_an`, `kem_bo`, `mit_tron`, `oc_hut`.

---

## 2. Cấu trúc thư mục thực tế của dự án
Mọi thao tác đọc/ghi của Agent phải tuân thủ đúng cấu trúc 2 tầng (`<nhánh>/<họ_mô_hình>/<tên_thử_nghiệm>/`) sau:

```text
PBL6/
├── AGENTS.md                                  # File quy định này
├── .gitignore                                 # Bắt buộc chặn: **/weights/, **/.ipynb_checkpoints/, **/__pycache__/, .DS_Store
├── docs/
│   └── CONTEXT.md                             # Bối cảnh dự án, Data Pipeline 7 bước & mốc thực nghiệm
├── src/                                       # Mã nguồn Website (Backend/Frontend)
├── scripts/
│   └── compare.py                             # Script tự động quét experiments/ xuất bảng & biểu đồ so sánh
├── experiments/
│   ├── cnn/
│   │   ├── Resnet50/                          # Họ mô hình ResNet-50
│   │   │   └── <ExpID_ModelName>/             # VD: Exp01_ResNet50_Baseline/, Exp02_ResNet50_CBAM/, Exp03_ResNet50_CBAM_BalancedLoss/
│   │   │       ├── <NotebookName>.ipynb
│   │   │       ├── config.json                # Siêu tham số, số params, inference_ms
│   │   │       ├── training_history.csv       # Loss & metrics theo từng epoch
│   │   │       ├── per_class_metrics.csv      # Precision, Recall, F1 cho từng lớp (43 lớp)
│   │   │       ├── weights/                   # Chứa best_model.pth, last_model.pth (CẤM ĐỌC/COMMIT)
│   │   │       └── plots/                     # Chứa training_curves.png, confusion_matrix_*.png
│   │   └── EfficientNetB0/                    # Họ mô hình EfficientNet-B0 (hoặc thêm ConvNeXt/, ...)
│   │       └── <ExpID_ModelName>/
│   └── yolo/
│       ├── yolov11/                           # Họ mô hình YOLO11
│       │   └── <RunName>/                     # VD: 43Class_MoiNhat/
│       │       ├── <NotebookName>.ipynb       # VD: PBL6_43class.ipynb
│       │       ├── args.yaml                  # Cấu hình huấn luyện Ultralytics
│       │       ├── results.csv                # Loss & P/R/mAP theo từng epoch
│       │       ├── weights/                   # Chứa best.pt, last.pt (CẤM ĐỌC/COMMIT)
│       │       └── *.png, labels.jpg          # Giữ nguyên vị trí output mặc định của Ultralytics
│       └── yolov8/                            # Họ mô hình YOLOv8
│           └── <RunName>/
└── reports/
    ├── leaderboard_cnn.csv                    # Bảng xếp hạng tổng hợp nhánh CNN
    ├── leaderboard_yolo.csv                   # Bảng xếp hạng tổng hợp nhánh YOLO
    ├── comparison_plots/                      # Biểu đồ so sánh nhiều mô hình
    └── final_report.md                        # Báo cáo phân tích & kết luận thực nghiệm
```
