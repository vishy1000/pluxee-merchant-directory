"""Static India Post pincode-to-state/UT mapping template for fast Excel parsing."""

from __future__ import annotations

# Normalize legacy/numbered/variant state spellings from Excel spreadsheets.
RAW_STATE_ALIASES: dict[str, str] = {
    "26-DADRA NAGAR HAVELI AND DAMAN DIU": "Dadra And Nagar Haveli And Daman And Diu",
    "DADRA AND NAGAR HAVELI": "Dadra And Nagar Haveli And Daman And Diu",
    "DADRA & NAGAR HAVELI": "Dadra And Nagar Haveli And Daman And Diu",
    "DAMAN AND DIU": "Dadra And Nagar Haveli And Daman And Diu",
    "DADRA AND NAGAR HAVELI AND DAMAN AND DIU": "Dadra And Nagar Haveli And Daman And Diu",
    "DADRA NAGAR HAVELI AND DAMAN DIU": "Dadra And Nagar Haveli And Daman And Diu",
    "ORISSA": "Odisha",
    "ODISHA": "Odisha",
    "PONDICHERRY": "Puducherry",
    "PONDICHERY": "Puducherry",
    "PUDUCHERRY": "Puducherry",
    "PUDUCHERRI": "Puducherry",
    "DELHI": "New Delhi",
    "NEW DELHI": "New Delhi",
    "NCT OF DELHI": "New Delhi",
    "JAMMU & KASHMIR": "Jammu And Kashmir",
    "JAMMU AND KASHMIR": "Jammu And Kashmir",
    "ANDAMAN & NICOBAR": "Andaman And Nicobar",
    "ANDAMAN & NICOBAR ISLANDS": "Andaman And Nicobar",
    "ANDAMAN AND NICOBAR ISLANDS": "Andaman And Nicobar",
    "ANDAMAN AND NICOBAR": "Andaman And Nicobar",
    "UTTARANCHAL": "Uttarakhand",
    "CHATTISGARH": "Chhattisgarh",
    "TELENGANA": "Telangana",
}

_UT_DNH_DD = "Dadra And Nagar Haveli And Daman And Diu"

# Exact 6-digit PIN overrides for shared border/enclave districts and UTs.
PIN6_STATE_MAP: dict[str, str] = {
    # Chandigarh urban sectors (160001-160049, 160101-160102) vs Mohali/SAS Nagar (Punjab: 160050-160099, 160103+)
    **{f"160{n:03d}": "Chandigarh" for n in range(1, 50)},
    **{f"160{n:03d}": "Punjab" for n in range(50, 100)},
    "160101": "Chandigarh",
    "160102": "Chandigarh",
    # Udham Singh Nagar / Ramnagar (Uttarakhand) inside 2447xx
    "244712": "Uttarakhand",
    "244713": "Uttarakhand",
    "244715": "Uttarakhand",
    "244716": "Uttarakhand",
    # Daman, Diu, Silvassa / Dadra & Nagar Haveli enclaves
    "362520": _UT_DNH_DD,
    "396210": _UT_DNH_DD,
    "396215": _UT_DNH_DD,
    "396220": _UT_DNH_DD,
    "396230": _UT_DNH_DD,
    "396235": _UT_DNH_DD,
    "396240": _UT_DNH_DD,
    # Puducherry enclaves in Andhra Pradesh, Kerala, and Tamil Nadu
    "533464": "Puducherry",  # Yanam
    "607402": "Puducherry",  # Pillayarkuppam / Kirumampakkam
    "607403": "Puducherry",  # ECR Puducherry
    "673310": "Puducherry",  # Mahe
    # Lakshadweep Islands
    **{f"68255{d}": "Lakshadweep" for d in range(1, 10)},
}

# 4-digit PIN prefix overrides for well-separated sub-regions.
PIN4_STATE_MAP: dict[str, str] = {
    # Mohali / Kharar / Zirakpur in Punjab (after 160101-160102 matched above)
    "1601": "Punjab",
    # Garhwal & Chamoli & Rudraprayag (Uttarakhand) vs Bijnor (Uttar Pradesh)
    "2460": "Uttarakhand",
    "2461": "Uttarakhand",
    "2462": "Uttarakhand",
    "2463": "Uttarakhand",
    "2464": "Uttarakhand",
    "2467": "Uttar Pradesh",
    # Roorkee / Haridwar rural (Uttarakhand) inside 247xxx
    "2476": "Uttarakhand",
    # Khatima / Champawat / Bazpur / Sitarganj / Pithoragarh (Uttarakhand) inside 262xxx
    "2623": "Uttarakhand",
    "2624": "Uttarakhand",
    "2625": "Uttarakhand",
    "2626": "Uttarakhand",
    # Karaikal district (Puducherry) inside 609xxx
    "6096": "Puducherry",
}

# Border prefixes that legitimately serve both Puducherry UT and Villupuram TN.
PIN4_ALLOWED_STATES: dict[str, tuple[str, frozenset[str]]] = {
    "6050": ("Puducherry", frozenset({"Puducherry", "Tamil Nadu"})),
    "6051": ("Tamil Nadu", frozenset({"Puducherry", "Tamil Nadu"})),
    "6055": ("Tamil Nadu", frozenset({"Puducherry", "Tamil Nadu"})),
}

# 3-digit PIN prefix overrides for split postal circles.
PIN3_STATE_MAP: dict[str, str] = {
    "160": "Chandigarh",
    "190": "Jammu And Kashmir",
    "191": "Jammu And Kashmir",
    "192": "Jammu And Kashmir",
    "193": "Jammu And Kashmir",
    "194": "Ladakh",
    "248": "Uttarakhand",
    "249": "Uttarakhand",
    "263": "Uttarakhand",
    "403": "Goa",
    "737": "Sikkim",
    "744": "Andaman And Nicobar",
    "790": "Arunachal Pradesh",
    "791": "Arunachal Pradesh",
    "792": "Arunachal Pradesh",
    "793": "Meghalaya",
    "794": "Meghalaya",
    "795": "Manipur",
    "796": "Mizoram",
    "797": "Nagaland",
    "798": "Nagaland",
    "799": "Tripura",
    # Bihar vs Jharkhand split within 81-82
    "811": "Bihar",
    "812": "Bihar",
    "813": "Bihar",
    "814": "Jharkhand",
    "815": "Jharkhand",
    "816": "Jharkhand",
    "821": "Bihar",
    "822": "Jharkhand",
    "823": "Bihar",
    "824": "Bihar",
    "825": "Jharkhand",
    "826": "Jharkhand",
    "827": "Jharkhand",
    "828": "Jharkhand",
    "829": "Jharkhand",
}

# Base 2-digit India Post PIN prefix -> canonical State/UT.
PIN2_STATE_MAP: dict[str, str] = {
    "11": "New Delhi",
    "12": "Haryana",
    "13": "Haryana",
    "14": "Punjab",
    "15": "Punjab",
    "16": "Punjab",
    "17": "Himachal Pradesh",
    "18": "Jammu And Kashmir",
    "19": "Jammu And Kashmir",
    "20": "Uttar Pradesh",
    "21": "Uttar Pradesh",
    "22": "Uttar Pradesh",
    "23": "Uttar Pradesh",
    "24": "Uttar Pradesh",
    "25": "Uttar Pradesh",
    "26": "Uttar Pradesh",
    "27": "Uttar Pradesh",
    "28": "Uttar Pradesh",
    "30": "Rajasthan",
    "31": "Rajasthan",
    "32": "Rajasthan",
    "33": "Rajasthan",
    "34": "Rajasthan",
    "36": "Gujarat",
    "37": "Gujarat",
    "38": "Gujarat",
    "39": "Gujarat",
    "40": "Maharashtra",
    "41": "Maharashtra",
    "42": "Maharashtra",
    "43": "Maharashtra",
    "44": "Maharashtra",
    "45": "Madhya Pradesh",
    "46": "Madhya Pradesh",
    "47": "Madhya Pradesh",
    "48": "Madhya Pradesh",
    "49": "Chhattisgarh",
    "50": "Telangana",
    "51": "Andhra Pradesh",
    "52": "Andhra Pradesh",
    "53": "Andhra Pradesh",
    "56": "Karnataka",
    "57": "Karnataka",
    "58": "Karnataka",
    "59": "Karnataka",
    "60": "Tamil Nadu",
    "61": "Tamil Nadu",
    "62": "Tamil Nadu",
    "63": "Tamil Nadu",
    "64": "Tamil Nadu",
    "67": "Kerala",
    "68": "Kerala",
    "69": "Kerala",
    "70": "West Bengal",
    "71": "West Bengal",
    "72": "West Bengal",
    "73": "West Bengal",
    "74": "West Bengal",
    "75": "Odisha",
    "76": "Odisha",
    "77": "Odisha",
    "78": "Assam",
    "80": "Bihar",
    "81": "Bihar",
    "82": "Jharkhand",
    "83": "Jharkhand",
    "84": "Bihar",
    "85": "Bihar",
}


def normalize_state_name(raw_state: str) -> str:
    """Clean raw state text using canonical Indian state/UT aliases."""
    cleaned = " ".join((raw_state or "").strip().split())
    if not cleaned:
        return ""
    alias = RAW_STATE_ALIASES.get(cleaned.upper())
    if alias:
        return alias
    return " ".join(w.capitalize() for w in cleaned.split(" "))


def resolve_state_from_pincode(pincode: str, raw_state: str = "") -> str:
    """Resolve canonical State/UT in O(1) from a 6-digit Indian pincode template."""
    norm_raw = normalize_state_name(raw_state)
    if len(pincode) != 6 or not pincode.isdigit():
        return norm_raw

    exact = PIN6_STATE_MAP.get(pincode)
    if exact:
        return exact

    p4 = pincode[:4]
    exact4 = PIN4_STATE_MAP.get(p4)
    if exact4:
        return exact4

    dual = PIN4_ALLOWED_STATES.get(p4)
    if dual:
        default_state, allowed = dual
        return norm_raw if norm_raw in allowed else default_state

    exact3 = PIN3_STATE_MAP.get(pincode[:3])
    if exact3:
        return exact3

    return PIN2_STATE_MAP.get(pincode[:2], norm_raw)
