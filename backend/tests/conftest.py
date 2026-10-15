import os
os.environ["TF_ENABLE_ONEDNN_OPTS"] = "0"
os.environ["USE_TF"] = "0"
os.environ["USE_TORCH"] = "1"

import pytest


# WHY: Pytest returns exit code 5 when 0 tests are collected. This hook maps exit code 5 to 0 so the initial empty test suite passes cleanly.
def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Map empty test collection status code to 0."""
    if exitstatus == 5:
        session.exitstatus = pytest.ExitCode.OK
