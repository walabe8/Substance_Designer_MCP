import os
import tempfile
import unittest
from unittest import mock

from tests import _support  # noqa: F401
from sd_mcp import cli


class Installer(unittest.TestCase):
    def test_payload_is_complete(self):
        for name in ("__init__.py", "server.py", "handlers.py"):
            self.assertTrue((cli.PAYLOAD / name).is_file(), name)

    def test_install_copies_plugin_and_is_repeatable(self):
        with tempfile.TemporaryDirectory() as d:
            args = mock.Mock(plugins_dir=d, dry_run=False)
            cli.bridge_install(args)
            dest = os.path.join(d, cli.PLUGIN)
            self.assertTrue(os.path.isfile(os.path.join(dest, "handlers.py")))
            cli.bridge_install(args)  # overwrite in place must not fail
            self.assertFalse(os.path.exists(os.path.join(dest, "__pycache__")))

    def test_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            cli.bridge_install(mock.Mock(plugins_dir=d, dry_run=True))
            self.assertEqual(os.listdir(d), [])

    def test_no_plugin_folder_is_a_clear_exit(self):
        with mock.patch.object(cli, "candidate_dirs", return_value=[cli.Path("/definitely/not/here")]):
            with self.assertRaises(SystemExit) as cm:
                cli.pick_dir(None)
        self.assertIn("No Designer plugin folder", str(cm.exception))

    def test_several_plugin_folders_must_be_chosen(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            with mock.patch.object(cli, "candidate_dirs", return_value=[cli.Path(a), cli.Path(b)]):
                with self.assertRaises(SystemExit) as cm:
                    cli.pick_dir(None)
        self.assertIn("--plugins-dir", str(cm.exception))

    def test_explicit_dir_wins(self):
        self.assertEqual(str(cli.pick_dir("/x/y")), str(cli.Path("/x/y")))


if __name__ == "__main__":
    unittest.main()
