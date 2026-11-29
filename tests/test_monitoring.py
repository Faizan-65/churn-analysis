import numpy as np
import pandas as pd

from src.monitoring.monitor import check_drift

_rng = np.random.default_rng(0)
_REFERENCE = pd.DataFrame(
    {
        "tenure": _rng.normal(30, 5, 300),
        "MonthlyCharges": _rng.normal(70, 10, 300),
    }
)


def test_check_drift_detects_shift():
    shifted = pd.DataFrame(
        {
            "tenure": _rng.normal(5, 5, 300),
            "MonthlyCharges": _rng.normal(150, 10, 300),
        }
    )
    result = check_drift(_REFERENCE, shifted)
    assert result["tenure"] is True
    assert result["MonthlyCharges"] is True


def test_check_drift_no_shift():
    same = pd.DataFrame(
        {
            "tenure": _rng.normal(30, 5, 300),
            "MonthlyCharges": _rng.normal(70, 10, 300),
        }
    )
    result = check_drift(_REFERENCE, same)
    assert result["tenure"] is False
    assert result["MonthlyCharges"] is False
