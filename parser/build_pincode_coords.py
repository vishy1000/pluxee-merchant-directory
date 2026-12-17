"""Build a cross-validated pincode-to-centroid JSON index for Near Me & nearby filtering.

Combines:
- GeoNames India postal data (CC BY 4.0): https://download.geonames.org/export/zip/IN.zip
- India Post directory coordinates (MIT): https://github.com/dropdevrahul/pincodes-india
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import statistics
import urllib.request
import zipfile
from collections import defaultdict
from pathlib import Path

GEONAMES_IN_ZIP_URL = "https://download.geonames.org/export/zip/IN.zip"
INDIAPOST_CSV_URL = "https://raw.githubusercontent.com/dropdevrahul/pincodes-india/main/pincode.csv"


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Return great-circle distance in kilometers between two (lat, lon) points."""
    to_rad = math.pi / 180.0
    d_lat = (b[0] - a[0]) * to_rad
    d_lon = (b[1] - a[1]) * to_rad
    h = math.sin(d_lat / 2.0) ** 2 + (
        math.cos(a[0] * to_rad) * math.cos(b[0] * to_rad) * math.sin(d_lon / 2.0) ** 2
    )
    return 6371.0 * 2.0 * math.atan2(math.sqrt(h), math.sqrt(1.0 - h))


def parse_geonames_lines(
    lines: io.TextIOBase | list[str],
) -> tuple[dict[str, list[tuple[float, float]]], dict[str, list[tuple[float, float]]]]:
    """Split GeoNames points into clean high-accuracy coords and low-accuracy/duplicated fallbacks."""
    raw_rows: list[tuple[str, float, float, int]] = []
    coord_pins: dict[tuple[float, float], set[str]] = defaultdict(set)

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
        if not (6.0 <= lat <= 38.0 and 68.0 <= lon <= 98.0):
            continue
        acc = int(parts[11].strip()) if len(parts) > 11 and parts[11].strip().isdigit() else 0
        raw_rows.append((pin, lat, lon, acc))
        coord_pins[(round(lat, 4), round(lon, 4))].add(pin)

    # GeoNames assigns shared district/taluk centroids to dozens of unrelated pincodes
    shared_fallback_coords = {coord for coord, pins in coord_pins.items() if len(pins) >= 3}

    gn_clean: dict[str, list[tuple[float, float]]] = defaultdict(list)
    gn_fallback: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for pin, lat, lon, acc in raw_rows:
        is_shared = (round(lat, 4), round(lon, 4)) in shared_fallback_coords
        if acc >= 3 and not is_shared:
            gn_clean[pin].append((lat, lon))
        elif not is_shared:
            gn_fallback[pin].append((lat, lon))

    return gn_clean, gn_fallback


def parse_indiapost_csv(lines: io.TextIOBase | list[str]) -> dict[str, list[tuple[float, float]]]:
    """Parse India Post office coordinates grouped by 6-digit pincode."""
    ip_points: dict[str, list[tuple[float, float]]] = defaultdict(list)
    reader = csv.DictReader(lines)
    for row in reader:
        pin = (row.get("Pincode") or row.get("pincode") or "").strip()
        lat_s = (row.get("Latitude") or row.get("latitude") or "").strip()
        lon_s = (row.get("Longitude") or row.get("longitude") or "").strip()
        if len(pin) != 6 or not pin.isdigit():
            continue
        try:
            lat = float(lat_s)
            lon = float(lon_s)
        except ValueError:
            continue
        if 6.0 <= lat <= 38.0 and 68.0 <= lon <= 98.0:
            ip_points[pin].append((lat, lon))
    return ip_points


def median_point(points: list[tuple[float, float]]) -> list[float]:
    """Return rounded [lat, lon] median centroid (~11m precision at 4 decimals)."""
    lat = round(statistics.median(p[0] for p in points), 4)
    lon = round(statistics.median(p[1] for p in points), 4)
    return [lat, lon]


def resolve_ip_cluster(
    points: list[tuple[float, float]],
    ref: tuple[float, float] | None,
) -> list[tuple[float, float]]:
    """When a pincode's India Post rows split >10 km apart, keep points near the regional center."""
    if len(points) <= 1 or ref is None:
        return points
    med = (statistics.median(p[0] for p in points), statistics.median(p[1] for p in points))
    if max(haversine_km(p, med) for p in points) <= 8.0:
        return points
    nearest = min(points, key=lambda p: haversine_km(p, ref))
    cluster = [p for p in points if haversine_km(p, nearest) <= 8.0]
    return cluster or [nearest]


def build_pincode_coords(
    directory_json: Path,
    geonames_path: Path | None,
    output_json: Path,
    indiapost_path: Path | None = None,
) -> dict[str, int]:
    """Build cross-validated pincodes.json covering directory.json pincodes."""
    dir_data = json.loads(directory_json.read_text(encoding="utf-8"))
    dir_pins = sorted({str(r[6]).strip() for r in dir_data.get("rows", []) if r[6]})

    if geonames_path is None:
        raw_bytes = urllib.request.urlopen(GEONAMES_IN_ZIP_URL, timeout=30).read()
        zf = zipfile.ZipFile(io.BytesIO(raw_bytes))
        gn_lines = zf.read("IN.txt").decode("utf-8", errors="replace").splitlines()
    elif geonames_path.suffix.lower() == ".zip":
        zf = zipfile.ZipFile(geonames_path)
        gn_lines = zf.read("IN.txt").decode("utf-8", errors="replace").splitlines()
    else:
        gn_lines = geonames_path.read_text(encoding="utf-8", errors="replace").splitlines()

    gn_clean, gn_fallback = parse_geonames_lines(gn_lines)

    ip_points: dict[str, list[tuple[float, float]]] = {}
    if indiapost_path is not None and indiapost_path.exists():
        ip_points = parse_indiapost_csv(indiapost_path.read_text(encoding="utf-8", errors="replace").splitlines())

    # Build regional median centers & MAD spreads from combined clean points
    p3_pts: dict[str, list[tuple[float, float]]] = defaultdict(list)
    p4_pts: dict[str, list[tuple[float, float]]] = defaultdict(list)
    p5_pts: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for src in (gn_clean, ip_points):
        for pin, pts in src.items():
            p3_pts[pin[:3]].extend(pts)
            p4_pts[pin[:4]].extend(pts)
            p5_pts[pin[:5]].extend(pts)

    p3_med = {
        k: (statistics.median(p[0] for p in v), statistics.median(p[1] for p in v))
        for k, v in p3_pts.items()
    }
    p4_med = {
        k: (statistics.median(p[0] for p in v), statistics.median(p[1] for p in v))
        for k, v in p4_pts.items()
        if len(v) >= 5
    }
    p4_mad = {k: statistics.median(haversine_km(pt, p4_med[k]) for pt in p4_pts[k]) for k in p4_med}
    p3_mad = {k: statistics.median(haversine_km(pt, p3_med[k]) for pt in p3_pts[k]) for k in p3_med}

    pins: dict[str, list[float]] = {}
    stats = {"total_dir_pins": len(dir_pins), "exact": 0, "prefix_fallback": 0, "unresolved": 0}

    for pin in dir_pins:
        if pin[:4] in p4_med:
            ref: tuple[float, float] | None = p4_med[pin[:4]]
            limit = max(12.0, 2.2 * p4_mad[pin[:4]])
        elif pin[:3] in p3_med:
            ref = p3_med[pin[:3]]
            limit = max(25.0, 2.5 * p3_mad[pin[:3]])
        else:
            ref = None
            limit = 999.0

        g_pts = [pt for pt in gn_clean.get(pin, []) if ref is None or haversine_km(pt, ref) <= limit]
        i_pts = [pt for pt in ip_points.get(pin, []) if ref is None or haversine_km(pt, ref) <= limit]
        i_pts = resolve_ip_cluster(i_pts, ref)

        if g_pts and i_pts:
            gm = (statistics.median(p[0] for p in g_pts), statistics.median(p[1] for p in g_pts))
            im = (statistics.median(p[0] for p in i_pts), statistics.median(p[1] for p in i_pts))
            pins[pin] = median_point(g_pts + i_pts if haversine_km(gm, im) <= 5.0 else g_pts)
            stats["exact"] += 1
        elif g_pts:
            pins[pin] = median_point(g_pts)
            stats["exact"] += 1
        elif i_pts:
            pins[pin] = median_point(i_pts)
            stats["exact"] += 1
        else:
            fb_pts = [pt for pt in gn_fallback.get(pin, []) if ref is None or haversine_km(pt, ref) <= limit]
            if fb_pts:
                pins[pin] = median_point(fb_pts)
                stats["exact"] += 1
                continue

            fallback_pt = None
            for p_len, p_map in ((5, p5_pts), (4, p4_pts), (3, p3_pts)):
                cand = p_map.get(pin[:p_len], [])
                filtered = [pt for pt in cand if ref is None or haversine_km(pt, ref) <= limit * 1.5]
                if filtered:
                    fallback_pt = median_point(filtered)
                    break
            if fallback_pt is not None:
                pins[pin] = fallback_pt
                stats["prefix_fallback"] += 1
            else:
                stats["unresolved"] += 1

    payload = {
        "version": 1,
        "attribution": "GeoNames (CC BY 4.0) & India Post",
        "pins": pins,
    }
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Build compact data/pincodes.json centroid index.")
    parser.add_argument("--directory", type=Path, default=Path("data/directory.json"))
    parser.add_argument("--geonames", type=Path, default=None, help="Optional local IN.txt or IN.zip path.")
    parser.add_argument("--indiapost", type=Path, default=None, help="Optional local India Post pincode.csv path.")
    parser.add_argument("--output", type=Path, default=Path("data/pincodes.json"))
    args = parser.parse_args()

    stats = build_pincode_coords(args.directory, args.geonames, args.output, args.indiapost)
    size_kb = args.output.stat().st_size / 1024
    print(f"Wrote {args.output} ({size_kb:.1f} KB): {stats}")


if __name__ == "__main__":
    main()
