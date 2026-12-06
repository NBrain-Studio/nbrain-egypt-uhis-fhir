from __future__ import annotations

import datetime
import json
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

EGYPT_GOVERNORATES: dict[str, tuple[str, str]] = {
    "01": ("القاهرة", "Cairo"),
    "02": ("الإسكندرية", "Alexandria"),
    "03": ("بورسعيد", "Port Said"),
    "04": ("السويس", "Suez"),
    "11": ("دمياط", "Damietta"),
    "12": ("الدقهلية", "Dakahlia"),
    "13": ("الشرقية", "Sharqia"),
    "14": ("القليوبية", "Qalyubia"),
    "15": ("كفر الشيخ", "Kafr El-Sheikh"),
    "16": ("الغربية", "Gharbia"),
    "17": ("المنوفية", "Monufia"),
    "18": ("البحيرة", "Beheira"),
    "19": ("الإسماعيلية", "Ismailia"),
    "21": ("الجيزة", "Giza"),
    "22": ("بني سويف", "Beni Suef"),
    "23": ("الفيوم", "Fayoum"),
    "24": ("المنيا", "Minya"),
    "25": ("أسيوط", "Asyut"),
    "26": ("سوهاج", "Sohag"),
    "27": ("قنا", "Qena"),
    "28": ("أسوان", "Aswan"),
    "29": ("الأقصر", "Luxor"),
    "31": ("البحر الأحمر", "Red Sea"),
    "32": ("الوادي الجديد", "New Valley"),
    "33": ("مطروح", "Matrouh"),
    "34": ("شمال سيناء", "North Sinai"),
    "35": ("جنوب سيناء", "South Sinai"),
    "88": ("خارج الجمهورية", "Born Abroad"),
}

WEIGHTS_13 = (2, 7, 6, 5, 4, 3, 2, 7, 6, 5, 4, 3, 2)


def _norm_digits(raw: str) -> str:
    return "".join(ch for ch in str(raw).translate(ARABIC_DIGITS) if ch.isdigit())


def _compute_mod11_check(prefix13: str) -> int:
    total = sum(int(prefix13[i]) * WEIGHTS_13[i] for i in range(13))
    rem = total % 11
    chk = 11 - rem
    return 0 if chk in (10, 11) else chk


def generate_valid_egypt_national_id(prefix13: str = "2990515010193") -> str:
    digits = _norm_digits(prefix13)
    if len(digits) != 13:
        raise ValueError("prefix13 must contain exactly 13 digits")
    return digits + str(_compute_mod11_check(digits))


def decode_egypt_national_id(raw_id: str, *, strict_checksum: bool = True) -> dict[str, Any]:
    digits = _norm_digits(raw_id)
    if len(digits) != 14:
        return {"valid": False, "normalized": digits, "error": "Egyptian National ID must be exactly 14 digits."}

    century_digit = digits[0]
    if century_digit == "2":
        century_base = 1900
    elif century_digit == "3":
        century_base = 2000
    else:
        return {"valid": False, "normalized": digits, "error": "Digit 1 (century) must be 2 (1900s) or 3 (2000s)."}

    year = century_base + int(digits[1:3])
    month = int(digits[3:5])
    day = int(digits[5:7])
    try:
        dob = datetime.date(year, month, day)
    except ValueError as exc:
        return {"valid": False, "normalized": digits, "error": f"Invalid calendar birth date: {exc}"}

    if dob > datetime.date.today():
        return {"valid": False, "normalized": digits, "error": "Birth date cannot be in the future."}

    gov_code = digits[7:9]
    if gov_code not in EGYPT_GOVERNORATES:
        return {"valid": False, "normalized": digits, "error": f"Unrecognized MOI governorate code: {gov_code}"}

    gov_ar, gov_en = EGYPT_GOVERNORATES[gov_code]
    gender_digit = int(digits[12])
    gender_en = "male" if gender_digit % 2 == 1 else "female"
    gender_ar = "ذكر" if gender_en == "male" else "أنثى"

    expected_check = _compute_mod11_check(digits[:13])
    actual_check = int(digits[13])
    checksum_valid = actual_check == expected_check

    is_valid = checksum_valid if strict_checksum else True
    out: dict[str, Any] = {
        "valid": is_valid,
        "structural_valid": True,
        "checksum_valid": checksum_valid,
        "expected_check_digit": expected_check,
        "normalized": digits,
        "birth_date": dob.isoformat(),
        "governorate_code": gov_code,
        "governorate_ar": gov_ar,
        "governorate_en": gov_en,
        "gender": gender_en,
        "gender_ar": gender_ar,
    }
    if not is_valid:
        out["error"] = f"Modulo-11 check digit mismatch: got {actual_check}, expected {expected_check}."
    return out


def validate_eda_gtin14(gtin: str) -> dict[str, Any]:
    digits = _norm_digits(gtin)
    if len(digits) not in (8, 12, 13, 14):
        return {"valid": False, "gtin14": digits, "error": "GS1/EDA GTIN must be 8, 12, 13, or 14 digits."}
    padded = digits.zfill(14)
    total = 0
    for idx in range(13):
        weight = 3 if idx % 2 == 0 else 1
        total += int(padded[idx]) * weight
    expected = (10 - (total % 10)) % 10
    ok = int(padded[13]) == expected
    return {
        "valid": ok,
        "gtin14": padded,
        "egypt_gs1_prefix": padded[1:4] == "622" or padded[0:3] == "622",
        "expected_check_digit": expected,
        "error": None if ok else f"GS1 Modulo-10 check digit mismatch (expected {expected}).",
    }


def _to_egp_decimal(val: Any, field: str) -> Decimal:
    if isinstance(val, float):
        raise TypeError(f"{field} must not be passed as binary float; use str or Decimal.")
    try:
        return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid monetary EGP value in {field}: {val!r}") from exc


def validate_uhis_fhir_bundle(bundle_input: str | dict[str, Any], *, strict_id_checksum: bool = True) -> dict[str, Any]:
    bundle = json.loads(bundle_input) if isinstance(bundle_input, str) else bundle_input
    errors: list[str] = []
    warnings: list[str] = []

    if bundle.get("resourceType") != "Bundle":
        return {"valid": False, "errors": ["Root resourceType must be 'Bundle'."], "warnings": []}

    entries = bundle.get("entry") or []
    resources = [e.get("resource") or {} for e in entries if isinstance(e, dict)]
    by_type: dict[str, list[dict[str, Any]]] = {}
    for r in resources:
        rt = r.get("resourceType", "")
        by_type.setdefault(rt, []).append(r)

    patients = by_type.get("Patient", [])
    if not patients:
        errors.append("Missing Patient resource in Egypt UHIA Bundle.")
    patient_nid = None
    for pat in patients:
        ids = pat.get("identifier") or []
        nid_vals = [
            i.get("value", "")
            for i in ids
            if "national-id" in str(i.get("system", "")).lower() or "moi.gov.eg" in str(i.get("system", "")).lower()
        ]
        if not nid_vals:
            errors.append("Patient missing Egyptian 14-digit National ID (system: http://uhia.gov.eg/identifier/national-id).")
        else:
            dec = decode_egypt_national_id(nid_vals[0], strict_checksum=strict_id_checksum)
            if not dec["valid"]:
                errors.append(f"Invalid Patient Egyptian National ID: {dec.get('error')}")
            else:
                patient_nid = dec

    # GAHAR Critical Radiology Finding check on DiagnosticReport if present
    for dr in by_type.get("DiagnosticReport", []):
        conclusion = str(dr.get("conclusion", ""))
        ext_list = dr.get("extension") or []
        has_critical = any("critical" in str(e.get("url", "")).lower() and e.get("valueBoolean") is True for e in ext_list)
        if has_critical:
            has_readback = any("readback-timestamp" in str(e.get("url", "")).lower() and e.get("valueDateTime") for e in ext_list)
            if not has_readback:
                errors.append("GAHAR NSR.02 violation: Critical DiagnosticReport finding lacks documented readback-timestamp extension.")
        if not conclusion.strip():
            warnings.append("DiagnosticReport conclusion is empty.")

    reconciled_egp = Decimal("0.00")
    claims = by_type.get("Claim", [])
    if not claims:
        errors.append("Missing Claim resource in Egypt UHIA Bundle.")
    for clm in claims:
        total_obj = clm.get("total") or {}
        if total_obj.get("currency") != "EGP":
            errors.append(f"Claim.total.currency must be 'EGP', got {total_obj.get('currency')!r}.")
        items = clm.get("item") or []
        if not items:
            errors.append("Claim.item must contain at least one billable healthcare service or EDA medication.")
        line_sum = Decimal("0.00")
        for it in items:
            qty = Decimal(str((it.get("quantity") or {}).get("value", "1")))
            unit_val = (it.get("unitPrice") or {}).get("value")
            net_val = (it.get("net") or {}).get("value")
            if unit_val is None or net_val is None:
                errors.append(f"Claim.item[{it.get('sequence')}] requires string/Decimal unitPrice.value and net.value.")
                continue
            u_dec = _to_egp_decimal(unit_val, "unitPrice.value")
            n_dec = _to_egp_decimal(net_val, "net.value")
            expected_net = (u_dec * qty).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if expected_net != n_dec:
                errors.append(f"Claim.item[{it.get('sequence')}] net {n_dec} != qty*unitPrice {expected_net} EGP.")
            line_sum += n_dec

            for coding in (it.get("productOrService") or {}).get("coding") or []:
                if "eda.mohp.gov.eg" in str(coding.get("system", "")) or "gtin" in str(coding.get("system", "")).lower():
                    gtin_res = validate_eda_gtin14(str(coding.get("code", "")))
                    if not gtin_res["valid"]:
                        errors.append(f"Invalid EDA medication GTIN in Claim.item[{it.get('sequence')}]: {gtin_res['error']}")

        reconciled_egp = line_sum
        if "value" in total_obj:
            declared = _to_egp_decimal(total_obj["value"], "Claim.total.value")
            if declared != line_sum:
                errors.append(f"Claim.total.value ({declared} EGP) != sum of item nets ({line_sum} EGP).")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "summary": {
            "patient_governorate": patient_nid["governorate_en"] if patient_nid else None,
            "reconciled_total_egp": f"{reconciled_egp:.2f}",
            "resource_counts": {k: len(v) for k, v in by_type.items()},
        },
    }


def build_sample_uhis_fhir_bundle(*, critical_cxr: bool = True) -> dict[str, Any]:
    valid_nid = generate_valid_egypt_national_id("2960824010257")
    extensions = [
        {"url": "http://gahar.gov.eg/fhir/StructureDefinition/critical-finding", "valueBoolean": critical_cxr},
    ]
    if critical_cxr:
        extensions.append(
            {
                "url": "http://gahar.gov.eg/fhir/StructureDefinition/readback-timestamp",
                "valueDateTime": "2026-12-06T01:00:00+02:00",
            }
        )
    return {
        "resourceType": "Bundle",
        "type": "collection",
        "entry": [
            {
                "resource": {
                    "resourceType": "Patient",
                    "id": "eg-pat-001",
                    "identifier": [
                        {"system": "http://uhia.gov.eg/identifier/national-id", "value": valid_nid},
                        {"system": "http://uhia.gov.eg/identifier/beneficiary-id", "value": "UHIA-PORTSAID-004918"},
                    ],
                    "name": [{"text": "أحمد محمود السيد"}],
                }
            },
            {
                "resource": {
                    "resourceType": "DiagnosticReport",
                    "id": "nabd-masr-cxr-001",
                    "status": "final",
                    "code": {"coding": [{"system": "http://loinc.org", "code": "36643-5", "display": "XR Chest 2 Views"}]},
                    "conclusion": "Nabd Masr AI (RAD-DINO 518px): Right upper lobe consolidation suggestive of pneumonia; Platt calibrated p=0.94.",
                    "extension": extensions,
                }
            },
            {
                "resource": {
                    "resourceType": "Claim",
                    "id": "uhia-claim-001",
                    "status": "active",
                    "use": "claim",
                    "patient": {"reference": "Patient/eg-pat-001"},
                    "item": [
                        {
                            "sequence": 1,
                            "productOrService": {
                                "coding": [{"system": "http://uhia.gov.eg/coding/services", "code": "RAD-CXR-02"}]
                            },
                            "quantity": {"value": "1"},
                            "unitPrice": {"value": "450.00", "currency": "EGP"},
                            "net": {"value": "450.00", "currency": "EGP"},
                        },
                        {
                            "sequence": 2,
                            "productOrService": {
                                "coding": [{"system": "http://eda.mohp.gov.eg/gtin", "code": "06221004589122"}]
                            },
                            "quantity": {"value": "2"},
                            "unitPrice": {"value": "135.50", "currency": "EGP"},
                            "net": {"value": "271.00", "currency": "EGP"},
                        },
                    ],
                    "total": {"value": "721.00", "currency": "EGP"},
                }
            },
        ],
    }
