"""Results kept in work/cache/ between runs, under a name that changes with everything they were made from: the tools and
fonts, the library versions and the inputs. A build redoes only what changed. The folder may be deleted any time."""
import functools
import hashlib
import os
import tempfile
from pathlib import Path

import numpy as np
import PIL

REPO = Path(__file__).resolve().parent.parent
CACHE = REPO / "work/cache"


@functools.lru_cache(maxsize=None)
def _tools():
    used = [*(REPO / "tools" / f"{n}.py" for n in ("letter", "gfx", "insert", "nitro", "kept")),
            *sorted((REPO / "fonts").glob("*.ttf")), REPO / "script/textures.tsv"]
    return "".join(hashlib.sha1(p.read_bytes()).hexdigest() for p in used) + f"{np.__version__} {PIL.__version__}"


def path(kind, *parts):
    """The file for the result of these inputs: bytes, arrays, and whatever has an exact repr()."""
    key = hashlib.sha1(_tools().encode())
    for part in parts:
        if isinstance(part, np.ndarray):
            part = f"{part.dtype} {part.shape} ".encode() + part.tobytes()
        elif not isinstance(part, bytes):
            part = repr(part).encode()
        key.update(b"%d:" % len(part) + part)
    return CACHE / kind / f"{key.hexdigest()}.npz"


def load(file):
    """{name: array} as saved, None if there is nothing."""
    if not file.exists():
        return None
    with np.load(file) as f:
        return {name: f[name] for name in f.files}


def save(file, **arrays):
    file.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=file.parent, suffix=".tmp", delete=False) as f:
        np.savez_compressed(f, **arrays)
    try:
        os.replace(f.name, file)  # another process may have written or opened the same one
    except OSError:
        os.unlink(f.name)
