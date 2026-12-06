from __future__ import annotations

import json
import sys
from typing import Any

from .validator import (
    build_sample_uhis_fhir_bundle,
    decode_egypt_national_id,
    validate_eda_gtin14,
    validate_uhis_fhir_bundle,
)

TOOLS = [
    {
        "name": "decode_egypt_14digit_national_id",
        "description": "Decode and validate a 14-digit Egyptian National ID (century, leap-year birthdate, 27 MOI governorates, gender, and weighted Modulo-11 check digit).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "national_id": {"type": "string"},
                "strict_checksum": {"type": "boolean", "default": True},
            },
            "required": ["national_id"],
        },
    },
    {
        "name": "validate_egypt_uhis_gahar_fhir_bundle",
        "description": "Validate an Egypt Universal Health Insurance (UHIA/EHA) & GAHAR HL7 FHIR R4 Bundle (Patient National ID, critical radiology readback, EDA GTIN-14, and Decimal EGP Claim totals).",
        "inputSchema": {
            "type": "object",
            "properties": {"bundle_json": {"type": "string"}},
            "required": ["bundle_json"],
        },
    },
    {
        "name": "validate_egypt_eda_gtin14",
        "description": "Validate an Egyptian Drug Authority (EDA) GS1 GTIN-14 medication barcode and check digit.",
        "inputSchema": {
            "type": "object",
            "properties": {"gtin": {"type": "string"}},
            "required": ["gtin"],
        },
    },
    {
        "name": "generate_sample_egypt_uhis_bundle",
        "description": "Generate a compliant Egypt UHIA & Nabd Masr Chest X-Ray HL7 FHIR R4 Bundle.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def handle_rpc(req: dict[str, Any]) -> dict[str, Any] | None:
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}
    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "nbrain-egypt-uhis-mcp", "version": "1.0.0"},
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "decode_egypt_14digit_national_id":
                res = decode_egypt_national_id(args["national_id"], strict_checksum=bool(args.get("strict_checksum", True)))
            elif name == "validate_egypt_uhis_gahar_fhir_bundle":
                res = validate_uhis_fhir_bundle(args["bundle_json"])
            elif name == "validate_egypt_eda_gtin14":
                res = validate_eda_gtin14(args["gtin"])
            elif name == "generate_sample_egypt_uhis_bundle":
                res = build_sample_uhis_fhir_bundle()
            else:
                raise ValueError(f"Unknown tool: {name}")
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False)}]},
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"isError": True, "content": [{"type": "text", "text": str(exc)}]},
            }
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> None:
    for line in sys.stdin:
        if line.strip():
            resp = handle_rpc(json.loads(line))
            if resp is not None:
                sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
                sys.stdout.flush()


if __name__ == "__main__":
    main()
