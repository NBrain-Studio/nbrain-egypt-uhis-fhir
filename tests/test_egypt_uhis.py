import json
import unittest

from nbrain_egypt_uhis_fhir import (
    build_sample_uhis_fhir_bundle,
    decode_egypt_national_id,
    generate_valid_egypt_national_id,
    validate_eda_gtin14,
    validate_uhis_fhir_bundle,
)
from nbrain_egypt_uhis_fhir.mcp_server import handle_rpc


class TestEgyptUhisFhir(unittest.TestCase):
    def test_national_id_decode_and_arabic_digits(self):
        nid = generate_valid_egypt_national_id("2980224010153")
        res = decode_egypt_national_id(nid)
        self.assertTrue(res["valid"])
        self.assertEqual(res["birth_date"], "1998-02-24")
        self.assertEqual(res["governorate_en"], "Cairo")
        self.assertEqual(res["gender"], "male")

        arabic_nid = nid.translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
        self.assertTrue(decode_egypt_national_id(arabic_nid)["valid"])

    def test_rejects_bad_leap_year_and_governorate(self):
        bad_leap = generate_valid_egypt_national_id("2990229010153")
        self.assertFalse(decode_egypt_national_id(bad_leap)["valid"])
        bad_gov = generate_valid_egypt_national_id("2980512990153")
        self.assertFalse(decode_egypt_national_id(bad_gov)["valid"])

    def test_eda_gtin14_check_digit(self):
        self.assertTrue(validate_eda_gtin14("06221004589122")["valid"])
        self.assertTrue(validate_eda_gtin14("06221004589122")["egypt_gs1_prefix"])
        self.assertFalse(validate_eda_gtin14("06221004589129")["valid"])

    def test_valid_and_invalid_uhis_bundle(self):
        b = build_sample_uhis_fhir_bundle(critical_cxr=True)
        # Ensure sample EDA GTIN has exact check digit
        gtin_info = validate_eda_gtin14("06221004589120")
        valid_gtin = "0622100458912" + str(gtin_info["expected_check_digit"])
        b["entry"][2]["resource"]["item"][1]["productOrService"]["coding"][0]["code"] = valid_gtin
        res = validate_uhis_fhir_bundle(b)
        self.assertTrue(res["valid"], res["errors"])
        self.assertEqual(res["summary"]["reconciled_total_egp"], "721.00")

        # Remove GAHAR readback timestamp -> must fail NSR.02
        b["entry"][1]["resource"]["extension"] = [b["entry"][1]["resource"]["extension"][0]]
        res2 = validate_uhis_fhir_bundle(b)
        self.assertFalse(res2["valid"])
        self.assertTrue(any("GAHAR" in e for e in res2["errors"]))

    def test_float_monetary_rejected(self):
        b = build_sample_uhis_fhir_bundle()
        b["entry"][2]["resource"]["total"]["value"] = 721.0
        with self.assertRaises(TypeError):
            validate_uhis_fhir_bundle(b)

    def test_mcp_rpc_roundtrip(self):
        nid = generate_valid_egypt_national_id("3011006210482")
        out = handle_rpc({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "decode_egypt_14digit_national_id", "arguments": {"national_id": nid}},
        })
        parsed = json.loads(out["result"]["content"][0]["text"])
        self.assertTrue(parsed["valid"])
        self.assertEqual(parsed["governorate_en"], "Giza")
        self.assertEqual(parsed["gender"], "female")


if __name__ == "__main__":
    unittest.main()
