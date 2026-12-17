"""Build a compact pincode-to-centroid JSON index for client-side Near Me & nearby filtering.

Uses GeoNames India postal data (CC BY 4.0): https://download.geonames.org/export/zip/IN.zip
"""

from __future__ import annotations

import argparse
import io
import json
import statistics
import urllib.request
import zipfile
from collections import defaultdict
from pathlib import Path

GEONAMES_IN_ZIP_URL = "https://download.geonames.org/export/zip/IN.zip"


def parse_geonames_lines(lines: io.TextIOBase | list[str]) -> tuple[dict[str, list[tuple[float, float]]], dict[str, list[tuple[float, float]]], dict[str, list[tuple[float, float]]], dict[str, list[tuple[float, float]]]]:
    """Group valid (lat, lon) points by 6-digit pincode and 5/4/3-digit fallback prefixes."""
    exact: dict[str, list[tuple[float, float]]] = defaultdict(list)
    p5: dict[str, list[tuple[float, float]]] = defaultdict(list)
    p4: dict[str, list[tuple[float, float]]] = defaultdict(list)
    p3: dict[str, list[tuple[float, float]]] = defaultdict(list)

    for raw in lines:
        parts = raw.rstrip("\r\n").split("\t")
        if len(parts) < 11:
            continue
        pin = parts[1].strip()
        if len(pin) != 6 or not pin.isdigit():
            continue
        try:
            lat = float(parts[9])
            lon = float(parts[10])
        except ValueError:
            continue
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            continue
        pt = (lat, lon)
        exact[pin].append(pt)
        p5[pin[:5]].append(pt)
        p4[pin[:4]].append(pt)
        p3[pin[:3]].append(pt)

    return exact, p5, p4, p3


def median_point(points: list[tuple[float, float]]) -> list[float]:
    """Return rounded [lat, lon] median centroid (~11m precision at 4 decimals)."""
    lat = round(statistics.median(p[0] for p in points), 4)
    lon = round(statistics.median(p[1] for p in points), 4)
    return [lat, lon]


def build_pincode_coords(directory_json: Path, geonames_path: Path | None, output_json: Path) -> dict[str, int]:
    """Build compact pincodes.json covering all resolvable pincodes in directory.json."""
    dir_data = json.loads(directory_json.read_text(encoding="utf-8"))
    dir_pins = sorted({str(r[6]).strip() for r in dir_data.get("rows", []) if r[6]})

    if geonames_path is None:
        raw_bytes = urllib.request.urlopen(GEONAMES_IN_ZIP_URL, timeout=30).read()
        zf = zipfile.ZipFile(io.BytesIO(raw_bytes))
        lines = zf.read("IN.txt").decode("utf-8", errors="replace").splitlines()
    elif geonames_path.suffix.lower() == ".zip":
        zf = zipfile.ZipFile(geonames_path)
        lines = zf.read("IN.txt").decode("utf-8", errors="replace").splitlines()
    else:
        lines = geonames_path.read_text(encoding="utf-8", errors="replace").splitlines()

    exact, p5, p4, p3 = parse_geonames_lines(lines)

    pins: dict[str, list[float]] = {}
    stats = {"total_dir_pins": len(dir_pins), "exact": 0, "prefix_fallback": 0, "unresolved": 0}

    for pin in dir_pins:
        if pin in exact:
            pins[pin] = median_point(exact[pin])
            stats["exact"] += 1
        elif pin[:5] in p5:
            pins[pin] = median_point(p5[pin[:5]])
            stats["prefix_fallback"] += 1
        elif pin[:4] in p4:
            pins[pin] = median_point(p4[pin[:4]])
            stats["prefix_fallback"] += 1
        elif pin[:3] in p3:
            pins[pin] = median_point(p3[pin[:3]])
            stats["prefix_fallback"] += 1
        else:
            stats["unresolved"] += 1

    payload = {
        "version": 1,
        "attribution": "GeoNames (CC BY 4.0)",
        "pins": pins,
    }
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Build compact data/pincodes.json centroid index.")
    parser.add_argument("--directory", type=Path, default=Path("data/directory.json"))
    parser.add_argument("--geonames", type=Path, default=None, help="Optional local IN.txt or IN.zip path.")
    parser.add_argument("--output", type=Path, default=Path("data/pincodes.json"))
    args = parser.parse_args()

    stats = build_pincode_coords(args.directory, args.geonames, args.output)
    size_kb = args.output.stat().st_size / 1024
    print(f"Wrote {args.output} ({size_kb:.1f} KB): {stats}")


if __name__ == "__main__":
    main()
