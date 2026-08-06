from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


# Reference catalog

PROTOCOL_VERSION = 1
CATEGORY_ID = "example-catalog"
MANIFEST_PATH = Path(__file__).resolve().parents[1] / "ASLM_Module.json"

FILTERS = (
    {"key": "with-tags", "title": "With tags", "kind": "capability", "sortOrder": 1},
    {"key": "with-variants", "title": "With variants", "kind": "capability", "sortOrder": 2},
)

# ASLM resolves these names within the response that contains the details or tags.
FIELD_RESOURCES = {
    "colors": {"accent": "#36558F"},
    "icons": {"module": {"path": "icon.png"}},
}


# Build a compact list row and keep individual variants and information blocks in the detail response.
def _catalog_entry(
    number: int,
    *,
    variants: tuple[dict[str, Any], ...] = (),
    default_variant_index: int = 0,
    blocks: tuple[dict[str, Any], ...] = (),
    **metadata: Any,
) -> tuple[dict[str, Any], dict[str, Any]]:
    key = f"aslm-python-example:{number}"
    detail = {"resourceKey": key, "title": f"Example {number}", **metadata}
    item = {**detail, "sortOrder": number}

    # The list advertises the count and default key. Only describe_item sends the individual choices.
    if variants:
        variant_rows = [
            {**variant, "resourceKey": f"{key}:variant-{index}", "sortOrder": index}
            for index, variant in enumerate(variants, start=1)
        ]
        default_key = variant_rows[default_variant_index]["resourceKey"]
        item.update(variantCount=len(variant_rows), defaultVariantResourceKey=default_key)
        detail.update(defaultVariantResourceKey=default_key, variants=variant_rows)

    if blocks:
        detail["blocks"] = blocks
    return item, detail


CATALOG = [
    _catalog_entry(
        1,
        summary="Example with metadata and download variants",
        provider="NEXTGGTECH",
        version="1.0",
        homepageUrl="https://github.com/NEXTGGTECH/ASLM-Python-Example-Module",
        details=[
            {"text": "Catalog detail", "icon": "module", "showInCatalog": True},
            {"text": "Detail panel only"},
        ],
        tags=[{
            "text": "Example tag",
            "icon": "module",
            "backgroundColor": "accent",
            "textColor": "#FFFFFF",
            "showInCatalog": True,
        }],
        variants=(
            {"title": "Variant 1"},
            {"title": "Variant 2", "summary": "Example default"},
            {"title": "Variant 3", "size": 2048, "hasSize": True},
        ),
        default_variant_index=1,
        blocks=(
            {"id": "note", "title": "Example note", "format": "text", "content": "Example text"},
            {"id": "markdown", "title": "Markdown", "format": "markdown", "content": "- Example item", "sortOrder": 1},
        ),
    ),
    _catalog_entry(2, variants=({"title": "Variant 1", "size": 1024, "hasSize": True}, {"title": "Variant 2"})),
    _catalog_entry(3),
    _catalog_entry(4, details=[
        {"icon": "module"},
        {"text": "Text detail", "showInCatalog": True},
    ]),
    _catalog_entry(5, tags=[
        {"icon": "module", "showInCatalog": True},
        {"text": "Text tag"},
    ]),
    _catalog_entry(6, variants=({"title": "Variant 1"},)),
    _catalog_entry(7, blocks=(
        {"id": "html", "title": "HTML", "format": "html", "content": "<p>Example text</p>"},
    )),
    _catalog_entry(8),
    _catalog_entry(9),
    _catalog_entry(10),
]


# Bridge operations

# Return the protocol envelope with the fields for one operation.
def _response(*, error: str | None = None, **fields: Any) -> dict[str, Any]:
    response: dict[str, Any] = {"protocolVersion": PROTOCOL_VERSION, "success": error is None}
    if error is not None:
        response["error"] = error
    return {**response, **fields}


# Apply the title search and both filters, keeping the controls available even for an empty result.
def _list_items(request: dict[str, Any]) -> dict[str, Any]:
    query = str(request.get("queryText") or "").strip().casefold()
    selected = request.get("filters") or []
    items = [
        item for item, _ in CATALOG
        if query in item["title"].casefold()
        and ("with-tags" not in selected or "tags" in item)
        and ("with-variants" not in selected or "variantCount" in item)
    ]
    filters = [{**option, "selected": option["key"] in selected} for option in FILTERS]
    resources = {"resources": FIELD_RESOURCES} if any("tags" in item or "details" in item for item in items) else {}
    return _response(items=items, filters=filters, **resources)


# Answer one ASLM request using the numbered catalog.
def dispatch(request: dict[str, Any]) -> dict[str, Any]:
    operation = str(request.get("operation") or "").strip().lower()
    if operation == "list_categories":
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        return _response(categories=manifest["downloadsBridge"]["categories"])

    category_id = str(request.get("categoryId") or "").strip()
    if category_id and category_id != CATEGORY_ID:
        return _response(error=f"Unknown categoryId: {category_id!r}")

    if operation == "list_items":
        return _list_items(request)

    # ASLM describes a catalog item by its key and resolves an installation by the selected variant's key.
    if operation not in ("describe_item", "resolve_install", "resolve_uninstall"):
        return _response(error=f"Unknown operation: {operation!r}")
    resource_key = str(request.get("resourceKey") or "").strip()
    for item, detail in CATALOG:
        matches_item = resource_key == item["resourceKey"]
        if operation == "describe_item":
            if matches_item:
                resources = {"resources": FIELD_RESOURCES} if "tags" in detail or "details" in detail else {}
                return _response(itemDetail=detail, **resources)
        elif matches_item or any(variant["resourceKey"] == resource_key for variant in detail.get("variants", [])):
            if operation == "resolve_install":
                return _response(error="Example entries have no files to install.")
            return _response(error="Example entries have no files to uninstall.")
    return _response(error=f"Unknown resourceKey: {resource_key!r}")


# CLI entry point

# Read one request and write a single JSON response, including for malformed input.
def run_cli() -> int:
    try:
        request = json.load(sys.stdin)
        if isinstance(request, dict):
            response = dispatch(request)
        else:
            response = _response(error="Expected a JSON object.")
    except (ValueError, OSError, KeyError) as exc:
        response = _response(error=str(exc))

    print(json.dumps(response))
    return 0
