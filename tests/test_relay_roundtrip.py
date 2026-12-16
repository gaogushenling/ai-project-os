"""Check the offline Python-to-Node example against its published transcript."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class RelayRoundtripTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Optional relay reader needs Node.js")
    def test_local_edit_and_newest_evidence(self):
        script = ROOT / "examples" / "relay-roundtrip.py"
        process = subprocess.run([sys.executable, "-B", str(script)], capture_output=True,
                                 check=True, timeout=120)
        self.assertEqual(json.loads(script.with_suffix(".json").read_bytes()),
                         json.loads(process.stdout))
