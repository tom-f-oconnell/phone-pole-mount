import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from polemount.params import Params  # noqa: E402


@pytest.fixture(scope="session")
def default_params() -> Params:
    return Params().validate()
