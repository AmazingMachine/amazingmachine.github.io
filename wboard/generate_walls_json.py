#!/usr/bin/env python3
"""Scan wboard/ assets (singles, collections, gifs, thumbs) and generate walls.json.

Uses Python standard library only for scanning and JSON generation.
When Pillow is installed, automatically generates 400px-wide static .webp thumbnails
under thumbs/ for any missing or stale assets (skip with --no-thumbs).
Preserves existing `no` numbers from walls.json when present and appends new items.
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    from PIL import Image

    HAS_PILLOW = True
except ImportError:
    HAS_PILLOW = False

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
COLLECTION_EXTS = IMAGE_EXTS | {".gif"}
THUMB_EXTS = (".webp", ".jpg", ".jpeg", ".png")
THUMB_WIDTH = 400
THUMB_WEBP_QUALITY = 82
MAX_ANIM_BYTES = 5 * 1024 * 1024
MAX_ANIM_WIDTH = 720


def read_image_size(path: Path) -> Optional[Tuple[int, int]]:
    """Read (width, height) from PNG, GIF, WebP, or JPEG headers."""
    try:
        with path.open("rb") as f:
            head = f.read(32)
            if len(head) < 10:
                return None

            # PNG
            if head[:8] == b"\x89PNG\r\n\x1a\n" and len(head) >= 24:
                w, h = struct.unpack(">II", head[16:24])
                return (w, h) if w > 0 and h > 0 else None

            # GIF
            if head[:6] in (b"GIF87a", b"GIF89a"):
                w, h = struct.unpack("<HH", head[6:10])
                return (w, h) if w > 0 and h > 0 else None

            # WebP
            if head[:4] == b"RIFF" and head[8:12] == b"WEBP" and len(head) >= 30:
                chunk = head[12:16]
                if chunk == b"VP8 ":
                    w, h = struct.unpack("<HH", head[26:30])
                    return (w & 0x3FFF, h & 0x3FFF)
                if chunk == b"VP8L":
                    b0, b1, b2, b3 = head[21:25]
                    bits = b0 | (b1 << 8) | (b2 << 16) | (b3 << 24)
                    return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
                if chunk == b"VP8X":
                    w = 1 + int.from_bytes(head[24:27], "little")
                    h = 1 + int.from_bytes(head[27:30], "little")
                    return (w, h)

            # JPEG
            if head[:2] == b"\xff\xd8":
                f.seek(2)
                while True:
                    byte = f.read(1)
                    if not byte:
                        return None
                    if byte != b"\xff":
                        continue
                    marker = f.read(1)
                    while marker == b"\xff":
                        marker = f.read(1)
                    if not marker:
                        return None
                    m = marker[0]
                    if m in (0xD8, 0xD9, 0x01) or (0xD0 <= m <= 0xD7):
                        continue
                    seg_len_bytes = f.read(2)
                    if len(seg_len_bytes) < 2:
                        return None
                    seg_len = struct.unpack(">H", seg_len_bytes)[0]
                    if seg_len < 2:
                        return None
                    if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                        sof = f.read(5)
                        if len(sof) < 5:
                            return None
                        h, w = struct.unpack(">HH", sof[1:5])
                        return (w, h) if w > 0 and h > 0 else None
                    f.seek(seg_len - 2, 1)
    except OSError:
        return None
    return None


def is_animated_webp(path: Path) -> bool:
    """Return True if path is an animated WebP (VP8X animation bit or ANIM chunk)."""
    if path.suffix.lower() != ".webp":
        return False
    try:
        with path.open("rb") as f:
            head = f.read(128)
        if len(head) >= 21 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
            if head[12:16] == b"VP8X" and (head[20] & 0x02):
                return True
            if b"ANIM" in head:
                return True
    except OSError:
        return False
    return False


def find_thumbnail_path(root: Path, rel_asset_path: Path) -> Optional[Path]:
    """Look up matching static thumbnail Path under thumbs/ mirroring rel_asset_path."""
    thumbs_dir = root / "thumbs" / rel_asset_path.parent
    stem = rel_asset_path.stem
    for ext in THUMB_EXTS:
        candidate = thumbs_dir / f"{stem}{ext}"
        if candidate.is_file():
            return candidate
    return None


def find_thumbnail(root: Path, rel_asset_path: Path) -> Optional[str]:
    """Look up matching static thumbnail POSIX path under thumbs/."""
    p = find_thumbnail_path(root, rel_asset_path)
    return p.relative_to(root).as_posix() if p else None


def ensure_thumbnail(
    root: Path,
    src_path: Path,
    rel_asset_path: Path,
    generate_thumbs: bool,
    warnings: List[str],
) -> Tuple[Optional[str], bool]:
    """Return (thumbnail_rel_posix, was_generated)."""
    existing = find_thumbnail_path(root, rel_asset_path)
    if existing is not None:
        try:
            if not generate_thumbs or existing.stat().st_mtime >= src_path.stat().st_mtime:
                return existing.relative_to(root).as_posix(), False
        except OSError:
            return existing.relative_to(root).as_posix(), False

    if not generate_thumbs:
        return (existing.relative_to(root).as_posix() if existing else None), False

    if not HAS_PILLOW:
        return (existing.relative_to(root).as_posix() if existing else None), False

    out_path = root / "thumbs" / rel_asset_path.parent / f"{rel_asset_path.stem}.webp"
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(src_path) as im:
            if getattr(im, "is_animated", False):
                im.seek(0)
            has_alpha = im.mode in ("RGBA", "LA") or (
                im.mode == "P" and "transparency" in im.info
            )
            frame = im.convert("RGBA" if has_alpha else "RGB")
            w, h = frame.size
            if w > THUMB_WIDTH:
                new_h = max(1, round(h * THUMB_WIDTH / w))
                resample = getattr(Image, "Resampling", Image).LANCZOS
                frame = frame.resize((THUMB_WIDTH, new_h), resample)
            frame.save(out_path, format="WEBP", quality=THUMB_WEBP_QUALITY, method=6)
        return out_path.relative_to(root).as_posix(), True
    except Exception as exc:
        warnings.append(f"Failed to generate thumbnail for {rel_asset_path.as_posix()}: {exc}")
        return (existing.relative_to(root).as_posix() if existing else None), False


def load_existing_numbers(walls_json: Path) -> Tuple[Dict[str, int], Dict[Tuple[str, ...], int], int]:
    """Return (single_url_to_no, collection_urls_to_no, max_no) from existing walls.json."""
    single_map: Dict[str, int] = {}
    collection_map: Dict[Tuple[str, ...], int] = {}
    max_no = 0
    if not walls_json.is_file():
        return single_map, collection_map, max_no

    try:
        data = json.loads(walls_json.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return single_map, collection_map, max_no

    if not isinstance(data, list):
        return single_map, collection_map, max_no

    for idx, item in enumerate(data, start=1):
        if not isinstance(item, dict):
            continue
        no = item.get("no", idx)
        if not isinstance(no, int) or no <= 0:
            no = idx
        max_no = max(max_no, no)
        if isinstance(item.get("images"), list):
            urls = tuple(
                img.get("url", "") if isinstance(img, dict) else str(img)
                for img in item["images"]
            )
            if urls:
                collection_map[urls] = no
        elif isinstance(item.get("url"), str):
            single_map[item["url"]] = no

    return single_map, collection_map, max_no


def build_entries(root: Path, generate_thumbs: bool = True) -> Tuple[List[dict], List[str], int]:
    walls_json = root / "walls.json"
    single_map, collection_map, max_no = load_existing_numbers(walls_json)

    candidates: List[Tuple[int, dict]] = []
    warnings: List[str] = []
    generated_count = 0
    next_no = max_no + 1

    def assign_single_no(url: str) -> int:
        nonlocal next_no
        if url in single_map:
            return single_map[url]
        val = next_no
        next_no += 1
        return val

    def assign_collection_no(urls: Tuple[str, ...]) -> int:
        nonlocal next_no
        if urls in collection_map:
            return collection_map[urls]
        val = next_no
        next_no += 1
        return val

    # 1. Singles
    singles_dir = root / "singles"
    if singles_dir.is_dir():
        for file_path in sorted(singles_dir.iterdir()):
            if not file_path.is_file() or file_path.suffix.lower() not in IMAGE_EXTS:
                continue
            rel = file_path.relative_to(root)
            url = rel.as_posix()
            entry: dict = {"no": assign_single_no(url), "url": url}
            thumb, gen = ensure_thumbnail(root, file_path, rel, generate_thumbs, warnings)
            if gen:
                generated_count += 1
            if thumb:
                entry["thumbnail"] = thumb
            else:
                warnings.append(f"Missing thumbnail for single: {url}")
            size = read_image_size(file_path)
            if size:
                entry["width"], entry["height"] = size
            if is_animated_webp(file_path):
                entry["animated"] = True
                check_animated(file_path, url, warnings, size)
            candidates.append((entry["no"], entry))

    # 2. Collections
    collections_dir = root / "collections"
    if collections_dir.is_dir():
        for sub_dir in sorted(collections_dir.iterdir()):
            if not sub_dir.is_dir():
                continue
            files = [
                p for p in sorted(sub_dir.iterdir())
                if p.is_file() and p.suffix.lower() in COLLECTION_EXTS
            ]
            if len(files) < 2:
                if files:
                    warnings.append(
                        f"Skipped collection '{sub_dir.name}': needs at least 2 images (found {len(files)})."
                    )
                continue

            images_list: List[dict] = []
            urls_key: List[str] = []
            cover_thumb: Optional[str] = None
            cover_size: Optional[Tuple[int, int]] = None

            for idx, img_path in enumerate(files):
                rel = img_path.relative_to(root)
                url = rel.as_posix()
                urls_key.append(url)
                item_obj: dict = {"url": url}
                thumb, gen = ensure_thumbnail(root, img_path, rel, generate_thumbs, warnings)
                if gen:
                    generated_count += 1
                if thumb:
                    item_obj["thumbnail"] = thumb
                    if idx == 0:
                        cover_thumb = thumb
                else:
                    warnings.append(f"Missing thumbnail for collection item: {url}")

                img_size = read_image_size(img_path)
                if img_path.suffix.lower() == ".gif":
                    check_animated(img_path, url, warnings, img_size)
                elif is_animated_webp(img_path):
                    item_obj["animated"] = True
                    check_animated(img_path, url, warnings, img_size)

                if idx == 0:
                    cover_size = img_size
                images_list.append(item_obj)

            no = assign_collection_no(tuple(urls_key))
            entry = {"no": no}
            if cover_thumb:
                entry["thumbnail"] = cover_thumb
            if cover_size:
                entry["width"], entry["height"] = cover_size
            entry["images"] = images_list
            candidates.append((no, entry))

    # 3. Animated assets (GIF and animated WebP)
    gifs_dir = root / "gifs"
    if gifs_dir.is_dir():
        for file_path in sorted(gifs_dir.iterdir()):
            if not file_path.is_file():
                continue
            ext = file_path.suffix.lower()
            is_anim_webp = ext == ".webp" and is_animated_webp(file_path)
            if ext != ".gif" and not is_anim_webp:
                continue
            rel = file_path.relative_to(root)
            url = rel.as_posix()
            entry = {"no": assign_single_no(url), "url": url}
            thumb, gen = ensure_thumbnail(root, file_path, rel, generate_thumbs, warnings)
            if gen:
                generated_count += 1
            if thumb:
                entry["thumbnail"] = thumb
            else:
                warnings.append(f"Missing static thumbnail for animated wallpaper (highly recommended): {url}")
            size = read_image_size(file_path)
            if size:
                entry["width"], entry["height"] = size
            if is_anim_webp:
                entry["animated"] = True
            check_animated(file_path, url, warnings, size)
            candidates.append((entry["no"], entry))

    candidates.sort(key=lambda pair: pair[0])
    return [entry for _, entry in candidates], warnings, generated_count


def check_animated(
    path: Path,
    url: str,
    warnings: List[str],
    size: Optional[Tuple[int, int]] = None,
) -> None:
    try:
        file_size = path.stat().st_size
    except OSError:
        file_size = 0
    if file_size > MAX_ANIM_BYTES:
        mb = file_size / (1024 * 1024)
        warnings.append(f"Animated image exceeds 5MB ({mb:.2f} MB): {url}")
    if size is None:
        size = read_image_size(path)
    if size and size[0] > MAX_ANIM_WIDTH:
        warnings.append(f"Animated image width exceeds {MAX_ANIM_WIDTH}px ({size[0]}px): {url}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate wboard/walls.json and thumbnails.")
    parser.add_argument(
        "--no-thumbs",
        action="store_true",
        help="Skip automatic thumbnail generation even if Pillow is installed.",
    )
    args = parser.parse_args()

    root = Path(__file__).resolve().parent
    generate_thumbs = not args.no_thumbs
    entries, warnings, generated_count = build_entries(root, generate_thumbs=generate_thumbs)
    out_path = root / "walls.json"
    out_path.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    collections_count = sum(1 for e in entries if "images" in e)
    gifs_count = sum(
        1 for e in entries
        if isinstance(e.get("url"), str)
        and (e["url"].lower().endswith(".gif") or e.get("animated") is True)
    )
    singles_count = len(entries) - collections_count - gifs_count

    print(
        f"Generated {out_path} with {len(entries)} items "
        f"({singles_count} singles, {collections_count} collections, {gifs_count} animated); "
        f"{generated_count} thumbnail(s) generated."
    )
    if generate_thumbs and not HAS_PILLOW:
        print("Note: Pillow is not installed; skipped automatic thumbnail generation.", file=sys.stderr)
    if warnings:
        print("Warnings:", file=sys.stderr)
        for w in warnings:
            print(f"  - {w}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
