#!/usr/bin/env python3
"""Download the nine canonical Olist CSVs into data/raw.

Source: Hugging Face mirror `bulutttt/olist-raw-data` of the public Kaggle
dataset `olistbr/brazilian-ecommerce`. The files are byte-for-byte the
canonical Olist release (same sizes as Kaggle and other mirrors).

Run from the project root:
    python scripts/download_data.py
"""

from __future__ import annotations

import hashlib
import sys
import urllib.request
from pathlib import Path

BASE_URL = "https://huggingface.co/datasets/bulutttt/olist-raw-data/resolve/main"
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"

# name -> (expected bytes, sha256). All nine files are content-verified.
FILES: dict[str, tuple[int, str | None]] = {
    "olist_customers_dataset.csv": (
        9_033_957,
        "983a422239e1712ded753b3bf9ecf47dc73f144d306029dcfa99e70a226883d2",
    ),
    "olist_geolocation_dataset.csv": (
        61_273_883,
        "b514f6fc991b9566aeba02aa5d67e2c3630f034b60a0e05aa0d082a3b66d88d6",
    ),
    "olist_order_items_dataset.csv": (
        15_438_671,
        "0bc4d068c4fe38cbb01bd90e8746e3c613fe7b4baef75fab7b0e329701c3e279",
    ),
    "olist_order_payments_dataset.csv": (
        5_777_138,
        "4f713964f2815dbbaa40b9488268c55aac3627bfce5aa96cf58d1f3616de3cc0",
    ),
    "olist_order_reviews_dataset.csv": (
        14_451_670,
        "012b61c7593e34f51fa614efdf802b9c7056ce6aae5307ddb93236e7cfc797d7",
    ),
    "olist_orders_dataset.csv": (
        17_654_914,
        "8df58ef3d2d7e9944010f7beecd9b75367f5588ec6e3c91cec19ae3345ef9ecf",
    ),
    "olist_products_dataset.csv": (
        2_379_446,
        "3e6569628a17fbc75fd206ee357b59e20364b9afa90f5b6cd5b4d624c58aa9cc",
    ),
    "olist_sellers_dataset.csv": (
        174_703,
        "1f643d2b950373b85735e7794b20986f528d7a000432e7c6f9bcbb44d0846a0e",
    ),
    "product_category_name_translation.csv": (
        2_613,
        "a81f0d1f27b27e7293f761bc79e3ce8f348ee39c4b3ed3e49bde38f478586278",
    ),
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify(path: Path, expected_size: int, expected_sha: str | None) -> bool:
    if not path.exists() or path.stat().st_size != expected_size:
        return False
    if expected_sha and sha256_file(path) != expected_sha:
        return False
    return True


def download(name: str, expected_size: int, expected_sha: str | None) -> None:
    target = RAW_DIR / name
    if verify(target, expected_size, expected_sha):
        print(f"[skip] {name} ({expected_size:,} bytes already verified)")
        return
    tmp = target.with_suffix(target.suffix + ".part")
    url = f"{BASE_URL}/{name}"
    print(f"[get ] {name} ({expected_size / 1_000_000:.1f} MB)")
    request = urllib.request.Request(url, headers={"User-Agent": "olist-delivery-risk/1.0"})
    with urllib.request.urlopen(request, timeout=120) as response, tmp.open("wb") as out:
        while chunk := response.read(1024 * 1024):
            out.write(chunk)
    if not verify(tmp, expected_size, expected_sha):
        actual = tmp.stat().st_size if tmp.exists() else 0
        raise RuntimeError(
            f"Verification failed for {name}: got {actual:,} bytes, expected {expected_size:,}"
        )
    tmp.replace(target)


def main() -> int:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for name, (size, sha) in FILES.items():
        download(name, size, sha)
    print("\nSHA-256 manifest:")
    for name in FILES:
        path = RAW_DIR / name
        print(f"{sha256_file(path)}  {name}")
    print(f"\nAll {len(FILES)} files present in {RAW_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
