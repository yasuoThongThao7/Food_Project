import gc
import io
import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image, ImageOps
from torchvision import models, transforms
from ultralytics import YOLO

logger = logging.getLogger(__name__)

# ==============================================================================
# 1. CẤU HÌNH ĐƯỜNG DẪN TRỌNG SỐ TRONG app/weights/ & SIÊU THAM SỐ SUY LUẬN
# ==============================================================================
APP_DIR = Path(__file__).resolve().parent.parent  # .../Backend/server/app
WEIGHTS_DIR = APP_DIR / "weights"

NUM_CLASSES = 43

# Ngưỡng phát hiện và định tuyến (Smart Conditional Cascade Thresholds)
YOLO_PROPOSAL_CONF = 0.25      # Hạ xuống 0.25 ở bước 1 để không bỏ sót các món khó
YOLO_IOU_THRESHOLD = 0.45      # Ngưỡng NMS của YOLO
SPATIAL_DEDUP_IOU = 0.70       # Chỉ loại 2 khung chồng khít lên cùng 1 đĩa (IoU > 0.70), giữ mọi đĩa tách biệt
FINAL_CONF_THRESHOLD = 0.35    # Ngưỡng hiển thị cuối cùng trả về cho Frontend (>= 35%)
HIGH_CONF_BYPASS_CNN = 0.80    # Nếu YOLO >= 0.80 VÀ không thuộc nhóm dễ nhầm -> Bỏ qua CNN

# Tham số cắt ảnh cho CNN (Khớp 100% với pipeline huấn luyện 43 lớp)
CONTEXT_PADDING = 0.05
MIN_CNN_BOX_SIZE = 32
LABEL_SMOOTHING_FACTOR = 0.90  # Hiệu chuẩn xác suất cho các bản train với label_smoothing=0.1

DANANG_CLASS_IDS = set(range(35, 43))
CONFUSABLE_CLASS_IDS = {
    0,   # Banh canh
    2,   # Banh cuon
    9,   # Bun bo Hue
    13,  # Bun rieu
    14,  # Cha gio
    15,  # Com tam
    16,  # Goi cuon
    18,  # Hu tieu
    22,  # Pho
    25,  # Banh beo
    26,  # Cao lau
    27,  # Mi Quang
    29,  # Bun cha ca
    30,  # Com chien ga
    32,  # Nom hoa chuoi
} | DANANG_CLASS_IDS

COLOR_PALETTE = [
    "#FF3B30",  # 1. Đỏ cam
    "#34C759",  # 2. Xanh lá
    "#007AFF",  # 3. Xanh dương
    "#FF9500",  # 4. Vàng cam
    "#AF52DE",  # 5. Tím
    "#00C7BE",  # 6. Xanh ngọc
    "#FF2D55",  # 7. Hồng đậm
    "#FFCC00",  # 8. Vàng tươi
]

# Danh sách 2 model YOLO trong app/weights/yolo/
YOLO_SPECS: List[Dict[str, Any]] = [
    {
        "id": "yolo11n",
        "label": "YOLO11n (Mặc định)",
        "short_label": "YOLO11n",
        "is_default": True,
        "path": WEIGHTS_DIR / "yolo" / "yolov11" / "yolov11.pt",
    },
    {
        "id": "yolov8n",
        "label": "YOLOv8n (Đối chứng)",
        "short_label": "YOLOv8n",
        "is_default": False,
        "path": WEIGHTS_DIR / "yolo" / "yolov8" / "yolov8.pt",
    },
]

# Danh sách 2 model CNN tốt nhất trong app/weights/cnn/ + tùy chọn tắt CNN
CNN_SPECS: List[Dict[str, Any]] = [
    {
        "id": "efficientnet_b0",
        "label": "EfficientNet-B0 + GeM + Balanced Loss (Mặc định)",
        "short_label": "EfficientNet-B0 GeM",
        "arch": "efficientnet_b0_gem",
        "use_label_smoothing_cal": True,
        "is_default": True,
        "path": WEIGHTS_DIR / "cnn" / "effecient" / "EfficientNetB0.pth",
    },
    {
        "id": "resnet50",
        "label": "ResNet-50 + CBAM + Balanced Loss",
        "short_label": "ResNet-50 CBAM",
        "arch": "resnet50_cbam",
        "use_label_smoothing_cal": True,
        "is_default": False,
        "path": WEIGHTS_DIR / "cnn" / "resnet50" / "resnet50.pth",
    },
    {
        "id": "none",
        "label": "Không dùng CNN (YOLO Only)",
        "short_label": "YOLO Only",
        "arch": "none",
        "use_label_smoothing_cal": False,
        "is_default": False,
        "path": None,
    },
]


def _build_registry() -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    yolo_reg: Dict[str, Dict[str, Any]] = {}
    for spec in YOLO_SPECS:
        if spec["path"] is not None and spec["path"].is_file():
            yolo_reg[spec["id"]] = spec
        else:
            logger.warning("YOLO weight not found for '%s': %s", spec["id"], spec["path"])

    cnn_reg: Dict[str, Dict[str, Any]] = {}
    for spec in CNN_SPECS:
        if spec["id"] == "none":
            cnn_reg["none"] = spec
            continue
        if spec["path"] is not None and spec["path"].is_file():
            cnn_reg[spec["id"]] = spec
        else:
            logger.warning("CNN weight not found for '%s': %s", spec["id"], spec["path"])
    return yolo_reg, cnn_reg


YOLO_REGISTRY, CNN_REGISTRY = _build_registry()

DEFAULT_YOLO_ID = (
    "yolo11n" if "yolo11n" in YOLO_REGISTRY else next(iter(YOLO_REGISTRY.keys()), "")
)
DEFAULT_CNN_ID = (
    "efficientnet_b0"
    if "efficientnet_b0" in CNN_REGISTRY
    else (
        "resnet50"
        if "resnet50" in CNN_REGISTRY
        else next(iter(CNN_REGISTRY.keys()), "none")
    )
)


def get_available_models() -> Dict[str, Any]:
    """Trả về danh sách model YOLO & CNN thực tế tìm thấy trong app/weights/ kèm model mặc định."""
    return {
        "yolo_models": [
            {
                "id": item["id"],
                "label": item["label"],
                "short_label": item["short_label"],
                "is_default": item["id"] == DEFAULT_YOLO_ID,
            }
            for item in YOLO_REGISTRY.values()
        ],
        "cnn_models": [
            {
                "id": item["id"],
                "label": item["label"],
                "short_label": item["short_label"],
                "use_label_smoothing_cal": item["use_label_smoothing_cal"],
                "is_default": item["id"] == DEFAULT_CNN_ID,
            }
            for item in CNN_REGISTRY.values()
        ],
        "defaults": {
            "yolo": DEFAULT_YOLO_ID,
            "cnn": DEFAULT_CNN_ID,
        },
        "device": str(DEVICE),
    }


# ==============================================================================
# 2. ĐỊNH NGHĨA KIẾN TRÚC CNN (EFFICIENTNET-B0 + GeM & RESNET-50 + CBAM)
# ==============================================================================
class ChannelAttention(nn.Module):
    def __init__(self, in_planes: int, reduction: int = 16):
        super().__init__()
        mid_planes = max(in_planes // reduction, 16)
        self.avg_pool = nn.AdaptiveAvgPool2d(1)
        self.max_pool = nn.AdaptiveMaxPool2d(1)
        self.shared_mlp = nn.Sequential(
            nn.Conv2d(in_planes, mid_planes, kernel_size=1, bias=False),
            nn.ReLU(inplace=True),
            nn.Conv2d(mid_planes, in_planes, kernel_size=1, bias=False),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        avg_out = self.shared_mlp(self.avg_pool(x))
        max_out = self.shared_mlp(self.max_pool(x))
        return x * torch.sigmoid(avg_out + max_out)


class SpatialAttention(nn.Module):
    def __init__(self, kernel_size: int = 7):
        super().__init__()
        self.conv = nn.Sequential(
            nn.Conv2d(2, 1, kernel_size, padding=kernel_size // 2, bias=False),
            nn.BatchNorm2d(1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        avg_out = torch.mean(x, dim=1, keepdim=True)
        max_out, _ = torch.max(x, dim=1, keepdim=True)
        spatial = torch.cat([avg_out, max_out], dim=1)
        return x * torch.sigmoid(self.conv(spatial))


class CBAMBlock(nn.Module):
    def __init__(self, in_planes: int, reduction: int = 16, spatial_kernel: int = 7):
        super().__init__()
        self.ca = ChannelAttention(in_planes, reduction=reduction)
        self.sa = SpatialAttention(kernel_size=spatial_kernel)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return 0.5 * self.sa(self.ca(x)) + 0.5 * x


class ResNet50_CBAM(nn.Module):
    def __init__(self, num_classes: int = NUM_CLASSES):
        super().__init__()
        base = models.resnet50(weights=None)
        self.conv1 = base.conv1
        self.bn1 = base.bn1
        self.relu = base.relu
        self.maxpool = base.maxpool
        self.layer1 = base.layer1
        self.layer2 = base.layer2
        self.layer3 = base.layer3
        self.cbam3 = CBAMBlock(1024)
        self.layer4 = base.layer4
        self.cbam4 = CBAMBlock(2048)
        self.avgpool = base.avgpool
        self.classifier = nn.Sequential(
            nn.Dropout(0.3),
            nn.Linear(2048, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.maxpool(self.relu(self.bn1(self.conv1(x))))
        x = self.layer2(self.layer1(x))
        x = self.cbam4(self.layer4(self.cbam3(self.layer3(x))))
        return self.classifier(torch.flatten(self.avgpool(x), 1))


class GeM(nn.Module):
    """Generalized Mean Pooling với tham số p học được (clamp >= 1.0)."""

    def __init__(self, p: float = 3.0, eps: float = 1e-6):
        super().__init__()
        self.p = nn.Parameter(torch.ones(1) * p)
        self.eps = eps

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        p = self.p.clamp(min=1.0)
        orig_dtype = x.dtype
        x_fp32 = x.float().clamp(min=self.eps).pow(p)
        out = F.adaptive_avg_pool2d(x_fp32, (1, 1)).pow(1.0 / p)
        return out.to(orig_dtype)


def _build_cnn_architecture(arch: str, num_classes: int = NUM_CLASSES) -> nn.Module:
    if arch == "efficientnet_b0_gem":
        net = models.efficientnet_b0(weights=None)
        net.avgpool = GeM(p=3.0, eps=1e-6)
        in_features = net.classifier[1].in_features  # 1280
        net.classifier = nn.Sequential(
            nn.Dropout(p=0.3, inplace=True),
            nn.Linear(in_features, num_classes),
        )
        return net
    if arch == "efficientnet_b0":
        net = models.efficientnet_b0(weights=None)
        in_features = net.classifier[1].in_features  # 1280
        net.classifier[1] = nn.Linear(in_features, num_classes)
        return net
    if arch == "resnet50_cbam":
        return ResNet50_CBAM(num_classes=num_classes)
    if arch == "resnet50":
        net = models.resnet50(weights=None)
        net.fc = nn.Linear(net.fc.in_features, num_classes)
        return net
    raise ValueError(f"Kiến trúc CNN không được hỗ trợ: {arch}")


# ==============================================================================
# 3. THIẾT BỊ & LAZY-LOADING + CACHE GIỚI HẠN (TỐI ĐA 1 YOLO + 1 CNN TRONG RAM)
# ==============================================================================
def get_optimal_device() -> torch.device:
    if torch.cuda.is_available():
        return torch.device("cuda")
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


DEVICE = get_optimal_device()
logger.info("AI Service device: %s | YOLO models: %s | CNN models: %s",
            DEVICE, list(YOLO_REGISTRY.keys()), list(CNN_REGISTRY.keys()))

IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]

cnn_eval_transform = transforms.Compose([
    transforms.Resize((256, 256)),
    transforms.CenterCrop(224),
    transforms.ToTensor(),
    transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
])

_cached_yolo: Dict[str, Any] = {"id": None, "model": None}
_cached_cnn: Dict[str, Any] = {"id": None, "model": None}


def _release_memory() -> None:
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    elif hasattr(torch, "mps") and hasattr(torch.mps, "empty_cache") and torch.backends.mps.is_available():
        torch.mps.empty_cache()


def get_yolo_model(yolo_id: Optional[str] = None) -> Tuple[str, Dict[str, Any], YOLO]:
    chosen_id = (yolo_id or DEFAULT_YOLO_ID).strip()
    if chosen_id not in YOLO_REGISTRY:
        raise ValueError(f"Model YOLO không hợp lệ hoặc chưa có trọng số: '{chosen_id}'")

    spec = YOLO_REGISTRY[chosen_id]
    if _cached_yolo["id"] == chosen_id and _cached_yolo["model"] is not None:
        return chosen_id, spec, _cached_yolo["model"]

    if _cached_yolo["model"] is not None:
        logger.info("Unloading previous YOLO model: %s", _cached_yolo["id"])
        _cached_yolo["model"] = None
        _cached_yolo["id"] = None
        _release_memory()

    weight_path = spec["path"]
    logger.info("Loading YOLO model [%s] from: %s", chosen_id, weight_path)
    model = YOLO(str(weight_path))
    _cached_yolo["id"] = chosen_id
    _cached_yolo["model"] = model
    return chosen_id, spec, model


def get_cnn_model(cnn_id: Optional[str] = None) -> Tuple[str, Dict[str, Any], Optional[nn.Module]]:
    chosen_id = (cnn_id or DEFAULT_CNN_ID).strip()
    if chosen_id not in CNN_REGISTRY:
        raise ValueError(f"Model CNN không hợp lệ hoặc chưa có trọng số: '{chosen_id}'")

    spec = CNN_REGISTRY[chosen_id]
    if chosen_id == "none":
        if _cached_cnn["model"] is not None:
            logger.info("Unloading previous CNN model (%s) for YOLO-Only mode", _cached_cnn["id"])
            _cached_cnn["model"] = None
            _cached_cnn["id"] = None
            _release_memory()
        return "none", spec, None

    if _cached_cnn["id"] == chosen_id and _cached_cnn["model"] is not None:
        return chosen_id, spec, _cached_cnn["model"]

    if _cached_cnn["model"] is not None:
        logger.info("Unloading previous CNN model: %s", _cached_cnn["id"])
        _cached_cnn["model"] = None
        _cached_cnn["id"] = None
        _release_memory()

    weight_path = spec["path"]
    ckpt = torch.load(weight_path, map_location=DEVICE, weights_only=False)
    state_dict = (
        ckpt["model_state_dict"]
        if isinstance(ckpt, dict) and "model_state_dict" in ckpt
        else ckpt
    )
    arch = spec["arch"]
    # Tự động nhận diện kiến trúc thực tế từ state_dict để tránh lệch file trọng số
    if arch == "resnet50_cbam" and not any("cbam" in k or "classifier" in k for k in state_dict.keys()):
        logger.warning(
            "Checkpoint '%s' không chứa khóa CBAM (là bản ResNet-50 Baseline); tự động chuyển sang kiến trúc resnet50.",
            weight_path,
        )
        arch = "resnet50"
    elif arch == "efficientnet_b0_gem" and not any("avgpool.p" in k for k in state_dict.keys()):
        logger.warning(
            "Checkpoint '%s' không chứa khóa GeM (avgpool.p); tự động chuyển sang kiến trúc efficientnet_b0.",
            weight_path,
        )
        arch = "efficientnet_b0"

    logger.info("Loading CNN model [%s] (%s) from: %s", chosen_id, arch, weight_path)
    net = _build_cnn_architecture(arch, num_classes=NUM_CLASSES)
    net.load_state_dict(state_dict, strict=True)
    net.to(DEVICE)
    net.eval()

    _cached_cnn["id"] = chosen_id
    _cached_cnn["model"] = net
    return chosen_id, spec, net


# ==============================================================================
# 4. ĐỊNH TUYẾN & HỢP NHẤT XÁC SUẤT (SMART CONDITIONAL CASCADE + SEMANTIC VETO)
# ==============================================================================
def should_trigger_cnn(
    cls_id: int, conf_yolo: float, box_w: float, box_h: float, cnn_enabled: bool
) -> bool:
    if not cnn_enabled:
        return False
    if box_w < MIN_CNN_BOX_SIZE or box_h < MIN_CNN_BOX_SIZE:
        return False
    if conf_yolo < HIGH_CONF_BYPASS_CNN:
        return True
    if cls_id in CONFUSABLE_CLASS_IDS:
        return True
    return False


def crop_with_context_padding(
    image: Image.Image, xyxy: List[float], img_w: int, img_h: int
) -> Image.Image:
    x1, y1, x2, y2 = xyxy
    bw = x2 - x1
    bh = y2 - y1
    pad_w = bw * CONTEXT_PADDING
    pad_h = bh * CONTEXT_PADDING

    cx1 = max(0, int(round(x1 - pad_w)))
    cy1 = max(0, int(round(y1 - pad_h)))
    cx2 = min(img_w, int(round(x2 + pad_w)))
    cy2 = min(img_h, int(round(y2 + pad_h)))
    return image.crop((cx1, cy1, cx2, cy2))


def fuse_yolo_and_cnn_decision(
    yolo_cls_id: int,
    yolo_conf: float,
    cnn_probs: torch.Tensor,
    use_label_smoothing_cal: bool,
    yolo_tag: str,
    cnn_tag: str,
) -> Tuple[int, float, str]:
    cnn_cls_id = int(torch.argmax(cnn_probs).item())
    raw_cnn_conf = float(cnn_probs[cnn_cls_id].item())

    if use_label_smoothing_cal:
        calibrated_cnn_conf = min(0.995, raw_cnn_conf / LABEL_SMOOTHING_FACTOR)
        cnn_prob_for_yolo_cls = float(cnn_probs[yolo_cls_id].item()) / LABEL_SMOOTHING_FACTOR
    else:
        calibrated_cnn_conf = raw_cnn_conf
        cnn_prob_for_yolo_cls = float(cnn_probs[yolo_cls_id].item())

    if cnn_cls_id == yolo_cls_id:
        fused_conf = (0.45 * yolo_conf) + (0.55 * calibrated_cnn_conf)
        final_conf = max(yolo_conf, fused_conf)
        return yolo_cls_id, min(0.995, final_conf), f"{yolo_tag}+{cnn_tag}(Agreed)"

    both_in_confusable = (yolo_cls_id in CONFUSABLE_CLASS_IDS) and (cnn_cls_id in CONFUSABLE_CLASS_IDS)
    valid_internal_refinement = (
        both_in_confusable
        and (calibrated_cnn_conf >= 0.45)
        and (calibrated_cnn_conf >= yolo_conf * 0.70)
    )
    cross_domain_veto = (
        (not both_in_confusable)
        and (calibrated_cnn_conf >= 0.85)
        and (yolo_conf < 0.55)
    )

    if valid_internal_refinement or cross_domain_veto:
        final_conf = (0.65 * calibrated_cnn_conf) + (0.35 * yolo_conf)
        return cnn_cls_id, min(0.995, final_conf), f"{cnn_tag}(Refined)"

    adjusted_yolo_conf = (0.80 * yolo_conf) + (0.20 * min(1.0, cnn_prob_for_yolo_cls))
    return yolo_cls_id, adjusted_yolo_conf, f"{yolo_tag}(Retained)"


# ==============================================================================
# 5. HÀM XỬ LÝ CHÍNH ĐƯỢC GỌI TỪ API ENDPOINT `/predict`
# ==============================================================================
def _compute_iou(box_a: List[float], box_b: List[float]) -> float:
    """Tính IoU giữa 2 bounding box dạng [x1, y1, x2, y2]."""
    ix1 = max(box_a[0], box_b[0])
    iy1 = max(box_a[1], box_b[1])
    ix2 = min(box_a[2], box_b[2])
    iy2 = min(box_a[3], box_b[3])
    inter_w = max(0.0, ix2 - ix1)
    inter_h = max(0.0, iy2 - iy1)
    inter_area = inter_w * inter_h
    if inter_area <= 0.0:
        return 0.0
    area_a = max(0.0, box_a[2] - box_a[0]) * max(0.0, box_a[3] - box_a[1])
    area_b = max(0.0, box_b[2] - box_b[0]) * max(0.0, box_b[3] - box_b[1])
    union = area_a + area_b - inter_area
    return inter_area / union if union > 0.0 else 0.0


def _spatial_nms_filter(
    candidates: List[Dict[str, Any]], iou_threshold: float = SPATIAL_DEDUP_IOU
) -> List[Dict[str, Any]]:
    """
    Giữ lại TẤT CẢ các đối tượng tách biệt (kể cả trùng tên món),
    chỉ loại bỏ khung có xác suất thấp hơn khi chồng khít lên cùng 1 đĩa (IoU > iou_threshold).
    """
    sorted_cands = sorted(candidates, key=lambda x: x["conf_raw"], reverse=True)
    kept: List[Dict[str, Any]] = []
    for cand in sorted_cands:
        if any(_compute_iou(cand["xyxy"], prev["xyxy"]) > iou_threshold for prev in kept):
            continue
        kept.append(cand)
    return kept


def process_image_and_predict(
    file_bytes: bytes,
    yolo_model_id: Optional[str] = None,
    cnn_model_id: Optional[str] = None,
) -> dict:
    yolo_id, yolo_spec, active_yolo = get_yolo_model(yolo_model_id)
    cnn_id, cnn_spec, active_cnn = get_cnn_model(cnn_model_id)

    t_start = time.perf_counter()

    try:
        original_image = Image.open(io.BytesIO(file_bytes))
        original_image = ImageOps.exif_transpose(original_image).convert("RGB")
        img_width, img_height = original_image.size
    except Exception:
        raise ValueError("Không thể đọc được file ảnh. Vui lòng thử lại.")

    yolo_tag = yolo_spec["short_label"]
    cnn_tag = cnn_spec["short_label"]

    results = active_yolo.predict(
        source=original_image,
        conf=YOLO_PROPOSAL_CONF,
        iou=YOLO_IOU_THRESHOLD,
        verbose=False,
    )
    res = results[0]

    proposals: List[Dict[str, Any]] = []
    crops_for_cnn: List[torch.Tensor] = []
    proposal_indices_for_cnn: List[int] = []

    for box in res.boxes:
        conf_yolo = float(box.conf[0])
        cls_yolo = int(box.cls[0])
        xyxy = box.xyxy[0].tolist()

        x1, y1, x2, y2 = xyxy
        box_w = max(0.0, x2 - x1)
        box_h = max(0.0, y2 - y1)

        item = {
            "yolo_cls_id": cls_yolo,
            "yolo_conf": conf_yolo,
            "final_cls_id": cls_yolo,
            "final_conf_raw": conf_yolo,
            "xyxy": xyxy,
            "source_model": f"{yolo_tag}(FastPath)" if active_cnn is not None else f"{yolo_tag}(Only)",
        }
        prop_idx = len(proposals)
        proposals.append(item)

        if should_trigger_cnn(cls_yolo, conf_yolo, box_w, box_h, cnn_enabled=(active_cnn is not None)):
            cropped_img = crop_with_context_padding(original_image, xyxy, img_width, img_height)
            crops_for_cnn.append(cnn_eval_transform(cropped_img))
            proposal_indices_for_cnn.append(prop_idx)

    if crops_for_cnn and active_cnn is not None:
        batch_tensor = torch.stack(crops_for_cnn, dim=0).to(DEVICE)
        with torch.inference_mode():
            logits = active_cnn(batch_tensor)
            probs_batch = F.softmax(logits, dim=1).cpu()

        for batch_i, prop_idx in enumerate(proposal_indices_for_cnn):
            prop = proposals[prop_idx]
            final_cid, final_conf, src_tag = fuse_yolo_and_cnn_decision(
                yolo_cls_id=prop["yolo_cls_id"],
                yolo_conf=prop["yolo_conf"],
                cnn_probs=probs_batch[batch_i],
                use_label_smoothing_cal=bool(cnn_spec["use_label_smoothing_cal"]),
                yolo_tag=yolo_tag,
                cnn_tag=cnn_tag,
            )
            prop["final_cls_id"] = final_cid
            prop["final_conf_raw"] = final_conf
            prop["source_model"] = src_tag

    # Giữ TẤT CẢ các đối tượng đạt ngưỡng >= 35% (KHÔNG lọc trùng theo lớp),
    # chỉ khử trùng không gian nếu 2 khung đè khít lên cùng 1 đĩa (IoU > 0.70)
    valid_objects: List[Dict[str, Any]] = []
    for prop in proposals:
        conf_final = prop["final_conf_raw"]
        if conf_final < FINAL_CONF_THRESHOLD:
            continue

        cls_id = prop["final_cls_id"]
        cls_name = active_yolo.names[cls_id]
        valid_objects.append({
            "class_id": cls_id,
            "class_name": cls_name,
            "conf_raw": conf_final,
            "confidence": round(conf_final * 100, 2),
            "xyxy": prop["xyxy"],
            "source_model": prop["source_model"],
        })

    sorted_items = _spatial_nms_filter(valid_objects, iou_threshold=SPATIAL_DEDUP_IOU)

    elapsed_ms = round((time.perf_counter() - t_start) * 1000, 2)
    models_used = {
        "yolo": yolo_id,
        "yolo_label": yolo_spec["short_label"],
        "cnn": cnn_id,
        "cnn_label": cnn_spec["short_label"],
    }

    if not sorted_items:
        response = {
            "success": False,
            "require_retake": True,
            "message": "Không nhận diện rõ món ăn (độ chính xác dưới 35%). Vui lòng chụp lại ảnh gần và rõ nét hơn!",
            "image_size": {"width": img_width, "height": img_height},
            "inference_time_ms": elapsed_ms,
            "inference_ms": elapsed_ms,
            "models_used": models_used,
            "cnn_triggered_boxes": len(crops_for_cnn),
            "total_dishes": 0,
            "dishes": [],
        }
        logger.info("AI prediction response:\n%s", json.dumps(response, ensure_ascii=False, indent=2))
        return response

    dishes_output = []
    class_color_map: Dict[int, str] = {}

    for obj_idx, item in enumerate(sorted_items):
        x1, y1, x2, y2 = item["xyxy"]
        x1, y1 = max(0.0, x1), max(0.0, y1)
        x2, y2 = min(float(img_width), x2), min(float(img_height), y2)
        cid = item["class_id"]
        if cid not in class_color_map:
            class_color_map[cid] = COLOR_PALETTE[len(class_color_map) % len(COLOR_PALETTE)]
        color = class_color_map[cid]

        dishes_output.append({
            "id": obj_idx,
            "order": obj_idx + 1,
            "class_id": item["class_id"],
            "class_name": item["class_name"],
            "confidence": item["confidence"],
            "color": color,
            "source_model": item["source_model"],
            "bbox": [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
            "box_percent": {
                "left": round((x1 / img_width) * 100, 2),
                "top": round((y1 / img_height) * 100, 2),
                "width": round(((x2 - x1) / img_width) * 100, 2),
                "height": round(((y2 - y1) / img_height) * 100, 2),
            },
        })

    response = {
        "success": True,
        "require_retake": False,
        "message": f"Nhận diện thành công {len(dishes_output)} món ăn.",
        "image_size": {"width": img_width, "height": img_height},
        "inference_time_ms": elapsed_ms,
        "inference_ms": elapsed_ms,
        "models_used": models_used,
        "cnn_triggered_boxes": len(crops_for_cnn),
        "total_dishes": len(dishes_output),
        "dishes": dishes_output,
    }
    logger.info("AI prediction response:\n%s", json.dumps(response, ensure_ascii=False, indent=2))
    return response
