"""Print the API's OpenAPI document, the contract the TypeScript client is generated from.

    uv run python backend/export_openapi.py > lib/api/openapi.json

Needs no database: building the app does not connect.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from inbox_api.main import create_app

if __name__ == "__main__":
    json.dump(create_app().openapi(), sys.stdout, indent=2, sort_keys=True, ensure_ascii=False)
    sys.stdout.write("\n")
