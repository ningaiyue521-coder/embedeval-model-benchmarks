"""Resolve the maintained CLI even when the desktop app prepends its old CLI."""
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch

import batch_runner


class ExecutableResolutionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='codex-resolution-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.desktop = self.root / 'desktop' / 'codex.exe'
        self.desktop.parent.mkdir()
        self.desktop.write_bytes(b'not executed')
        self.standalone = self.root / 'Programs' / 'OpenAI' / 'Codex' / 'bin' / 'codex.exe'

    def install_standalone(self):
        self.standalone.parent.mkdir(parents=True)
        self.standalone.write_bytes(b'not executed')

    @unittest.skipUnless(os.name == 'nt', 'Windows standalone installation')
    def test_standalone_wins_over_old_desktop_path(self):
        self.install_standalone()
        with patch.dict(batch_runner.os.environ, {'LOCALAPPDATA': str(self.root)}), \
                patch.object(batch_runner.shutil, 'which', return_value=str(self.desktop)):
            self.assertEqual(batch_runner.executable(), str(self.standalone.resolve()))

    def test_explicit_version_remains_pinned(self):
        self.install_standalone()
        with patch.dict(batch_runner.os.environ, {'LOCALAPPDATA': str(self.root)}):
            self.assertEqual(batch_runner.executable(str(self.desktop)), str(self.desktop.resolve()))

    def test_path_fallback_without_standalone_install(self):
        with patch.dict(batch_runner.os.environ, {'LOCALAPPDATA': str(self.root)}), \
                patch.object(batch_runner.shutil, 'which', return_value=str(self.desktop)):
            self.assertEqual(batch_runner.executable(), str(self.desktop))


if __name__ == '__main__':
    unittest.main()
