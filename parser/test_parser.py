"""Unit tests for the standalone Excel-to-JSON parser and static pincode mapping."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl

PARSER_DIR = Path(__file__).resolve().parent
if str(PARSER_DIR) not in sys.path:
    sys.path.insert(0, str(PARSER_DIR))

from excel_to_json import export_static_json, parse_excel_workbook  # noqa: E402
from build_pincode_coords import build_pincode_coords  # noqa: E402
from pincode_state_map import resolve_state_from_pincode  # noqa: E402


def build_test_workbook(path: Path) -> None:
    wb = openpyxl.Workbook()
    headers = [
        "OUTLET NAME",
        "MERCHANT NAME",
        "ADDRESS1",
        "ADDRESS2",
        "AREA",
        "CITY",
        "PINCODE",
        "STATE",
        "NEW CATEGORY",
        "ENABLED WITH BQR CODE",
    ]

    ws_mp = wb.active
    ws_mp.title = "Meal Pass Directory Dec-26"
    ws_mp.append(headers)
    ws_mp.append([
        "Restaurant1", "Restaurant1 Foods", "Shop 1", "Main Rd",
        "A1", "C1", 600001, "Tamil Nadu", "FAST FOOD", "Yes",
    ])
    ws_mp.append([
        "Smart Point", "RELIANCE RETAIL LTD", "Ward 4", "Chandninagar Rd",
        "Baghpat", "BAGHPAT", 250609, "TAMIL NADU", "SUPER MARKET", "No",
    ])

    ws_rc = wb.create_sheet("Resto Card Directory Dec-26")
    ws_rc.append(headers)
    # Distinct pincode (600002 vs 600001) MUST stay a separate outlet object
    ws_rc.append([
        "Restaurant1", "Restaurant1 Foods", "Shop 1", "Main Rd",
        "A1", "C1", 600002, "Tamil Nadu", None, "Yes",
    ])

    ws_dc = wb.create_sheet("Dining Card Directory Dec-26")
    ws_dc.append(headers)
    # Same address + pincode 600001 merges Dining Card bit onto Restaurant1 (P1)
    ws_dc.append([
        "Restaurant1", "Restaurant1 Foods", "Shop 1", "Main Rd",
        "A1", "C1", 600001, "Tamil Nadu", None, "Yes",
    ])

    ws_on = wb.create_sheet("Online Merchants Dec-2026")
    ws_on.append(["Brand Name/ Sub-Brands", "SERVICE AVAILABILITY AT", "CATEGORY", "MEDIUM", "Website", "Resto Pass"])
    ws_on.append(["Blinkit", "PAN India", "Grocery", "App Only", "NO", "No"])
    ws_on.append(["Eatsure", "PAN India", "Food Delivery", "App Only", "NO", "Yes"])

    wb.save(path)


class ExcelToJsonParserTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.xlsx = Path(self.tmp.name) / "Pluxee_Test.xlsx"
        build_test_workbook(self.xlsx)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_pincode_state_mapping_and_conflict_free_borders(self) -> None:
        self.assertEqual(resolve_state_from_pincode("250609", "Tamil Nadu"), "Uttar Pradesh")
        self.assertEqual(resolve_state_from_pincode("190001", "Uttarakhand"), "Jammu And Kashmir")
        self.assertEqual(resolve_state_from_pincode("160017", "Chandigarh"), "Chandigarh")
        self.assertEqual(resolve_state_from_pincode("160055", "Punjab"), "Punjab")
        self.assertEqual(resolve_state_from_pincode("605111", "Tamil Nadu"), "Tamil Nadu")
        self.assertEqual(resolve_state_from_pincode("605111", "Pondicherry"), "Puducherry")

    def test_excel_to_json_preserves_distinct_pincodes_merges_cards_and_sorts(self) -> None:
        out_dir = Path(self.tmp.name) / "out"
        stats = export_static_json(self.xlsx, out_dir)
        self.assertEqual(stats["total_outlets"], 3)
        self.assertEqual(stats["total_online"], 2)

        dir_data = json.loads((out_dir / "directory.json").read_text(encoding="utf-8"))
        online_data = json.loads((out_dir / "online.json").read_text(encoding="utf-8"))

        self.assertEqual(dir_data["directory_period"], "Dec-26")
        self.assertEqual(online_data["total"], 2)

        rows = dir_data["rows"]
        states = dir_data["states"]
        # Sorted by increasing pincode: 250609 -> 600001 -> 600002
        self.assertEqual([r[6] for r in rows], ["250609", "600001", "600002"])

        # Baghpat 250609 resolved to Uttar Pradesh; Meal Pass (1) only
        self.assertEqual(states[rows[0][7]], "Uttar Pradesh")
        self.assertEqual(rows[0][9], 1)

        # Restaurant1 at 600001 merged Meal Pass (1) + Dining Card (4) + QR (8) = 13
        self.assertEqual(rows[1][9], 13)
        # Restaurant1 at 600002 kept separate with Resto Card (2) + QR (8) = 10
        self.assertEqual(rows[2][9], 10)

    def test_build_pincode_coords_with_exact_and_prefix_fallback(self) -> None:
        dir_path = Path(self.tmp.name) / "directory.json"
        geo_path = Path(self.tmp.name) / "IN.txt"
        out_path = Path(self.tmp.name) / "pincodes.json"

        dir_path.write_text(
            json.dumps({"rows": [["A", "B", "", "", "", 0, "110001", 0, 0, 1], ["C", "D", "", "", "", 0, "110002", 0, 0, 1]]}),
            encoding="utf-8",
        )
        geo_path.write_text(
            "\n".join([
                "IN\t110001\tConnaught Place\tDelhi\t07\tNew Delhi\t\t\t\t28.6300\t77.2150\t4",
                "IN\t110001\tJanpath\tDelhi\t07\tNew Delhi\t\t\t\t28.6330\t77.2190\t4",
            ]),
            encoding="utf-8",
        )

        stats = build_pincode_coords(dir_path, geo_path, out_path)
        self.assertEqual(stats, {"total_dir_pins": 2, "exact": 1, "prefix_fallback": 1, "unresolved": 0})
        coords = json.loads(out_path.read_text(encoding="utf-8"))
        self.assertEqual(coords["attribution"], "GeoNames (CC BY 4.0)")
        self.assertEqual(coords["pins"]["110001"], [28.6315, 77.217])
        self.assertEqual(coords["pins"]["110002"], [28.6315, 77.217])


if __name__ == "__main__":
    unittest.main()
