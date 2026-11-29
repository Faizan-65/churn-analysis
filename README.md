# MLOps Course Project

## Setup
```
pip install -r requirements.txt
```

## Run tests
```
pytest
```

## Run API
```
python src/serving/app.py
```

## CI/CD

`.github/workflows/ci.yml` runs on every push and pull request to any branch: installs deps, `ruff check .`, `pytest`, then builds the API image from `docker/Dockerfile.api`. Any failing step blocks the rest (quality gate).

`.github/workflows/deploy.yml` runs on push to `main`: re-runs lint+test as a gate, then (if that passes) builds and pushes the image to Google Artifact Registry and deploys it to Cloud Run.

Deploy only works once these repo secrets are set (Settings > Secrets and variables > Actions), no values here:
- `GCP_WORKLOAD_IDENTITY_PROVIDER`
- `GCP_SERVICE_ACCOUNT`
- `GCP_PROJECT_ID`

Everything else (lint, tests, image build/push, Cloud Run deploy config) is automated.
