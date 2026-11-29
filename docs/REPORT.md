# Course Deliverable Outline

## Architecture Overview

_See `docs/ARCHITECTURE.md` for the full Mermaid diagram and the reasoning behind each stack
choice (DVC/DagsHub, Feast, Airflow, Kubeflow, MLflow, GitHub Actions, GCP, `kind`, monitoring)._

## Reproducibility Demonstration

_TODO: demo of `dvc pull` recreating the dataset from the DagsHub remote, and the pipeline
re-running end-to-end from a clean checkout._

## Experiment Tracking

_TODO: MLflow screenshots/links showing tracked runs, parameters, metrics, and the registered
model versions._

## CI/CD Evidence

_TODO: link to a passing GitHub Actions run for both the CI (lint/test/build) and CD
(deploy-to-GCP) workflows._

## Deployment Evidence

_TODO: evidence of the deployed Cloud Run service responding (e.g. a `curl` against `/health`
and `/predict`), plus evidence of the `kind` cluster deployment._

## Monitoring Evidence

_TODO: Grafana dashboard screenshot and an Evidently drift report example._

## Security & Risk Assessment

See `docs/RISK_ASSESSMENT.md` and `docs/SECURITY.md` for the full writeup.

## Individual Contribution Statement

_TODO (human team to fill in): list each team member's name and specific contributions._
