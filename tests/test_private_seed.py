import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from archive_store import Store, verify_database


class PrivateSeedTests(unittest.TestCase):
    def test_seed_verifies_backup_and_never_overwrites_destination(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            store = Store(root / 'source/archive.sqlite')
            backup = store.backup(root / 'backup')
            store.close()
            command = [sys.executable, str(ROOT / 'scripts/prepare_private_state.py'), str(backup), str(root / 'seed')]
            self.assertEqual(subprocess.run(command, capture_output=True, check=False).returncode, 0)
            verify_database(root / 'seed/archive.sqlite')
            self.assertNotEqual(subprocess.run(command, capture_output=True, check=False).returncode, 0)


if __name__ == '__main__':
    unittest.main()
