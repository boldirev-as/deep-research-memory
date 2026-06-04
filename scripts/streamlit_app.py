"""Stable Streamlit entrypoint that executes the UI file on every rerun."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

UI_FILE = ROOT / "app" / "ui" / "app.py"
code = compile(UI_FILE.read_text(), str(UI_FILE), "exec")
namespace = {"__file__": str(UI_FILE), "__name__": "__streamlit_ui__", "__package__": None}
exec(code, namespace)
