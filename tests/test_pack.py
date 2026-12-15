import tempfile
import unittest
import zipfile
from pathlib import Path

from kings_tower.pack import PackError, assert_zip, write_zip


def _tree(root: Path) -> None:
    (root / "install.sh").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    (root / "install.sh").chmod(0o755)
    (root / "kings_tower").mkdir()
    (root / "kings_tower" / "cli.py").write_text("print('ok')\n", encoding="utf-8")
    (root / ".env").write_text("TASTYTRADE_CLIENT_SECRET=nope\n", encoding="utf-8")
    (root / ".git").mkdir()
    (root / ".git" / "config").write_text("[core]\n", encoding="utf-8")
    (root / ".venv" / "bin").mkdir(parents=True)
    (root / ".venv" / "bin" / "python").write_text("", encoding="utf-8")
    (root / "__pycache__").mkdir()
    (root / "__pycache__" / "cli.cpython-312.pyc").write_bytes(b"pyc")


class PackTests(unittest.TestCase):
    def test_zip_has_one_top_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "src"
            root.mkdir()
            _tree(root)
            dest = Path(tmp) / "kings-tower.zip"
            write_zip(root, dest)
            names = zipfile.ZipFile(dest).namelist()
            self.assertTrue(names)
            self.assertTrue(all(name.startswith("kings-tower/") for name in names))
            self.assertIn("kings-tower/install.sh", names)
            self.assertIn("kings-tower/kings_tower/cli.py", names)
            self.assertNotIn("install.sh", names)
            self.assertFalse(any(name.endswith(".env") or "/.git/" in name or "/.venv/" in name for name in names))
            info = zipfile.ZipFile(dest).getinfo("kings-tower/install.sh")
            self.assertTrue(info.external_attr >> 16 & 0o111)

    def test_flat_zip_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "flat.zip"
            with zipfile.ZipFile(dest, "w") as archive:
                archive.writestr("install.sh", "#!/bin/sh\n")
                archive.writestr("kings_tower/cli.py", "print('ok')\n")
            with self.assertRaises(PackError):
                assert_zip(dest)

    def test_home_unzip_lands_in_kings_tower(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "src"
            home = Path(tmp) / "home"
            root.mkdir()
            home.mkdir()
            _tree(root)
            dest = home / "kings-tower.zip"
            write_zip(root, dest)
            with zipfile.ZipFile(dest) as archive:
                archive.extractall(home)
            self.assertTrue((home / "kings-tower" / "install.sh").is_file())
            spilled = [path.name for path in home.iterdir() if path.name not in {"kings-tower", "kings-tower.zip"}]
            self.assertEqual(spilled, [])


    def test_uninstall_leaves_config_and_install_keeps_it(self):
        root = Path(__file__).resolve().parent.parent
        uninstall = (root / "uninstall.sh").read_text(encoding="utf-8")
        install = (root / "install.sh").read_text(encoding="utf-8")
        self.assertNotIn("rm -f ${HOME}/.config/kings-tower/config.json", uninstall)
        self.assertNotIn("rm -rf ${HOME}/.config/kings-tower", uninstall)
        self.assertIn("config.json", install)
        self.assertIn("kings_call_home", install)

    def test_proof_folder_and_zips_are_ignored(self):
        text = (Path(__file__).resolve().parent.parent / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("verify-out/", text)
        self.assertIn("*.zip", text)


if __name__ == "__main__":
    unittest.main()
