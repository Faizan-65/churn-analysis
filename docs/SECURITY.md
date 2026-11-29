# Security Notes

## API hardening — `src/serving/app.py`

Before this pass, `/predict` did exactly one check: that `request.get_json(silent=True)`
returned something truthy. Concretely that meant:
- **No payload size limit.** Flask/Werkzeug will buffer whatever the client sends; a large POST
  body could exhaust memory or just tie up a worker for a long time.
- **No content-type enforcement.** Any body, including garbage that happens to parse as JSON,
  was accepted regardless of the `Content-Type` header.
- **No schema validation.** Once the body is truthy JSON, the handler ignores its contents
  entirely (it returns a hardcoded placeholder prediction) — but that's masking the real gap:
  once this endpoint is wired to an actual model, a malformed shape (wrong types, missing
  required fields like `tenure` or `MonthlyCharges`) would reach `model.predict()` directly.

**Applied in this pass** (kept the route contracts identical — same 3 routes, same success-path
response shape, same 400-on-missing-body behavior, verified by `tests/test_api.py`):
- `app.config["MAX_CONTENT_LENGTH"] = 1 * 1024 * 1024` — Flask returns 413 for anything over 1MB
  before it even reaches the handler.
- `/predict` returns 415 if the client sends a non-empty body with a `Content-Type` other than
  `application/json`.

**Recommended, not applied** (would change the predict contract once the endpoint does real
inference, so left for whoever wires up the actual model):
- Validate the parsed JSON against a Pydantic model before calling into the model — the project
  already has `ChurnRecord` in `src/data/validation.py` for training-time validation; a
  `PredictRequest` schema reusing those field constraints (e.g. `TotalCharges` not blank,
  `tenure >= 0`) should gate `/predict` the same way.
- Rate limiting — not something to bolt onto a Flask dev server; handle it at the ingress
  (Cloud Run max concurrency / a `kind` ingress annotation) rather than in app code.
- No auth currently exists on any endpoint. Fine for a course demo behind Cloud Run's default
  auth-optional config, but should be called out explicitly: this API is not production-ready to
  expose without at minimum an API key check or Cloud Run IAM-based invoker restriction.

## Secrets handling

- **DagsHub (DVC remote) token:** lives only in `.dvc/config.local`, which `.dvc/.gitignore`
  already excludes from git (`/config.local`). `.dvc/config` (the committed file) only has the
  remote URL, no credentials. Never move the token into the committed config.
- **GCP service account key:** used only inside GitHub Actions, injected via an encrypted
  repository secret (e.g. `secrets.GCP_SA_KEY`) and passed to `google-github-actions/auth`. It is
  never written to a file in the repo, never echoed in a workflow step, and never passed as a
  plain `--key-file` CLI arg that could land in a log line.
- CI steps that call `gcloud` or `docker push` should not use `set -x` / verbose tracing around
  any step that touches a secret, since that would dump the resolved value into the Actions log.
- PRs that touch `.github/workflows/*.yml`, `.dvc/config`, or anything under `docker/`/`k8s/`
  should get a manual diff check for accidentally inlined credentials before merge — this is a
  process control, not something automatable away entirely, though GitHub secret scanning should
  also be enabled as a backstop.

## Least-privilege IAM for the CI/CD deploy service account

The GitHub Actions service account used to push images and deploy to Cloud Run should be scoped
to exactly these roles on the `speculo-staging` project, nothing broader like `roles/editor` or
`roles/owner`:

| Role | Why |
|---|---|
| `roles/artifactregistry.writer` | Push built Docker images to Artifact Registry. |
| `roles/run.developer` | Deploy new revisions to the existing Cloud Run service (not full `roles/run.admin`, which also grants IAM policy changes on the service). |
| `roles/iam.serviceAccountUser` | Required so the deploy step can act as the Cloud Run runtime service account when deploying a new revision, scoped to that one runtime SA only (resource-level binding, not project-wide). |

The Cloud Run **runtime** service account (the identity the deployed app runs as, separate from
the CI/CD deployer above) should be its own, more restricted account with no roles beyond what
the app actually needs at runtime (e.g. none, if it doesn't call other GCP APIs) — it should not
reuse the CI/CD deployer's identity.

This is a documentation-only recommendation: no service account was created and no `gcloud`
commands were run as part of this task.
