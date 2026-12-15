"""Write the public and server template catalogues from the deck engine.

The engine's theme definitions are the single source of truth; previews themselves are
rendered by `scripts/render_deck_previews.py`.
"""
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.prototype import native_presentations as engine  # noqa: E402

PUBLIC = ROOT / 'public' / 'presentation-templates' / 'catalog.json'
SERVER = ROOT / 'app' / 'prototype' / 'assets' / 'native-template-catalog.json'


def main():
    catalog = engine.catalog()
    payload = json.dumps(catalog, ensure_ascii=False, indent=1)
    PUBLIC.parent.mkdir(parents=True, exist_ok=True)
    PUBLIC.write_text(payload)
    SERVER.write_text(payload)
    print('catalog:', len(catalog), 'templates')


if __name__ == '__main__':
    main()
