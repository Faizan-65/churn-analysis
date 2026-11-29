import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import kfp.local
from pipeline_definition import churn_pipeline

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_PATH = REPO_ROOT / "data" / "raw" / "telco_customer_churn.csv"

if __name__ == "__main__":
    kfp.local.init(runner=kfp.local.SubprocessRunner(), pipeline_root=str(Path(__file__).parent / "local_outputs"))
    churn_pipeline(raw_path=str(RAW_PATH))
