#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Dict, List

import yaml
from ultralytics import YOLO


DEFAULT_CONFIG = {
    "data_root": "dataset_split",
    "model": "yolov8n.pt",
    "epochs": 100,
    "imgsz": 640,
    "batch": 16,
    "workers": 8,
    "device": "0",
    "project": "runs/train",
    "name": "yolov8-baseline",
    "cache": True,
    "exist_ok": False,
    "seed": 42,
    "deterministic": True,
    "extra_train_args": {},
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train YOLOv8 with YAML config + CLI overrides.")
    parser.add_argument("--config", type=Path, default=Path("train_config.yaml"), help="Training config YAML path")
    parser.add_argument("--data-root", type=Path, default=None, help="Split dataset root")
    parser.add_argument("--model", type=str, default=None, help="Model checkpoint, e.g. yolov8n.pt")
    parser.add_argument("--epochs", type=int, default=None, help="Number of training epochs")
    parser.add_argument("--imgsz", type=int, default=None, help="Training image size")
    parser.add_argument("--batch", type=int, default=None, help="Batch size")
    parser.add_argument("--workers", type=int, default=None, help="Dataloader workers")
    parser.add_argument("--device", type=str, default=None, help="cpu or gpu id, e.g. 0")
    parser.add_argument("--project", type=str, default=None, help="Output project directory")
    parser.add_argument("--name", type=str, default=None, help="Run name")
    parser.add_argument("--cache", action="store_true", help="Enable cache (overrides config)")
    parser.add_argument("--no-cache", action="store_true", help="Disable cache (overrides config)")
    parser.add_argument("--exist-ok", action="store_true", help="Allow overwriting run name")
    parser.add_argument("--no-exist-ok", action="store_true", help="Disallow overwriting run name")
    return parser.parse_args()


def load_config(config_path: Path) -> Dict[str, Any]:
    cfg = dict(DEFAULT_CONFIG)
    if config_path.exists():
        loaded = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
        if not isinstance(loaded, dict):
            raise ValueError(f"Config must be a dict YAML file: {config_path}")
        cfg.update(loaded)
    return cfg


def merge_config(cli_args: argparse.Namespace) -> Dict[str, Any]:
    cfg = load_config(cli_args.config)
    for key in ("data_root", "model", "epochs", "imgsz", "batch", "workers", "device", "project", "name"):
        value = getattr(cli_args, key)
        if value is not None:
            cfg[key] = str(value) if isinstance(value, Path) else value

    if cli_args.cache:
        cfg["cache"] = True
    if cli_args.no_cache:
        cfg["cache"] = False
    if cli_args.exist_ok:
        cfg["exist_ok"] = True
    if cli_args.no_exist_ok:
        cfg["exist_ok"] = False
    return cfg


def build_train_kwargs(cfg: Dict[str, Any], data_yaml: Path) -> Dict[str, Any]:
    train_kwargs = {
        "data": str(data_yaml),
        "epochs": cfg["epochs"],
        "imgsz": cfg["imgsz"],
        "batch": cfg["batch"],
        "workers": cfg["workers"],
        "device": cfg["device"],
        "project": cfg["project"],
        "name": cfg["name"],
        "cache": cfg["cache"],
        "exist_ok": cfg["exist_ok"],
        "seed": cfg["seed"],
        "deterministic": cfg["deterministic"],
    }
    extra = cfg.get("extra_train_args", {})
    if extra:
        if not isinstance(extra, dict):
            raise ValueError("extra_train_args must be a dict in YAML config.")
        train_kwargs.update(extra)
    return train_kwargs


def load_class_names(classes_file: Path) -> List[str]:
    if not classes_file.exists():
        raise FileNotFoundError(f"Classes file not found: {classes_file}")
    names = [line.strip() for line in classes_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not names:
        raise ValueError(f"No class names found in: {classes_file}")
    return names


def ensure_data_yaml(data_root: Path) -> Path:
    train_images = data_root / "train" / "images"
    val_images = data_root / "val" / "images"
    test_images = data_root / "test" / "images"
    classes_file = data_root / "classes.txt"

    if not train_images.exists() or not val_images.exists() or not test_images.exists():
        raise FileNotFoundError(f"dataset_split structure is incomplete under: {data_root}")

    names = load_class_names(classes_file)
    yaml_path = data_root / "data.yaml"
    payload = {
        "path": str(data_root.resolve()),
        "train": "train/images",
        "val": "val/images",
        "test": "test/images",
        "names": {idx: name for idx, name in enumerate(names)},
    }
    yaml_path.write_text(yaml.safe_dump(payload, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return yaml_path


def main() -> None:
    args = parse_args()
    cfg = merge_config(args)
    data_root = Path(cfg["data_root"]).resolve()
    data_yaml = ensure_data_yaml(data_root)

    print(f"[INFO] data yaml: {data_yaml}")
    print(
        f"[INFO] model={cfg['model']}, device={cfg['device']}, epochs={cfg['epochs']}, "
        f"batch={cfg['batch']}, imgsz={cfg['imgsz']}, workers={cfg['workers']}"
    )

    model = YOLO(cfg["model"])
    train_kwargs = build_train_kwargs(cfg, data_yaml)
    results = model.train(**train_kwargs)
    print(f"[INFO] training done, results at: {results.save_dir}")


if __name__ == "__main__":
    main()
