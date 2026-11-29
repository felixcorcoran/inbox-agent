"""Vercel entry point: Vercel serves the ASGI `app` found in this file.

The package lives in `backend/`, which Vercel bundles through `includeFiles`
in vercel.json; it is put on the import path here.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from inbox_api.main import app

__all__ = ["app"]
