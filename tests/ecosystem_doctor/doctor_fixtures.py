"""Permission-inheriting test directories confined to the EDOC1 scratch root."""
import shutil
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4


@contextmanager
def fixture():
    path = Path(__file__).resolve().parents[2] / ".edoc1-tmp" / uuid4().hex
    path.mkdir(parents=True)
    try:
        yield path
    finally:
        shutil.rmtree(path)
