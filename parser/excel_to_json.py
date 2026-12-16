"""Standalone Excel-to-JSON parser replicating the online Django backend algorithm."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import openpyxl
import pyxlsb

from pincode_state_map import resolve_state_from_pincode

CODE_MEAL_PASS = "MEAL_PASS"
CODE_RESTO_CARD = "RESTO_CARD"
CODE_DINING_CARD = "DINING_CARD"

FLAG_MEAL_PASS = 1
FLAG_RESTO_CARD = 2
FLAG_DINING_CARD = 4
FLAG_QR_ACCEPTABLE = 8


def clean_str(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, float):
        return str(int(val)) if val.is_integer() else str(val).strip()
    if isinstance(val, int):
        return str(val)
    return " ".join(str(val).strip().split())


def norm_key_part(val: Any) -> str:
    return clean_str(val).upper()


def title_place(val: Any) -> str:
    s = clean_str(val)
    if not s:
        return ""
    acronyms = {"NCR", "BKC", "HSR", "BTM", "MIDC", "SEZ", "DLF", "PWD", "IT"}
    return " ".join(w.upper() if w.upper() in acronyms else w.capitalize() for w in s.split(" "))


def clean_pincode(val: Any) -> str:
    digits = re.sub(r"\D", "", clean_str(val))
    return digits[:6] if len(digits) >= 6 else digits


def make_source_key(parts: tuple[str, ...]) -> str:
    return hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()


def _classify_sheet(name: str) -> str | None:
    low = name.lower()
    if "meal pass" in low:
        return CODE_MEAL_PASS
    if "resto" in low or "restro" in low:
        return CODE_RESTO_CARD
    if "dining" in low:
        return CODE_DINING_CARD
    if "online" in low:
        return "ONLINE"
    return None


def _extract_period(sheet_names: list[str], filename: str) -> str:
    for name in sheet_names:
        m = re.search(r"([A-Za-z]{3,9}[-'\s]*(?:20)?\d{2})", name)
        if m:
            return m.group(1).strip()
    m = re.search(r"([A-Za-z]{3,9}[-'\s]*(?:20)?\d{2})", filename)
    if m:
        return m.group(1).strip()
    return "Current"


def _iter_xlsb_rows(path: Path) -> Iterator[tuple[str, list[list[Any]]]]:
    with pyxlsb.open_workbook(str(path)) as wb:
        for name in wb.sheets:
            with wb.get_sheet(name) as sheet:
                yield name, [[c.v for c in row] for row in sheet.rows()]


def _iter_xlsx_rows(path: Path) -> Iterator[tuple[str, list[list[Any]]]]:
    wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
    try:
        for name in wb.sheetnames:
            ws = wb[name]
            yield name, [list(r) for r in ws.iter_rows(values_only=True)]
    finally:
        wb.close()


def find_latest_excel(search_dirs: list[Path] | None = None) -> Path:
    project_dir = Path(__file__).resolve().parents[1]
    workspace_root = project_dir.parent
    dirs = search_dirs or [
        project_dir / "data_raw",
        project_dir,
        workspace_root / "data_raw",
        workspace_root,
    ]
    candidates: list[Path] = []
    for folder in dirs:
        if folder.exists():
            for ext in ("*.xlsb", "*.xlsx", "*.xlsm"):
                candidates.extend(p for p in folder.glob(ext) if not p.name.startswith("~$"))
    if not candidates:
        raise FileNotFoundError("No .xlsb or .xlsx directory file found. Pass --input <path>.")
    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0]


@dataclass
class ParsedOutlet:
    source_key: str
    outlet_name: str
    merchant_name: str
    address1: str
    address2: str
    area: str
    city: str
    pincode: str
    state: str
    business_category: str
    qr_acceptable: bool
    card_codes: set[str] = field(default_factory=set)
    source_sheets: list[str] = field(default_factory=list)


@dataclass
class ParsedWorkbook:
    source_file: str
    directory_period: str
    outlets: list[ParsedOutlet]
    online_merchants: list[dict[str, Any]]
    sheet_counts: dict[str, int]


def parse_excel_workbook(path: str | Path) -> ParsedWorkbook:
    """Parse all sheets of a Pluxee .xlsb or .xlsx workbook using the online algorithm."""
    wb_path = Path(path)
    ext = wb_path.suffix.lower()
    if ext == ".xlsb":
        sheets = list(_iter_xlsb_rows(wb_path))
    elif ext in (".xlsx", ".xlsm"):
        sheets = list(_iter_xlsx_rows(wb_path))
    else:
        raise ValueError(f"Unsupported file type '{ext}'. Expected .xlsb or .xlsx.")

    period = _extract_period([n for n, _ in sheets], wb_path.name)
    merged: dict[str, ParsedOutlet] = {}
    online_by_brand: dict[str, dict[str, Any]] = {}
    sheet_counts: dict[str, int] = {}

    for sheet_name, rows in sheets:
        kind = _classify_sheet(sheet_name)
        if kind is None or not rows:
            continue

        headers = [norm_key_part(h) for h in rows[0]]
        data_rows = rows[1:]

        if kind == "ONLINE":
            count = 0
            for raw in data_rows:
                if not any(raw):
                    continue
                padded = raw + [None] * max(0, len(headers) - len(raw))
                d = dict(zip(headers, padded))
                brand = clean_str(d.get("BRAND NAME/ SUB-BRANDS") or d.get("BRAND NAME"))
                if not brand:
                    continue
                online_by_brand[brand.upper()] = {
                    "brand_name": brand,
                    "service_availability": clean_str(d.get("SERVICE AVAILABILITY AT")),
                    "category": clean_str(d.get("CATEGORY")),
                    "medium": clean_str(d.get("MEDIUM")),
                    "website": clean_str(d.get("WEBSITE")),
                    "resto_pass": norm_key_part(d.get("RESTO PASS")) == "YES",
                }
                count += 1
            sheet_counts[sheet_name] = count
            continue

        count = 0
        for raw in data_rows:
            if not any(raw):
                continue
            padded = raw + [None] * max(0, len(headers) - len(raw))
            d = dict(zip(headers, padded))

            outlet_raw = clean_str(d.get("OUTLET NAME"))
            merchant_raw = clean_str(d.get("MERCHANT NAME"))
            a1 = clean_str(d.get("ADDRESS1"))
            a2 = clean_str(d.get("ADDRESS2"))
            area = clean_str(d.get("AREA"))
            city = title_place(d.get("CITY"))
            pin = clean_pincode(d.get("PINCODE"))
            state = resolve_state_from_pincode(pin, title_place(d.get("STATE")))
            bcat = norm_key_part(d.get("NEW CATEGORY"))
            qr = norm_key_part(d.get("ENABLED WITH BQR CODE")) == "YES"

            if not outlet_raw and not merchant_raw:
                continue

            count += 1
            # Key includes area, city, pincode, state, address1/2, outlet/merchant
            # so identical outlets at different pincodes (e.g. P1 vs P2) remain distinct entries.
            key_tuple = (
                norm_key_part(outlet_raw),
                norm_key_part(merchant_raw),
                norm_key_part(a1),
                norm_key_part(a2),
                norm_key_part(area),
                norm_key_part(city),
                pin,
                norm_key_part(state),
            )
            sk = make_source_key(key_tuple)

            if sk in merged:
                rec = merged[sk]
                rec.card_codes.add(kind)
                if sheet_name not in rec.source_sheets:
                    rec.source_sheets.append(sheet_name)
                if not rec.business_category and bcat:
                    rec.business_category = bcat
                if qr:
                    rec.qr_acceptable = True
            else:
                default_cat = bcat or (
                    "RESTAURANT" if kind in (CODE_RESTO_CARD, CODE_DINING_CARD) else "OTHER"
                )
                merged[sk] = ParsedOutlet(
                    source_key=sk,
                    outlet_name=outlet_raw,
                    merchant_name=merchant_raw,
                    address1=a1,
                    address2=a2,
                    area=area,
                    city=city,
                    pincode=pin,
                    state=state,
                    business_category=default_cat,
                    qr_acceptable=qr,
                    card_codes={kind},
                    source_sheets=[sheet_name],
                )
        sheet_counts[sheet_name] = count

    sorted_outlets = sorted(
        merged.values(),
        key=lambda o: (o.pincode, o.area.lower(), o.outlet_name.lower(), o.city.lower(), o.source_key),
    )

    return ParsedWorkbook(
        source_file=os.path.basename(str(wb_path)),
        directory_period=period,
        outlets=sorted_outlets,
        online_merchants=sorted(online_by_brand.values(), key=lambda m: m["brand_name"].lower()),
        sheet_counts=sheet_counts,
    )


def export_static_json(
    input_path: str | Path | None = None,
    output_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Parse workbook and write compact dictionary-encoded static JSON files for GitHub Pages."""
    t0 = time.perf_counter()
    target_excel = Path(input_path) if input_path else find_latest_excel()
    out_dir = Path(output_dir) if output_dir else Path(__file__).resolve().parents[1] / "data"
    out_dir.mkdir(parents=True, exist_ok=True)

    parsed = parse_excel_workbook(target_excel)

    states = sorted({o.state for o in parsed.outlets if o.state})
    cities = sorted({o.city for o in parsed.outlets if o.city})
    categories = sorted({o.business_category for o in parsed.outlets if o.business_category})

    state_idx = {s: i for i, s in enumerate(states)}
    city_idx = {c: i for i, c in enumerate(cities)}
    cat_idx = {c: i for i, c in enumerate(categories)}

    rows: list[list[Any]] = []
    for o in parsed.outlets:
        flags = 0
        if CODE_MEAL_PASS in o.card_codes:
            flags |= FLAG_MEAL_PASS
        if CODE_RESTO_CARD in o.card_codes:
            flags |= FLAG_RESTO_CARD
        if CODE_DINING_CARD in o.card_codes:
            flags |= FLAG_DINING_CARD
        if o.qr_acceptable:
            flags |= FLAG_QR_ACCEPTABLE

        rows.append(
            [
                o.outlet_name,
                o.merchant_name,
                o.address1,
                o.address2,
                o.area,
                city_idx.get(o.city, -1),
                o.pincode,
                state_idx.get(o.state, -1),
                cat_idx.get(o.business_category, -1),
                flags,
            ]
        )

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    directory_payload = {
        "version": 1,
        "directory_period": parsed.directory_period,
        "source_file": parsed.source_file,
        "generated_at": generated_at,
        "total_outlets": len(rows),
        "sheet_counts": parsed.sheet_counts,
        "states": states,
        "cities": cities,
        "categories": categories,
        "rows": rows,
    }
    online_payload = {
        "version": 1,
        "directory_period": parsed.directory_period,
        "source_file": parsed.source_file,
        "generated_at": generated_at,
        "total": len(parsed.online_merchants),
        "results": [
            {"id": idx, **item} for idx, item in enumerate(parsed.online_merchants, start=1)
        ],
    }

    dir_file = out_dir / "directory.json"
    online_file = out_dir / "online.json"

    tmp_dir = out_dir / "directory.json.tmp"
    tmp_online = out_dir / "online.json.tmp"

    tmp_dir.write_text(json.dumps(directory_payload, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    tmp_online.write_text(json.dumps(online_payload, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")

    tmp_dir.replace(dir_file)
    tmp_online.replace(online_file)

    elapsed = round(time.perf_counter() - t0, 2)
    return {
        "source_file": parsed.source_file,
        "directory_period": parsed.directory_period,
        "total_outlets": len(rows),
        "total_online": len(parsed.online_merchants),
        "directory_json": str(dir_file),
        "directory_bytes": dir_file.stat().st_size,
        "online_json": str(online_file),
        "online_bytes": online_file.stat().st_size,
        "elapsed_s": elapsed,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Convert Pluxee Excel directory (.xlsb/.xlsx) into compact JSON for GitHub Pages."
    )
    parser.add_argument("--input", type=Path, default=None, help="Path to .xlsb or .xlsx workbook.")
    parser.add_argument("--output-dir", type=Path, default=None, help="Directory for directory.json and online.json.")
    args = parser.parse_args()
    stats = export_static_json(args.input, args.output_dir)
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
