"""XSS : le rendu Markdown de l'interface n'émet que des balises sûres (charges dans tests/js/xss_markdown.js)."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_markdown_neutralise_les_charges_xss():
    r = subprocess.run(["node", str(ROOT / "tests" / "js" / "xss_markdown.js"), str(ROOT / "apps" / "api" / "static" / "app.js")],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
