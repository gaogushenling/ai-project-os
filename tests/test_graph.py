"""Exercise CodeGraph compatibility without installing a client or touching a user's index."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import graph


class GraphTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve() / "sample #1"
        self.db = self.root / graph.INDEX
        self.db.parent.mkdir(parents=True)

    def seed(self):
        with closing(sqlite3.connect(self.db)) as conn:
            conn.executescript("""
                CREATE TABLE files(path TEXT, content_hash TEXT);
                CREATE TABLE nodes(id INTEGER, name TEXT, file_path TEXT, start_line INTEGER);
                CREATE TABLE edges(source INTEGER, target INTEGER, kind TEXT);
                INSERT INTO nodes VALUES (1,'total','calc.py',2),(2,'cart','ui.py',3),
                  (3,'rate','tax.py',1),(4,'other','calc.py',9);
                INSERT INTO edges VALUES (2,1,'calls'),(1,3,'imports'),(4,1,'calls'),(4,2,'references');
            """)
            for file in ("calc.py", "ui.py", "tax.py"):
                raw = file.encode()
                (self.root / file).write_bytes(raw)
                conn.execute("INSERT INTO files VALUES (?,?)", (file, sha256(raw).hexdigest()))
            conn.commit()

    def invoke(self, *args, code=0):
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/aios.py"), "graph",
                                 "--target", str(self.root), "--file", "calc.py", *args],
                                capture_output=True, timeout=20)
        self.assertEqual(code, result.returncode, result.stderr)
        return json.loads(result.stdout) if result.stdout else None

    def test_symbol_and_directions_without_side_effects(self):
        self.seed()
        before = self.db.read_bytes(), self.db.stat().st_mtime_ns
        result = self.invoke("--symbol", "total", "--strict")
        self.assertEqual(("matched", True), (result["status"], result["advisory_only"]))
        self.assertEqual(["ui.py"], [row["file"] for row in result["incoming"]])
        self.assertEqual(["tax.py"], [row["file"] for row in result["outgoing"]])
        self.assertEqual("no_match", self.invoke("--symbol", "' OR 1=1 --")["reason"])
        self.assertEqual(before, (self.db.read_bytes(), self.db.stat().st_mtime_ns))
        self.assertEqual([self.db], list(self.db.parent.iterdir()))

    def test_stale_peer_stale_target_and_truncation_are_visible(self):
        self.seed()
        self.assertTrue(self.invoke("--limit", "1", "--strict", code=1)["truncated"])
        (self.root / "ui.py").write_bytes(b"edited")
        result = self.invoke("--strict", code=1)
        self.assertEqual("changed", result["incoming"][0]["input"])
        self.assertEqual(("review", "matched"), (result["status"], result["input"]))
        (self.root / "calc.py").write_bytes(b"edited")
        self.assertEqual("changed", self.invoke("--strict", code=1)["input"])

    def test_no_index_unsupported_view_and_busy_index(self):
        self.assertEqual("not_indexed", self.invoke("--strict", code=1)["reason"])
        self.assertFalse(self.db.exists())
        self.seed()
        with closing(sqlite3.connect(self.db)) as conn:
            conn.executescript("DROP TABLE files; CREATE VIEW files AS SELECT 'bad' AS path;")
        self.assertEqual("unsupported_schema", self.invoke()["reason"])
        Path(str(self.db) + "-wal").write_bytes(b"busy")
        self.assertEqual("index_busy", self.invoke()["reason"])

    def test_ambiguous_index_hash_is_not_a_match(self):
        self.seed()
        with closing(sqlite3.connect(self.db)) as conn:
            conn.execute("INSERT INTO files VALUES (?,?)", ("calc.py", "0" * 64))
            conn.commit()
        self.assertEqual("unknown", self.invoke("--strict", code=1)["input"])

    def test_bad_paths_are_not_returned(self):
        self.seed()
        with closing(sqlite3.connect(self.db)) as conn:
            conn.execute("UPDATE nodes SET file_path='../outside' WHERE id=2")
            conn.commit()
        result = self.invoke("--strict", code=1)
        self.assertEqual(2, result["omitted"])
        self.assertNotIn("outside", json.dumps(result))
        with self.assertRaises(ValueError):
            graph.inspect(self.root, "../outside")
        self.invoke("--limit", "1000", code=2)
