import evals
import evals.adapters
import evals.framework


def test_packages_import():
    assert evals.__name__ == "evals"
    assert evals.framework.__name__ == "evals.framework"
    assert evals.adapters.__name__ == "evals.adapters"
