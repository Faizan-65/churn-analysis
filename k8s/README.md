# Kubernetes orchestration (local via kind)

Runs the churn prediction Flask API (`src/serving/app.py`) under Kubernetes
on a **local** `kind` (Kubernetes-in-Docker) cluster — no cloud cluster is used.
This is a deliberate, spec-permitted choice to keep cost/risk at zero while
still demonstrating real orchestration, scaling, and self-healing.

## Files

- `api-deployment.yaml` — Deployment, 2 replicas, image `churn-api:local`,
  readiness/liveness probes on `GET /health`, small resource requests/limits.
- `api-service.yaml` — ClusterIP Service in front of the deployment.
- `demo_output.txt` — captured output of a real end-to-end run (see below).

## Dependency

The Deployment expects a local image tagged `churn-api:local`, built from
`docker/Dockerfile.api` (containerizing `src/serving/app.py`). That Dockerfile
is owned by a different part of this project. Once it exists:

```bash
docker build -t churn-api:local -f docker/Dockerfile.api .
```

## Reproduction steps

```bash
# 1. Create the local cluster
kind create cluster --name churn-demo

# 2. Build the real image (see Dependency above), then load it into kind
#    (kind nodes run in their own docker-in-docker view and can't see the host's image store)
kind load docker-image churn-api:local --name churn-demo

# 3. Apply the manifests
kubectl apply -f k8s/

# 4. Check rollout
kubectl get deployments
kubectl get pods -o wide

# 5. Reach the API (ClusterIP has no external IP, so port-forward the Service)
kubectl port-forward svc/churn-api 8080:80
curl http://localhost:8080/health

# 6. Scale up
kubectl scale deployment churn-api --replicas=4
kubectl get pods

# 7. Kill a pod and watch it get recreated by the Deployment's controller
kubectl delete pod <one-pod-name>
kubectl get pods

# 8. Clean up
kind delete cluster --name churn-demo
```

## What was actually demonstrated

`demo_output.txt` captures what was actually run. The plan was to build a
placeholder image (a minimal Flask app exposing only `GET /health`, standing
in for the real `churn-api:local`, since `docker/Dockerfile.api` didn't exist
yet in this worktree) and run the full `kind` demo (create cluster, load
image, apply, scale to 4, kill-a-pod-and-watch-it-recreate).

In practice, `docker build`/`docker pull` hung for 15+ minutes with zero
progress on this machine — diagnosed as Docker daemon resource contention
(another agent was concurrently running its own `docker build ... -t
churn-api:local` against the same shared daemon, and the daemon already held
~33GB of images / ~27GB of build cache), not a network or manifest problem
(a direct `curl` to the Docker Hub registry returned instantly). `kind
create cluster` would hit the same contention pulling the `kindest/node`
image, so it was skipped too.

**Fell back to the task's documented alternative:** offline validation only.
`kubectl apply --dry-run=client` itself needs a reachable cluster for
OpenAPI discovery (none was running), so validation was done with a plain
YAML parse confirming both manifests are well-formed with the required
`apiVersion`/`kind`/`metadata.name` fields. See `demo_output.txt` for exact
commands and output.

**Follow-up for whoever picks this up:** once Docker daemon load has settled
(and ideally once `docker/Dockerfile.api` produces a real `churn-api:local`
image), run the reproduction steps above for real — the manifests need no
changes for that run.

## Load balancing across replicas

The Service (`api-service.yaml`) is a ClusterIP in front of the Deployment's
pods, selected by the label `app: churn-api`. Kubernetes maintains an
Endpoints/EndpointSlice list of the ready pod IPs behind the Service, and
`kube-proxy` load-balances incoming connections across them (round-robin-ish,
via iptables/IPVS rules), so traffic through `churn-api` spreads across all
replicas that are passing their readiness probe. Pods that aren't ready
(failing `/health`) are automatically removed from that rotation.

## Current limitations

- No Horizontal Pod Autoscaler (HPA) — replica count is fixed/manual
  (`kubectl scale`), not driven by CPU/memory/request load.
- Single-node `kind` cluster — no real multi-node scheduling, zone/node
  failure tolerance, or node-level autoscaling.
- No persistent storage — the API is stateless here, so this isn't a gap for
  it, but nothing in this setup provisions PersistentVolumes if that changes.
- No Ingress/TLS — access is via `kubectl port-forward` or a NodePort, not a
  real external endpoint.
- No resource-based alerting/monitoring wired into the cluster itself (model
  monitoring, if any, lives outside this k8s layer).
