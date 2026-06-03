"""
vendor_router.py
----------------
Single access point for all vendor data.

Responsibilities:
  - Load and cache vendors.json
  - Route inbound emails to a vendor via plus-address tag
  - Expose branding dicts (with ReportLab Color objects) for pdf_generator

PDF generation should call get_branding(vendor_id); everything else that
needs vendor metadata should call get_vendor() or route_email().
"""

import json
import re
from pathlib import Path
from reportlab.lib import colors

CONFIG_PATH = Path(__file__).parent.parent / "config" / "vendors.json"

# ---------------------------------------------------------------------------
# Default branding — used when vendor_id is unknown or has no branding block
# ---------------------------------------------------------------------------
_DEFAULT_BRANDING = {
    "display_name": "Vendor",
    "contact":      "",
    "brand_color":  "#2C3E50",
    "accent_color": "#95A5A6",
    "footer":       "Quote valid for 14 days.",
}


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _load_config() -> dict:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


# Module-level cache — file is read once per process
_CONFIG: dict = _load_config()


def _build_vendor_index(config: dict) -> dict[str, dict]:
    """Return a flat {vendor_id: vendor_entry} index from the nested config."""
    return {
        vendor["id"]: vendor
        for category_data in config["categories"].values()
        for vendor in category_data["vendors"]
    }


_VENDOR_INDEX: dict[str, dict] = _build_vendor_index(_CONFIG)


def iter_vendors(config: dict | None = None):
    """Yield (category_key, category_data, vendor) for every vendor."""
    cfg = config or _CONFIG
    for category_key, category_data in cfg["categories"].items():
        for vendor in category_data["vendors"]:
            yield category_key, category_data, vendor


# ---------------------------------------------------------------------------
# Email routing
# ---------------------------------------------------------------------------

def extract_plus_tag(to_address: str) -> str | None:
    """Extract the plus-address tag from a To: field (e.g. inbox+partymojo@...)."""
    match = re.search(r"\+([a-zA-Z0-9_]+)@", to_address)
    return match.group(1).lower() if match else None


def _detect_vendor_by_tag(tag: str) -> tuple[str, dict, dict] | None:
    """Map a plus-address tag directly to its (category_key, category_data, vendor)."""
    for category_key, category_data, vendor in iter_vendors():
        if vendor["id"].lower() == tag:
            return category_key, category_data, vendor
    return None


def route_email(to_address: str) -> dict:
    """
    Master routing function.

    Returns:
        {
            "category":       "catering" | "transportation" | "events" | None,
            "category_label": str | None,
            "vendor":         { id, name, keywords, persona_file, branding } | None,
            "confidence":     "high" | "unrouted"
        }
    """
    tag = extract_plus_tag(to_address)
    if not tag:
        return {"category": None, "category_label": None, "vendor": None, "confidence": "unrouted"}

    matched = _detect_vendor_by_tag(tag)
    if not matched:
        return {"category": None, "category_label": None, "vendor": None, "confidence": "unrouted"}

    category_key, category_data, vendor = matched
    return {
        "category":       category_key,
        "category_label": category_data["label"],
        "vendor":         vendor,
        "confidence":     "high",
    }


# ---------------------------------------------------------------------------
# Vendor lookup
# ---------------------------------------------------------------------------

def get_vendor(vendor_id: str) -> dict | None:
    """Return the full vendor entry (id, name, keywords, persona_file, branding)."""
    return _VENDOR_INDEX.get(vendor_id)


def get_vendor_tags(config: dict) -> list[str]:
    """Return the plus-address tags that should be monitored."""
    return [vendor["id"] for _, _, vendor in iter_vendors(config)]


# ---------------------------------------------------------------------------
# Branding — used by pdf_generator
# ---------------------------------------------------------------------------

def get_branding(vendor_id: str) -> dict:
    """
    Return a branding dict with ReportLab Color objects resolved.

    Keys: display_name, contact, brand (Color), accent (Color), footer.
    Falls back to _DEFAULT_BRANDING for unknown or unconfigured vendors.
    """
    vendor = _VENDOR_INDEX.get(vendor_id)
    raw = (vendor or {}).get("branding", _DEFAULT_BRANDING)

    return {
        "display_name": raw.get("display_name", _DEFAULT_BRANDING["display_name"]),
        "contact":      raw.get("contact",      _DEFAULT_BRANDING["contact"]),
        "brand":        colors.HexColor(raw.get("brand_color",  _DEFAULT_BRANDING["brand_color"])),
        "accent":       colors.HexColor(raw.get("accent_color", _DEFAULT_BRANDING["accent_color"])),
        "footer":       raw.get("footer",       _DEFAULT_BRANDING["footer"]),
    }