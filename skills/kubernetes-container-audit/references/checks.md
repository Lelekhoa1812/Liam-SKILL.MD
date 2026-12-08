# Checks reference

Read this when you need a check's severity, its source, the reason for a judgement call, or the status of a companion tool. The IDs below are the ones `scripts/manifest_scan.py` prints.

## Contents

- Check catalogue
- Pod Security Standards (Restricted) mapping
- Why some severities are judgement
- Dockerfile and image checks
- Companion tools and their status
- Sources

## Check catalogue

Source column: **PSS-R** = Pod Security Standards Restricted (primary docs). **PSS-B** = a Baseline control; the Baseline text has not been checked, so confirm before citing. **Judgement** = the source documents give no fixed level; the level is a reasoned default.

| ID | What is flagged | Severity | Confidence | Source |
| --- | --- | --- | --- | --- |
| K-PRIV | `privileged: true` on a container | Critical | Confirmed | PSS-B (confirm) |
| K-HOSTNS | `hostNetwork`, `hostPID` or `hostIPC` true | High | Confirmed | PSS-B (confirm) |
| K-HOSTPATH | any `hostPath` volume | High | Confirmed | PSS-R volume types |
| K-PE-TRUE | `allowPrivilegeEscalation` not false | High | Confirmed | PSS-R |
| K-PE-MISSING | `allowPrivilegeEscalation` not set | Medium | Likely | PSS-R (explicit false required) |
| K-NONROOT-FALSE | `runAsNonRoot: false` | High | Confirmed | PSS-R |
| K-NONROOT-MISSING | `runAsNonRoot` not true at pod or container | Medium | Likely | PSS-R |
| K-UID0 | `runAsUser: 0` | High | Confirmed | PSS-R (v1.23+) |
| K-SECCOMP-UNCONF | seccomp `Unconfined` | High | Confirmed | PSS-R (v1.19+) |
| K-SECCOMP-MISSING | no seccomp profile at pod or container | Medium | Likely | PSS-R |
| K-SECCOMP-OTHER | seccomp type other than RuntimeDefault or Localhost | Medium | Confirmed | PSS-R |
| K-CAP-DROP | `capabilities.drop` lacks ALL | Medium | Likely | PSS-R (v1.22+) |
| K-CAP-ADD | `capabilities.add` has anything but NET_BIND_SERVICE | High | Confirmed | PSS-R |
| K-RES-REQ | no requests and no limits | Medium | Likely | Scheduler uses requests (primary docs); level Judgement |
| K-RES-LIM | requests set, no limits | Low | Likely | CPU throttling and memory OOM (primary docs); level Judgement |
| K-PROBE-READY | no readinessProbe | Medium | Likely | Readiness controls traffic (primary docs); level Judgement |
| K-PROBE-LIVE | no livenessProbe | Low | Likely | Liveness restarts a container (primary docs); level Judgement |
| K-ENV-SECRET | env var with a secret-like name and a literal value | High | Confirmed | Plain secrets in manifests (documented as a finding); level Judgement |
| K-SECRET-OBJECT | Secret object carrying `data` or `stringData` | High | Confirmed | As above; values not read |
| K-IMG-UNTAGGED | image with no tag and no digest | Medium | Confirmed | Judgement |
| K-IMG-LATEST | image tag `latest` | Medium | Confirmed | Judgement |
| K-IMG-NODIGEST | image not pinned by digest | Low | Confirmed | Digest pinning (a standard practice); level Judgement |
| K-PDB-HINT | Deployment or StatefulSet with replicas above 1 and no PodDisruptionBudget in the scanned files | Medium | Likely | PDBs limit voluntary disruption (primary docs); level from the scheme |
| K-NETPOL-HINT | workloads and no NetworkPolicy in the scanned files | Medium | Likely | Default-deny policy (a standard practice); level Judgement |
| K-DF-ROOT | Dockerfile final stage runs as root or has no USER | High | Confirmed or Likely | Runs as root with no compensating control (suggested scheme) |
| K-DF-ADD-URL | `ADD` of an http or https URL | Medium | Confirmed | Judgement |
| K-DF-SECRET | `ENV` or `ARG` default with a secret-like name and a value | Critical | Confirmed | Secrets in layers (suggested scheme) |
| K-DF-APT-REC | `apt install` without `--no-install-recommends` | Low | Confirmed | Judgement |
| K-DF-APT-CLEAN | `apt install` with no list cleanup in the same RUN | Low | Confirmed | Judgement; the cache stays in that layer |
| K-IMG-TEMPLATED | image value uses a template or variable | Info | Unverified | Not evaluable |
| K-TEMPLATE | file has template tags | Info | Unverified | Results are partial until rendered |
| K-PARSE | flow style, anchors, tabs, or an unparsed variable | Info | Unverified | Reader limit |

Notes on the table:

- K-PDB-HINT and K-NETPOL-HINT are repository-level. Replicas are read only when they are written as a number above 1. A missing `replicas` value is not treated as more than one, because the default was not confirmed.
- K-SECRET-OBJECT and K-ENV-SECRET deliberately report names only.

## Pod Security Standards (Restricted) mapping

The points below come from the Pod Security Standards Restricted profile, and they are what the checks enforce.

- Volume types are limited to configMap, csi, downwardAPI, emptyDir, ephemeral, persistentVolumeClaim, projected and secret. Any `hostPath` fails.
- `allowPrivilegeEscalation: false` is required in containers, initContainers and ephemeralContainers (Linux only from v1.25).
- `runAsNonRoot: true` is required at pod or container level.
- `runAsUser` must not be 0 (v1.23+).
- `seccompProfile.type` must be RuntimeDefault or Localhost. Unconfined and absent are prohibited (v1.19+).
- `capabilities.drop` must include ALL. `capabilities.add` may only be NET_BIND_SERVICE (v1.22+).
- If any container fails, the whole pod fails validation.
- Modes: `enforce` rejects; `audit` and `warn` only annotate or warn. Namespace labels can pin a version. A label in `audit` or `warn` mode is not enforcement.

Host-namespace rules (hostNetwork, hostPID, hostIPC) and privileged containers are Baseline controls that Restricted inherits. The Baseline text has not been checked, so K-PRIV and K-HOSTNS are labelled PSS-B until someone checks the Pod Security Standards Baseline page.

## Why some severities are judgement

The suggested scheme gives examples for each severity level but no fixed level for most workload settings. The levels above follow the suggested scheme:

- Critical: a likely compromise with a practical path (privileged containers, secrets in image layers).
- High: a material weakness that needs a planned fix (Restricted failures, plain secrets in manifests).
- Medium: raises risk but has compensating controls (missing requests, probes, digest or tag, PDB).
- Low: hygiene (missing limits alone, liveness alone, apt flags).

A reviewer can disagree with any level. Change the level in the report and say why. Do not change the scanner's output silently.

## Dockerfile and image checks

- The final stage decides the runtime user. A USER in an earlier builder stage does not count (tested).
- A `FROM` that names an earlier stage is not treated as an untagged image.
- `ARG` without a default value is not flagged. Build-argument visibility in image history was not verified; check with `docker history` on a local image.
- `ENV` values persist in the image config (check layers and config).
- `hadolint` [P] covers the wider Dockerfile best-practice and ShellCheck rules. Run it for the full set, because this scanner covers only the checks in the table.
- `docker image inspect --format '{{.Config.User}}' <image>` [P] reads the configured user of an image that is already present locally. Do not pull images to get it.

## Companion tools and their status

Tags: [P] checked against the project's own README or docs. [S] search snippet only. [U] unverified: **check with `--help` before use**.

| Tool | Use | Status |
| --- | --- | --- |
| kube-score | Lint rendered manifests: limits, NetworkPolicy presence, PDB and anti-affinity, readiness distinct from liveness, non-root and not privileged. `helm template <release> <chart> \| kube-score score -`; `kustomize build <overlay> \| kube-score score -`; `kube-score score manifests/*.yaml` | [P]. Exit 1 on critical; `--exit-one-on-warning` for warnings. |
| kube-linter | Security and production-readiness checks | [P] file form `kube-linter lint <file>`. Directory form [U]. |
| Polaris | Policy scoring; dashboard, CLI and admission modes | [P]. CLI flags [U]; image moved to `us-docker.pkg.dev/fairwinds-ops/oss/polaris` from v10.2.0. |
| Kubescape | Scan manifests, Helm, Kustomize, repos, live clusters and images. `kubescape scan <manifest-dir>`; `kubescape scan framework nsa --compliance-threshold 80` exits 1 below the score | [P] manifest scan and threshold. Image and cluster scans send data: confirm egress first. |
| Conftest | Custom organisation policy in Rego, for example `conftest test deployment.yaml` | [P] for the example. Plan-JSON usage [U]. |
| Trivy config | Misconfiguration checks for Dockerfiles, Kubernetes manifests and Helm | [P]. Does not scan vulnerabilities or secrets. Downloads check data, so air-gapped runs need setup. `--exit-code` [U]. |
| hadolint | Dockerfile lint with ShellCheck for RUN lines. `hadolint Dockerfile`; `-f sarif` | [P] |
| Trivy image | Vulnerabilities, misconfiguration (off by default for images) and secrets in an image | [S]. Check with `--help` before use. |
| Syft | SBOM for an image already present locally: `syft <image> -o cyclonedx-json=sbom.cdx.json` | [P] |
| Dockle | Image checks against CIS Docker Benchmark practice | [U]. The fetch failed when checked. **Check with `--help` before use.** |
| tfsec, Terrascan | Not for this skill | tfsec now sits within Trivy; Terrascan is archived (Nov 2025). Do not cite Terrascan for new work. |

## Sources

Primary sources:

- https://kubernetes.io/docs/concepts/security/pod-security-standards/ (Restricted profile)
- https://kubernetes.io/docs/concepts/workloads/pods/disruptions/ (PodDisruptionBudgets)
- https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/ (probes)
- https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/ (requests and limits)
- https://github.com/zegl/kube-score, https://github.com/kubescape/kubescape, https://github.com/stackrox/kube-linter, https://github.com/FairwindsOps/polaris, https://github.com/open-policy-agent/conftest, https://github.com/aquasecurity/tfsec, https://trivy.dev/docs/latest/scanner/misconfiguration/, https://github.com/hadolint/hadolint, https://github.com/anchore/syft, https://github.com/tenable/terrascan (archived)
- https://www.cisecurity.org/benchmark/kubernetes (CIS benchmark versions listed on this page; cite the exact version for the cluster in use)

Not checked or unresolved: the Baseline text for PSS, the Pod QoS eviction order, and the kube-linter directory form.
