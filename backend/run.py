"""Cross-platform backend launcher that works from any working directory."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import sys

import uvicorn

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

env_path = BACKEND_DIR / ".env"
example_path = BACKEND_DIR / ".env.example"
if not env_path.exists() and example_path.exists():
    shutil.copyfile(example_path, env_path)
    print(f"Created {env_path} from .env.example. Add your API key there when ready.")

if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    reload_enabled = os.environ.get("RELOAD", "true").lower() in {"1", "true", "yes"}
    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        reload=reload_enabled,
        app_dir=str(BACKEND_DIR),
    )
