import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from foodgraph.usda_pantry import USDAPantryError, load_usda_pantry_bundle


class USDAPantryTests(unittest.TestCase):
    def test_loads_hashed_fixture(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            raw = b'[{"id":"usda:1","ingredient":"chicken","fdc_id":1,"source_url":"https://fdc.example/1","nutriments":{},"status":"resolved"}]\n'
            (root / "ingredients.json").write_bytes(raw)
            (root / "manifest.json").write_text(json.dumps({"captured_at": "2026-07-24T00:00:00Z", "fixture": {"sha256": hashlib.sha256(raw).hexdigest(), "record_count": 1, "bytes": len(raw)}}))
            rows, _ = load_usda_pantry_bundle(root)
            self.assertEqual(rows[0]["fdc_id"], 1)

    def test_rejects_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "ingredients.json").write_text("[]\n")
            (root / "manifest.json").write_text('{"fixture":{"sha256":"bad","record_count":0}}')
            with self.assertRaises(USDAPantryError):
                load_usda_pantry_bundle(root)
