from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .validator import (
    build_sample_uhis_fhir_bundle,
    decode_egypt_national_id,
    validate_eda_gtin14,
    validate_uhis_fhir_bundle,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="nbrain-egypt-uhis", description="Egypt UHIA/GAHAR FHIR R4 & National ID CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_nid = sub.add_parser("national-id")
    p_nid.add_argument("nid")

    p_gtin = sub.add_parser("eda-gtin")
    p_gtin.add_argument("gtin")

    p_val = sub.add_parser("validate")
    p_val.add_argument("bundle")

    sub.add_parser("sample")

    args = parser.parse_args(argv)
    if args.cmd == "national-id":
        res = decode_egypt_national_id(args.nid)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["valid"] else 1
    if args.cmd == "eda-gtin":
        res = validate_eda_gtin14(args.gtin)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["valid"] else 1
    if args.cmd == "validate":
        p = Path(args.bundle)
        raw = p.read_text(encoding="utf-8") if p.exists() else args.bundle
        res = validate_uhis_fhir_bundle(raw)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["valid"] else 1
    if args.cmd == "sample":
        print(json.dumps(build_sample_uhis_fhir_bundle(), ensure_ascii=False, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
