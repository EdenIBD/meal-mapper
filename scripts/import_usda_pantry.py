#!/usr/bin/env python3
"""Import the committed USDA pantry fixture into local Neo4j."""
from pathlib import Path
from foodgraph.config import Settings
from foodgraph.graph import open_driver, verify_runtime
from foodgraph.usda_pantry import import_usda_pantry, load_usda_pantry_bundle

ROOT = Path(__file__).resolve().parents[1]
settings = Settings.from_env(ROOT)
rows, manifest = load_usda_pantry_bundle(ROOT / "data/usda_pantry")
with open_driver(settings) as driver:
    verify_runtime(driver, settings.database)
    print(import_usda_pantry(driver, settings.database, rows, manifest))
