"""Permission-inheriting test directories under the ignored scratch directory."""
import shutil
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4


@contextmanager
def fixture():
    path = Path(__file__).resolve().parents[2] / "scratch" / uuid4().hex
    path.mkdir(parents=True)
    try:
        yield path
    finally:
        shutil.rmtree(path)
