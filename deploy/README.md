# Release the OpenSettleNet docs

The site at `https://docs.opensettlenet.svog.net` is built from the
`unmint` branch of `nigeldaniels/OSN_docs`. The separate `main` branch holds
a Mintlify starter. All commands below run in Bash from the Unmint checkout.
Stop on errors. Get fresh approval before publishing an image or changing
the live cluster or DNS.

## Check locally

Use Docker, Helm 3, Bash, gettext (`envsubst`) and Python 3 with PyYAML.
The Docker build runs the site tests before the production build. The smoke
check starts a disposable, offline, non-root container on a read-only filesystem.

```bash
python3 -B -m unittest discover -s deploy
docker build --tag osn-docs:local .
DOCS_IMAGE=osn-docs:local bash deploy/smoke.sh
```

## Set up GitHub once

1. Keep the default branch unchanged. The single workflow runs on pushes
   to `unmint` that touch the app, content, assets, tests, build inputs,
   deployment files or workflow. No schedule, matrix, PR runs or uploaded
   build artifacts are configured.
2. In **Settings → Environments**, protect `docs-publish` with a required
   reviewer and restrict deployment branches to `unmint`. For a solo
   maintainer, permit that reviewer to approve their own run. The environment
   gate covers the whole job, so the runner starts after review.
3. Leave `DOCS_PUBLISH` unset for a build-only check. To enable publishing,
   set the **environment variable** `DOCS_PUBLISH` to `true` in the protected
   environment, then approve the desired run. Keep the variable out of
   organization and repository scope. Rerun a build from the Actions tab if
   needed. The workflow uses only the built-in GitHub token.
4. The job publishes the tested image to `ghcr.io/nigeldaniels/osn-docs`
   with the commit SHA as its tag. Copy the two export lines from the run
   summary for the immutable revision and digest. The runner has no
   Kubernetes credentials and cannot sync Argo CD.

Standard Linux runner minutes are free for this public repository under
[GitHub's billing rules](https://docs.github.com/en/billing/concepts/product-billing/github-actions).
Check [package visibility and storage](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)
separately. Retain the running and previous digests for rollback.

## Prepare the cluster once

The docs run behind the existing faucet network load balancer. HAProxy
checks the TLS and HTTP hostnames and routes docs requests to
`osn-docs.osn-docs.svc.cluster.local:80`. The site has its own certificate.
The operator guide is `deploy/kubernetes/DOCS.md` in the carrier repository.
The docs chart creates only a Deployment, private Service and egress policy.

Confirm the intended context and Argo CD connection before applying the
namespace and restricted project. Use the same shell for the rest of this guide.

```bash
export DOCS_CONTEXT="$(kubectl config current-context)"
printf '%s\n' "$DOCS_CONTEXT"
kubectl --context "$DOCS_CONTEXT" -n argocd get applications
```

After verifying the cluster and obtaining approval, run

```bash
kubectl --context "${DOCS_CONTEXT:?}" apply -f deploy/bootstrap.yaml
```

Check that the cluster can pull the package. For a private image, provision
a read-only GHCR pull secret in `osn-docs` and export `DOCS_PULL_SECRET` with
its **name** on each rollout. For an anonymously pullable package, leave
that variable unset. Never put tokens or a kubeconfig in this repository.

## Release or roll back

For each update, push the reviewed changes to `unmint` and approve the
workflow. To roll back, use the previous successful run's commit and digest.
In either case, paste the summary's `DOCS_REVISION` and `DOCS_DIGEST` exports.
Confirm the source commit and image are the pair you intend to release.

```bash
git show --no-patch --oneline "${DOCS_REVISION:?}"
docker buildx imagetools inspect "ghcr.io/nigeldaniels/osn-docs@${DOCS_DIGEST:?}"
bash deploy/render-release.sh
kubectl --context "${DOCS_CONTEXT:?}" -n argocd get application osn-docs \
  --ignore-not-found -o jsonpath='{.spec.source.targetRevision}{" "}{.spec.source.helm.valuesObject.image}{"\n"}'
```

Record the old pins. After approval, update only the docs Application.
The application uses manual sync. Review its proposed resources before syncing.

```bash
set -o pipefail
bash deploy/render-release.sh | kubectl --context "${DOCS_CONTEXT:?}" apply -f -
argocd app get osn-docs --refresh
argocd app diff osn-docs
```

A diff returns status 1 for expected changes. Stop if Argo is targeting a
different revision, namespace or cluster, or if the proposed changes are
unexpected. After approving the sync, run

```bash
argocd app sync osn-docs --revision "${DOCS_REVISION:?}" &&
  argocd app wait osn-docs --sync --health --timeout 300 &&
  kubectl --context "${DOCS_CONTEXT:?}" -n osn-docs rollout status deployment/osn-docs --timeout=300s
kubectl --context "$DOCS_CONTEXT" -n osn-docs get endpointslice -l kubernetes.io/service-name=osn-docs
```

Check for two ready endpoints. On first setup,
complete the operator's pre-DNS HTTPS check before pointing DNS to the faucet address.
After propagation, verify the site, search and exports.

```bash
base=https://docs.opensettlenet.svog.net
curl -fsS -o /dev/null "$base/docs/quickstart"
curl -fsS "$base/api/search?query=wallet" | grep -q /docs/quickstart
curl -fsS "$base/llms.txt" | grep -F "$base/docs/quickstart"
```

If a rollout stalls, check pod events, pull access, available memory for the
surge pod, and gateway status. Two replicas allow a rolling update. They
share a failure domain on a one-node cluster. To revert, repeat the same
approval and sync steps using the saved pair. No carrier sync is needed.
