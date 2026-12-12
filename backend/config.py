"""Read a private key file without loading it into the environment."""
from pathlib import Path
import os
import stat

def private_directory(path):
    path = Path(path)
    if not path.is_absolute():
        raise ValueError("Private path must be absolute")
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("Private directory must belong to current user and have mode 0700")
    return path

def read_key(path):
    path = Path(path)
    private_directory(path.parent)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("Key file must be private")
        raw = stream.read(4097)
    if len(raw) > 4096:
        raise ValueError("Invalid key length")
    key = raw.strip()
    if not key or any(c < 33 or c > 126 for c in key):
        raise ValueError("Invalid key format")
    return key.decode("ascii")
