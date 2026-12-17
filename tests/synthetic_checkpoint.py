"""Private per-class checkpoints for closed synthetic ledger histories."""
from hashlib import sha256
from pathlib import Path
from shutil import copytree
import stat
from tempfile import TemporaryDirectory


def _fixture_manifest(root):
    # The closed synthetic checkpoint is flat and must have no SQLite sidecars.
    if stat.S_IMODE(root.lstat().st_mode) != 0o700:
        raise AssertionError("fixture_directory_permissions")
    manifest = {}
    for path in root.iterdir():
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or stat.S_IMODE(info.st_mode) != 0o600
                or path.name.endswith(("-wal", "-shm", "-journal"))):
            raise AssertionError("unsafe_fixture_file")
        manifest[path.name] = sha256(path.read_bytes()).digest()
    return manifest


class SyntheticCheckpointMixin:
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        temp = TemporaryDirectory(prefix="ine-eighth-draft-")
        cls.addClassCleanup(temp.cleanup)
        cls.template = Path(temp.name)
        cls.fixture_builder(cls.template)
        cls.manifest = _fixture_manifest(cls.template)
        cls.addClassCleanup(cls._verify_template)

    @classmethod
    def _verify_template(cls):
        if _fixture_manifest(cls.template) != cls.manifest:
            raise AssertionError("fixture_template_changed")

    def setUp(self):
        super().setUp()
        temp = TemporaryDirectory(prefix="ine-eighth-draft-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        copytree(self.template, self.root, dirs_exist_ok=True, symlinks=True)
        self.assertEqual(_fixture_manifest(self.root), self.manifest)
        for name in self.manifest:
            self.assertFalse((self.root / name).samefile(self.template / name))
