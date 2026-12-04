"""DB_PATH 环境变量覆盖与 connect 路径。"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import db


class DbPathTests(unittest.TestCase):
    def test_env_db_path_is_used_in_subprocess(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "custom.db"
            env = dict(os.environ, DB_PATH=str(target))
            output = subprocess.check_output(
                [sys.executable, "-c", "import db; print(db.DB_PATH)"],
                cwd=str(Path(__file__).resolve().parent.parent),
                env=env,
            ).decode().strip()
        self.assertEqual(output, str(target.resolve()))

    def test_connect_creates_parent_and_uses_module_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "app.db"
            with patch.object(db, "DB_PATH", target):
                conn = db.connect()
                try:
                    conn.executescript(db.SCHEMA)
                    conn.commit()
                    row = conn.execute(
                        "SELECT name FROM sqlite_master "
                        "WHERE type='table' AND name='users'"
                    ).fetchone()
                finally:
                    conn.close()
            self.assertTrue(target.exists())
            self.assertIsNotNone(row)


if __name__ == "__main__":
    unittest.main()