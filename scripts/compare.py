#!/usr/bin/env python3
"""
scripts/compare.py

Automatically scans the 2-level experiment hierarchy:
  - CNN:  experiments/cnn/<ModelFamily>/<ExpName>/
  - YOLO: experiments/yolo/<ModelFamily>/<RunName>/

Aggregates metrics without fabricating missing values ("N/A" when absent),
exports leaderboards to reports/leaderboard_cnn.csv and reports/leaderboard_yolo.csv,
and saves 300-DPI comparison charts to reports/comparison_plots/.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

try:
    import yaml
except ImportError:
    yaml = None  # Fallback parser is implemented below

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


# ---------------------------------------------------------------------------
# Constants & Styling
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
EXPERIMENTS_DIR = PROJECT_ROOT / "experiments"
CNN_DIR = EXPERIMENTS_DIR / "cnn"
YOLO_DIR = EXPERIMENTS_DIR / "yolo"
REPORTS_DIR = PROJECT_ROOT / "reports"
PLOTS_DIR = REPORTS_DIR / "comparison_plots"

DANANG_IDS = set(range(35, 43))  # 8 Da Nang specialty classes (ID 35-42)

# Brand color palette
COLOR_PRIMARY = "#0F4761"     # Deep navy blue
COLOR_ACCENT = "#E07A5F"      # Terracotta / coral
COLOR_SECONDARY = "#2A9D8F"   # Teal
COLOR_FOURTH = "#E9C46A"      # Warm ochre (for 4th metric in YOLO chart)

CNN_COLUMNS = [
    "Model_Family",
    "Exp_Name",
    "Params_M",
    "Inference_ms",
    "Best_Epoch",
    "Val_Top1",
    "Val_Macro_F1",
    "Val_DN8_F1",
    "Test_Top1",
    "Test_Macro_F1",
    "Test_DN8_F1",
    "Min_Val_Loss",
]

YOLO_COLUMNS = [
    "Model_Family",
    "Run_Name",
    "Epochs",
    "ImgSz",
    "Precision",
    "Recall",
    "mAP50",
    "mAP50_95",
    "Val_Box_Loss",
    "Val_Cls_Loss",
]


# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------
def is_valid_number(val: Any) -> bool:
    if val is None or val == "N/A":
        return False
    try:
        f = float(val)
        return not (math.isnan(f) or math.isinf(f))
    except (TypeError, ValueError):
        return False


def fmt_metric(val: Any, decimals: int = 4) -> Any:
    if not is_valid_number(val):
        return "N/A"
    return round(float(val), decimals)


def fmt_int(val: Any) -> Any:
    if not is_valid_number(val):
        return "N/A"
    return int(round(float(val)))


def parse_simple_yaml(path: Path) -> Dict[str, Any]:
    """Read a YAML file using PyYAML if available, else a minimal key: value parser."""
    if yaml is not None:
        with path.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
            return data if isinstance(data, dict) else {}

    result: Dict[str, Any] = {}
    with path.open("r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#") or ":" not in line:
                continue
            key, val = line.split(":", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if val.lower() in ("null", "none", "~", ""):
                result[key] = None
            elif val.lower() == "true":
                result[key] = True
            elif val.lower() == "false":
                result[key] = False
            else:
                try:
                    result[key] = int(val)
                except ValueError:
                    try:
                        result[key] = float(val)
                    except ValueError:
                        result[key] = val
    return result


def find_first_column(df: pd.DataFrame, candidates: List[str]) -> Optional[str]:
    """Return the first matching column name (case-insensitive) from candidates."""
    lower_map = {c.strip().lower(): c for c in df.columns}
    for cand in candidates:
        if cand.lower() in lower_map:
            return lower_map[cand.lower()]
    return None


def find_history_csv(exp_dir: Path) -> Optional[Path]:
    for name in ("training_history.csv", "history.csv"):
        p = exp_dir / name
        if p.is_file():
            return p
    return None


def find_per_class_csv(exp_dir: Path) -> Optional[Path]:
    direct = exp_dir / "per_class_metrics.csv"
    if direct.is_file():
        return direct
    for p in sorted(exp_dir.glob("*metrics*.csv")):
        if p.is_file():
            return p
    return None


def extract_from_config(cfg: Dict[str, Any], keys: List[str]) -> Any:
    """Case-insensitive lookup across top-level and nested 'metrics'/'results' dicts."""
    sources = [cfg]
    for sub in ("metrics", "results", "summary", "model_info"):
        if isinstance(cfg.get(sub), dict):
            sources.append(cfg[sub])
    for src in sources:
        lower_map = {str(k).lower(): v for k, v in src.items()}
        for k in keys:
            if k.lower() in lower_map and is_valid_number(lower_map[k.lower()]):
                return float(lower_map[k.lower()])
    return None


# ---------------------------------------------------------------------------
# CNN Scanner
# ---------------------------------------------------------------------------
def parse_cnn_experiment(model_family: str, exp_dir: Path) -> Optional[Dict[str, Any]]:
    config_path = exp_dir / "config.json"
    history_path = find_history_csv(exp_dir)
    metrics_path = find_per_class_csv(exp_dir)

    if not (config_path.is_file() or history_path or metrics_path):
        return None

    cfg: Dict[str, Any] = {}
    if config_path.is_file():
        try:
            with config_path.open("r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, dict):
                    cfg = loaded
        except (json.JSONDecodeError, OSError):
            cfg = {}

    params_m = extract_from_config(cfg, ["params_m", "parameters_m", "total_params_m", "num_params_m"])
    if params_m is None:
        raw_params = extract_from_config(cfg, ["params", "total_params", "num_params"])
        if raw_params is not None:
            params_m = raw_params / 1e6 if raw_params > 1e4 else raw_params

    inference_ms = extract_from_config(
        cfg, ["inference_ms", "inference_time_ms", "latency_ms", "avg_inference_ms"]
    )

    best_epoch = extract_from_config(cfg, ["best_epoch"])
    val_top1 = extract_from_config(cfg, ["val_top1", "val_top1_acc", "best_val_top1"])
    val_macro_f1 = extract_from_config(cfg, ["val_macro_f1", "best_val_macro_f1"])
    val_dn8_f1 = extract_from_config(cfg, ["val_dn8_f1", "val_danang8_f1", "best_val_dn8_f1"])
    test_top1 = extract_from_config(cfg, ["test_top1", "test_top1_acc"])
    test_macro_f1 = extract_from_config(cfg, ["test_macro_f1"])
    test_dn8_f1 = extract_from_config(cfg, ["test_dn8_f1", "test_danang8_f1"])
    min_val_loss = extract_from_config(cfg, ["min_val_loss"])

    # 1) Parse training_history.csv / history.csv
    if history_path is not None:
        try:
            hist_df = pd.read_csv(history_path)
            hist_df.columns = [c.strip() for c in hist_df.columns]
            if not hist_df.empty:
                col_epoch = find_first_column(hist_df, ["epoch"])
                col_vloss = find_first_column(hist_df, ["val_loss", "v_loss"])
                col_vtop1 = find_first_column(hist_df, ["val_top1_acc", "val_top1", "v_top1", "val_acc"])
                col_vmf1 = find_first_column(hist_df, ["val_macro_f1", "v_mac_f1", "val_f1"])
                col_vdn8 = find_first_column(hist_df, ["val_danang8_f1", "val_dn8_f1", "v_dn8"])

                if col_vloss and min_val_loss is None:
                    min_val_loss = float(hist_df[col_vloss].min())

                # Select best epoch by Val Macro F1 (primary CNN criterion), fallback to Val Top-1
                best_idx = None
                if col_vmf1:
                    best_idx = hist_df[col_vmf1].idxmax()
                elif col_vtop1:
                    best_idx = hist_df[col_vtop1].idxmax()

                if best_idx is not None:
                    best_row = hist_df.loc[best_idx]
                    if best_epoch is None and col_epoch:
                        best_epoch = int(best_row[col_epoch])
                    if val_top1 is None and col_vtop1:
                        val_top1 = float(best_row[col_vtop1])
                    if val_macro_f1 is None and col_vmf1:
                        val_macro_f1 = float(best_row[col_vmf1])
                    if val_dn8_f1 is None and col_vdn8:
                        val_dn8_f1 = float(best_row[col_vdn8])
        except Exception as exc:
            print(f"[WARN] Failed reading {history_path}: {exc}")

    # 2) Parse per_class_metrics.csv / *_metrics.csv
    if metrics_path is not None:
        try:
            m_df = pd.read_csv(metrics_path)
            m_df.columns = [c.strip() for c in m_df.columns]
            if not m_df.empty:
                col_id = find_first_column(m_df, ["id", "class_id"])
                col_val_f1 = find_first_column(m_df, ["val_f1", "e3_val_f1"])
                col_val_sup = find_first_column(m_df, ["val_support"])
                col_val_rec = find_first_column(m_df, ["val_recall"])
                col_test_f1 = find_first_column(m_df, ["test_f1"])
                col_test_sup = find_first_column(m_df, ["test_support"])
                col_test_rec = find_first_column(m_df, ["test_recall"])

                if col_val_f1:
                    if val_macro_f1 is None:
                        val_macro_f1 = float(m_df[col_val_f1].mean())
                    if val_dn8_f1 is None and col_id:
                        dn8_df = m_df[m_df[col_id].isin(DANANG_IDS)]
                        if not dn8_df.empty:
                            val_dn8_f1 = float(dn8_df[col_val_f1].mean())

                if val_top1 is None and col_val_sup and col_val_rec:
                    total_sup = float(m_df[col_val_sup].sum())
                    if total_sup > 0:
                        val_top1 = float((m_df[col_val_sup] * m_df[col_val_rec]).sum() / total_sup)

                if col_test_f1:
                    if test_macro_f1 is None:
                        test_macro_f1 = float(m_df[col_test_f1].mean())
                    if test_dn8_f1 is None and col_id:
                        dn8_df = m_df[m_df[col_id].isin(DANANG_IDS)]
                        if not dn8_df.empty:
                            test_dn8_f1 = float(dn8_df[col_test_f1].mean())

                if test_top1 is None and col_test_sup and col_test_rec:
                    total_sup = float(m_df[col_test_sup].sum())
                    if total_sup > 0:
                        test_top1 = float((m_df[col_test_sup] * m_df[col_test_rec]).sum() / total_sup)
        except Exception as exc:
            print(f"[WARN] Failed reading {metrics_path}: {exc}")

    return {
        "Model_Family": model_family,
        "Exp_Name": exp_dir.name,
        "Params_M": fmt_metric(params_m, 2),
        "Inference_ms": fmt_metric(inference_ms, 2),
        "Best_Epoch": fmt_int(best_epoch),
        "Val_Top1": fmt_metric(val_top1, 4),
        "Val_Macro_F1": fmt_metric(val_macro_f1, 4),
        "Val_DN8_F1": fmt_metric(val_dn8_f1, 4),
        "Test_Top1": fmt_metric(test_top1, 4),
        "Test_Macro_F1": fmt_metric(test_macro_f1, 4),
        "Test_DN8_F1": fmt_metric(test_dn8_f1, 4),
        "Min_Val_Loss": fmt_metric(min_val_loss, 4),
    }


def scan_cnn_experiments() -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []
    if CNN_DIR.is_dir():
        for family_dir in sorted(CNN_DIR.iterdir()):
            if not family_dir.is_dir() or family_dir.name.startswith("."):
                continue
            for exp_dir in sorted(family_dir.iterdir()):
                if not exp_dir.is_dir() or exp_dir.name.startswith("."):
                    continue
                record = parse_cnn_experiment(family_dir.name, exp_dir)
                if record is not None:
                    rows.append(record)

    df = pd.DataFrame(rows, columns=CNN_COLUMNS)
    if not df.empty:
        # Sort descending by Val_Macro_F1 (N/A at bottom)
        sort_key = pd.to_numeric(df["Val_Macro_F1"], errors="coerce").fillna(-1.0)
        df = df.assign(_sort=sort_key).sort_values("_sort", ascending=False).drop(columns=["_sort"])
        df = df.reset_index(drop=True)
    return df


# ---------------------------------------------------------------------------
# YOLO Scanner
# ---------------------------------------------------------------------------
def parse_yolo_run(model_family: str, run_dir: Path) -> Optional[Dict[str, Any]]:
    results_path = run_dir / "results.csv"
    if not results_path.is_file():
        return None

    args: Dict[str, Any] = {}
    args_path = run_dir / "args.yaml"
    if args_path.is_file():
        try:
            args = parse_simple_yaml(args_path)
        except Exception as exc:
            print(f"[WARN] Failed reading {args_path}: {exc}")

    try:
        df = pd.read_csv(results_path)
        df.columns = [c.strip() for c in df.columns]
    except Exception as exc:
        print(f"[WARN] Failed reading {results_path}: {exc}")
        return None

    if df.empty:
        return None

    col_epoch = find_first_column(df, ["epoch"])
    col_p = find_first_column(df, ["metrics/precision(b)", "metrics/precision"])
    col_r = find_first_column(df, ["metrics/recall(b)", "metrics/recall"])
    col_map50 = find_first_column(df, ["metrics/map50(b)", "metrics/map50"])
    col_map95 = find_first_column(df, ["metrics/map50-95(b)", "metrics/map50-95"])
    col_vbox = find_first_column(df, ["val/box_loss"])
    col_vcls = find_first_column(df, ["val/cls_loss"])

    # Best epoch by metrics/mAP50-95(B) (fallback to Ultralytics fitness or mAP50)
    if col_map95:
        best_idx = df[col_map95].idxmax()
    elif col_map50:
        best_idx = df[col_map50].idxmax()
    else:
        best_idx = df.index[-1]

    best_row = df.loc[best_idx]

    epochs_val = args.get("epochs")
    if epochs_val is None:
        epochs_val = int(df[col_epoch].max()) if col_epoch else len(df)

    imgsz_val = args.get("imgsz")

    return {
        "Model_Family": model_family,
        "Run_Name": run_dir.name,
        "Epochs": fmt_int(epochs_val),
        "ImgSz": fmt_int(imgsz_val),
        "Precision": fmt_metric(best_row[col_p] if col_p else None, 4),
        "Recall": fmt_metric(best_row[col_r] if col_r else None, 4),
        "mAP50": fmt_metric(best_row[col_map50] if col_map50 else None, 4),
        "mAP50_95": fmt_metric(best_row[col_map95] if col_map95 else None, 4),
        "Val_Box_Loss": fmt_metric(best_row[col_vbox] if col_vbox else None, 4),
        "Val_Cls_Loss": fmt_metric(best_row[col_vcls] if col_vcls else None, 4),
    }


def scan_yolo_experiments() -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []
    if YOLO_DIR.is_dir():
        for family_dir in sorted(YOLO_DIR.iterdir()):
            if not family_dir.is_dir() or family_dir.name.startswith("."):
                continue
            # Support 1-level layout: experiments/yolo/<ModelFamily>/results.csv
            if (family_dir / "results.csv").is_file():
                record = parse_yolo_run(family_dir.name, family_dir)
                if record is not None:
                    args_path = family_dir / "args.yaml"
                    if args_path.is_file():
                        args = parse_simple_yaml(args_path)
                        if args.get("name"):
                            record["Run_Name"] = str(args["name"])
                    rows.append(record)
            # Support 2-level layout: experiments/yolo/<ModelFamily>/<RunName>/results.csv
            for run_dir in sorted(family_dir.iterdir()):
                if not run_dir.is_dir() or run_dir.name.startswith(".") or run_dir.name == "weights":
                    continue
                record = parse_yolo_run(family_dir.name, run_dir)
                if record is not None:
                    rows.append(record)

    df = pd.DataFrame(rows, columns=YOLO_COLUMNS)
    if not df.empty:
        sort_key = pd.to_numeric(df["mAP50_95"], errors="coerce").fillna(-1.0)
        df = df.assign(_sort=sort_key).sort_values("_sort", ascending=False).drop(columns=["_sort"])
        df = df.reset_index(drop=True)
    return df


# ---------------------------------------------------------------------------
# Plotting
# ---------------------------------------------------------------------------
def configure_plot_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "axes.edgecolor": "#CCCCCC",
            "axes.linewidth": 0.8,
            "grid.color": "#E5E7EB",
            "grid.linestyle": "--",
            "grid.linewidth": 0.7,
        }
    )


def plot_cnn_comparison(df: pd.DataFrame, out_path: Path) -> None:
    if df.empty:
        print("[INFO] No CNN experiments found; skipping CNN comparison plot.")
        return

    plot_df = df.copy()
    plot_df["Val_Macro_F1_num"] = pd.to_numeric(plot_df["Val_Macro_F1"], errors="coerce") * 100.0
    plot_df["Val_DN8_F1_num"] = pd.to_numeric(plot_df["Val_DN8_F1"], errors="coerce") * 100.0
    plot_df = plot_df.dropna(subset=["Val_Macro_F1_num", "Val_DN8_F1_num"], how="all")

    if plot_df.empty:
        print("[INFO] No numeric CNN validation F1 metrics available; skipping plot.")
        return

    def _short_label(family: str, exp_name: str) -> str:
        # Wrap long experiment names neatly onto 2 lines to prevent x-tick overlap
        parts = exp_name.split("_")
        if len(parts) >= 3:
            line1 = "_".join(parts[:2])
            line2 = "_".join(parts[2:])
            return f"{family}\n{line1}\n{line2}"
        return f"{family}\n{exp_name}"

    labels = [_short_label(r.Model_Family, r.Exp_Name) for r in plot_df.itertuples()]
    x = np.arange(len(labels))
    width = 0.34

    fig_w = max(10.0, 2.5 * len(labels))
    fig, ax = plt.subplots(figsize=(fig_w, 5.8), dpi=300)

    bars1 = ax.bar(
        x - width / 2,
        plot_df["Val_Macro_F1_num"].fillna(0.0),
        width,
        label="Val Macro F1 (43 classes)",
        color=COLOR_PRIMARY,
        edgecolor="white",
        linewidth=0.8,
        zorder=3,
    )
    bars2 = ax.bar(
        x + width / 2,
        plot_df["Val_DN8_F1_num"].fillna(0.0),
        width,
        label="Val DN8 F1 (8 Da Nang specialties)",
        color=COLOR_ACCENT,
        edgecolor="white",
        linewidth=0.8,
        zorder=3,
    )

    valid_vals = pd.concat([plot_df["Val_Macro_F1_num"], plot_df["Val_DN8_F1_num"]]).dropna()
    y_min = max(0.0, math.floor((valid_vals.min() - 6.0) / 5.0) * 5.0)
    y_max = min(100.0, math.ceil((valid_vals.max() + 4.0) / 5.0) * 5.0)
    if y_max <= y_min:
        y_min, y_max = 0.0, 100.0

    ax.set_ylim(y_min, y_max)
    ax.set_ylabel("F1-Score (%)", fontsize=11, fontweight="bold", color="#1F2937")
    ax.set_title(
        "CNN Leaderboard Comparison: Val Macro F1 vs. Val DN8 F1",
        fontsize=13,
        fontweight="bold",
        color=COLOR_PRIMARY,
        pad=14,
    )
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9.5, color="#1F2937")
    ax.yaxis.grid(True, zorder=0)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=True, facecolor="white", edgecolor="#E5E7EB", fontsize=9.5, loc="upper right")

    for bars, raw_series in ((bars1, plot_df["Val_Macro_F1_num"]), (bars2, plot_df["Val_DN8_F1_num"])):
        for bar, val in zip(bars, raw_series):
            if pd.notna(val):
                ax.annotate(
                    f"{val:.2f}%",
                    xy=(bar.get_x() + bar.get_width() / 2, bar.get_height()),
                    xytext=(0, 4),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=9,
                    fontweight="bold",
                    color="#1F2937",
                )

    fig.tight_layout()
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def plot_yolo_comparison(df: pd.DataFrame, out_path: Path) -> None:
    if df.empty:
        print("[INFO] No YOLO experiments found; skipping YOLO comparison plot.")
        return

    metrics = [
        ("mAP50", "mAP@0.5", COLOR_PRIMARY),
        ("mAP50_95", "mAP@0.5:0.95", COLOR_ACCENT),
        ("Precision", "Precision", COLOR_SECONDARY),
        ("Recall", "Recall", COLOR_FOURTH),
    ]

    plot_df = df.copy()
    for col, _, _ in metrics:
        plot_df[col] = pd.to_numeric(plot_df[col], errors="coerce") * 100.0

    labels = [f"{r.Model_Family}\n{r.Run_Name}" for r in plot_df.itertuples()]
    x = np.arange(len(labels))
    n_metrics = len(metrics)
    width = 0.18

    fig_w = max(8.0, 2.8 * len(labels))
    fig, ax = plt.subplots(figsize=(fig_w, 5.5), dpi=300)

    offsets = (np.arange(n_metrics) - (n_metrics - 1) / 2.0) * width
    for offset, (col, label, color) in zip(offsets, metrics):
        vals = plot_df[col].fillna(0.0)
        bars = ax.bar(
            x + offset,
            vals,
            width,
            label=label,
            color=color,
            edgecolor="white",
            linewidth=0.8,
            zorder=3,
        )
        for bar, raw_val in zip(bars, plot_df[col]):
            if pd.notna(raw_val):
                ax.annotate(
                    f"{raw_val:.2f}%",
                    xy=(bar.get_x() + bar.get_width() / 2, bar.get_height()),
                    xytext=(0, 4),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=8.5,
                    fontweight="bold",
                    color="#1F2937",
                )

    ax.set_ylim(0, 105)
    ax.set_ylabel("Score (%)", fontsize=11, fontweight="bold", color="#1F2937")
    ax.set_title(
        "YOLO Leaderboard Comparison: mAP@0.5, mAP@0.5:0.95, Precision & Recall",
        fontsize=12.5,
        fontweight="bold",
        color=COLOR_PRIMARY,
        pad=14,
    )
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9.5, color="#1F2937")
    ax.yaxis.grid(True, zorder=0)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(
        frameon=True,
        facecolor="white",
        edgecolor="#E5E7EB",
        fontsize=9.5,
        ncol=4,
        loc="upper center",
        bbox_to_anchor=(0.5, 1.02),
    )

    fig.tight_layout()
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    PLOTS_DIR.mkdir(parents=True, exist_ok=True)
    configure_plot_style()

    cnn_df = scan_cnn_experiments()
    yolo_df = scan_yolo_experiments()

    cnn_csv_path = REPORTS_DIR / "leaderboard_cnn.csv"
    yolo_csv_path = REPORTS_DIR / "leaderboard_yolo.csv"

    cnn_df.to_csv(cnn_csv_path, index=False)
    yolo_df.to_csv(yolo_csv_path, index=False)

    cnn_plot_path = PLOTS_DIR / "cnn_leaderboard_comparison.png"
    yolo_plot_path = PLOTS_DIR / "yolo_leaderboard_comparison.png"

    plot_cnn_comparison(cnn_df, cnn_plot_path)
    plot_yolo_comparison(yolo_df, yolo_plot_path)

    print("=== CNN LEADERBOARD ===")
    if cnn_df.empty:
        print("(No valid CNN experiments found)")
    else:
        print(cnn_df.to_string(index=False))

    print("\n=== YOLO LEADERBOARD ===")
    if yolo_df.empty:
        print("(No valid YOLO experiments found)")
    else:
        print(yolo_df.to_string(index=False))

    print(f"\nSaved CNN CSV   : {cnn_csv_path}")
    print(f"Saved YOLO CSV  : {yolo_csv_path}")
    if cnn_plot_path.is_file():
        print(f"Saved CNN Plot  : {cnn_plot_path}")
    if yolo_plot_path.is_file():
        print(f"Saved YOLO Plot : {yolo_plot_path}")


if __name__ == "__main__":
    main()
