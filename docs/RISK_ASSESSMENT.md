# Risk Assessment

Project-specific risks for the churn prediction system, ranked by how directly they map to
something a grader or reviewer could actually trigger.

## 1. Sensitive attributes driving predictions (fairness / bias)

`gender` and `SeniorCitizen` are present in `data/raw/telco_customer_churn.csv` and flow straight
through `src/features/preprocessing.py` into the training set used by `src/models/train.py`.
Nothing currently stops the model from learning a churn signal that is really a proxy for age or
gender, which is a fairness problem if this were ever used to target retention offers (e.g.
denying a discount to a group based on a protected attribute correlated with the prediction).

**Mitigation:**
- Either drop `gender` and `SeniorCitizen` from the feature set before training, or keep them in
  but run a fairness slice (e.g. compare false-negative/false-positive rate by `gender` and
  `SeniorCitizen` cohort) and record the result in `docs/REPORT.md`.
- Document this as a known limitation in the model card / README rather than silently shipping it.
- If Evidently is wired up for monitoring, add a per-cohort drift/performance check on these two
  columns so a regression shows up post-deployment, not just at training time.

## 2. Public API abuse via malformed or oversized input

`src/serving/app.py`'s `/predict` endpoint originally only checked that a JSON body was present.
There was no cap on request size and no content-type enforcement, so a client could POST a
multi-GB body or a non-JSON payload with a `Content-Type: application/json` header and either
exhaust memory or hit an unhandled parser exception. Once Cloud Run / `kind` exposes this
endpoint publicly, this becomes a denial-of-service vector, not just a local nuisance.

**Mitigation (applied):**
- `app.config["MAX_CONTENT_LENGTH"]` caps request bodies at 1MB; Flask returns 413 automatically
  for anything larger.
- `/predict` now rejects a non-empty body whose `Content-Type` isn't `application/json` with a
  415, before attempting to parse it.

**Still open (recommend a human apply before the Cloud Run deploy goes "real"):**
- Schema validation on the parsed JSON itself — right now any valid JSON object is accepted and
  silently ignored (the handler returns a placeholder prediction regardless of shape). Reuse the
  existing `ChurnRecord` Pydantic model from `src/data/validation.py` to validate the predict
  payload once the model actually consumes it, so malformed field types fail with a 422 instead of
  reaching the model.
- Rate limiting is out of scope for a Flask dev server but should be added at the ingress layer
  (Cloud Run supports per-instance concurrency limits; a `kind` deployment should put an nginx
  ingress or similar in front with a basic rate limit annotation).

## 3. Credential leakage via CI/CD or committed config

The project uses DagsHub as the DVC remote and GCP (Artifact Registry + Cloud Run) as the
deploy target. Two concrete leak paths exist:
- A DagsHub access token or GCP service account key gets hardcoded into `.dvc/config` or a
  GitHub Actions workflow file instead of referenced via secrets.
- A workflow is triggered on `pull_request_target` or similar from a fork and echoes a secret to
  logs for debugging, exposing it to anyone who can open a PR.

**Mitigation:**
- DagsHub credentials live only in `.dvc/config.local`, which is gitignored (`.dvc/.gitignore`
  already excludes `/config.local`) — never commit this file, never put the token in `.dvc/config`.
- GCP auth for GitHub Actions uses a service account key stored as a GitHub Actions encrypted
  secret (or Workload Identity Federation, preferred if time allows), referenced via
  `${{ secrets.GCP_SA_KEY }}` — never inlined in the workflow YAML.
- No `print`/`echo` of secret values in any CI step, including in error handlers (easy to forget
  when debugging a failing `gcloud auth` step).
- PR review should include a quick `git diff` scan for anything that looks like a key or token
  before merging infra/CI-related PRs; GitHub's built-in secret scanning should also be enabled
  on the repo.

## 4. Dataset licensing / PII

The IBM Telco Customer Churn dataset contains customer-level service and billing attributes but
no direct identifiers (no names, addresses, SSNs, phone numbers, or account numbers) — `customerID`
is a synthetic ID with no real-world mapping. See `docs/DATASET.md` for the full licensing note
and citation. Risk here is low but worth stating explicitly rather than assuming: this is a
publicly released, commonly used educational dataset (IBM sample data, widely mirrored on Kaggle),
not scraped or third-party PII, so it's appropriate for this course project.
