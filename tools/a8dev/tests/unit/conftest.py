"""Headless unit tests: nothing here starts an emulator or needs a toolchain."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
os.environ.setdefault("A8_ROOT", str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "a8dev" / "src"))
