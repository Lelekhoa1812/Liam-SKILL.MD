# tf_scan rule catalogue

Read this when you are interpreting a `scripts/tf_scan.py` finding, or deciding whether a rule fits the repository in front of you.

Every rule reports a location and a rule ID. No rule prints the value it matched, so a secret never reaches the output. Every finding is "Likely" because the source text is evidence of a problem, not evidence of the deployed state.

## Contents

- [Access and identity](#access-and-identity)
- [Network exposure](#network-exposure)
- [Storage and encryption](#storage-and-encryption)
- [Secrets](#secrets)
- [Code execution](#code-execution)
- [Modules, providers and state](#modules-providers-and-state)
- [Lifecycle and tags](#lifecycle-and-tags)
- [Suppressions](#suppressions)
- [Limits that apply to every rule](#limits-that-apply-to-every-rule)

## Access and identity

| Rule | Severity | What it matches | Why it matters | Where it can be wrong |
|---|---|---|---|---|
| `iam-wildcard-action` | Critical | `Action` or `actions` containing `*`, in HCL or in JSON inside `jsonencode` or a heredoc | Grants every action. Wildcard admin IAM is Critical in the severity scheme. | A wildcard can sit in a policy that is never attached. Check the attachment. |
| `iam-service-wildcard-action` | High | An action such as `s3:*` | Grants every action in one service. | Some services have few actions, so the blast radius may be small. |
| `iam-wildcard-resource` | High | `Resource` or `resources` equal to `*` | The grant applies to every resource. | Read-only actions on `*` can be acceptable. Judge by the action. |
| `principal-wildcard` | High | `Principal`, `principals` or `identifiers` equal to `*` | Anyone can use the grant. | A condition on the statement can limit it. The scanner does not read conditions. |

## Network exposure

The scanner reads ingress rules in `aws_security_group` (nested `ingress` blocks), `aws_security_group_rule` with `type = "ingress"`, and resources whose type contains `ingress`. It flags only `0.0.0.0/0` and `::/0`. ICMP is ignored.

| Rule | Severity | What it matches | Why it matters | Where it can be wrong |
|---|---|---|---|---|
| `public-ingress-all-ports` | Critical | Open to the world across 0-65535, or protocol `-1` or `all` | Every port and protocol is reachable. | None expected. |
| `public-ingress-data-port` | Critical | Open to the world on a database, cache or search port (MySQL, PostgreSQL, MSSQL, Oracle, MongoDB, Redis, Elasticsearch, Memcached) | Data stores exposed to the internet are Critical in the research severity scheme. | The store may have strong authentication. Confirm before lowering. |
| `public-ingress-admin-port` | High | Open to the world on SSH (22), RDP (3389) or the Docker API (2375, 2376) | Remote administration exposed to the internet. | A bastion or VPN in front may make it acceptable. Check the design. |
| `public-ingress-non-web-port` | Medium | Open to the world on a range other than 80 and 443 | Exposure beyond web ports needs a stated reason. | Could be a documented service port. |
| `public-ingress-unreadable-ports` | Medium | Open to the world but ports are variables or expressions | The scanner cannot judge the range. | Resolve the values from the plan and re-check. |

## Storage and encryption

| Rule | Severity | What it matches | Why it matters | Where it can be wrong |
|---|---|---|---|---|
| `public-acl` | Critical | `acl = "public-read"` or `"public-read-write"` | Stored objects are readable by anyone. | Public assets (a static website) are sometimes intended. Confirm. |
| `authenticated-read-acl` | High | `acl = "authenticated-read"` | Any authenticated AWS principal can read. | Usually more open than intended. |
| `public-principal-gcp` | Critical | A grant to `allUsers` or `allAuthenticatedUsers` | A public principal reaches the resource without authentication. | The resource type decides the impact. Check it. |
| `public-access-block-disabled` | High | `block_public_acls`, `block_public_policy`, `ignore_public_acls` or `restrict_public_buckets` set to `false` | Removes a guard against public policies or ACLs. | UNVERIFIED attribute names (not checked against provider docs). Check with the provider documentation before relying on this rule. |
| `encryption-disabled` | High | `encrypted = false` or `storage_encrypted = false` | Data at rest is not encrypted. | UNVERIFIED for other resource types. The rule only sees explicit `false`. A missing argument is not flagged. |

## Secrets

Secret-shaped strings are checked on the raw text, including comments, because a key in a comment still leaks.

| Rule | Severity | What it matches | Why it matters | Where it can be wrong |
|---|---|---|---|---|
| `hardcoded-secret` (shape) | Critical | An AWS key id shape (`AKIA` or `ASIA` plus 16 characters), a private key block, or a GitHub token shape | A key in source is exposed to everyone with repository access and to every clone. | A shaped string can be a fake example. Confirm, then rotate if live. |
| `hardcoded-secret` (named) | High | A quoted literal assigned to a key whose name contains `password`, `passwd`, `secret`, `token`, `api_key` or `access_key` | A literal password or token in code. | Name-based, so it can misfire. Keys ending in `_type`, `_name`, `_arn`, `_url`, `_path`, `_file`, `_prefix` or `_suffix` are skipped. A value containing `${` is skipped. |

The scanner never prints the value. Report the file, line and rule. Treat any live value as exposed: rotate it, then remove it from history.

## Code execution

| Rule | Severity | What it matches | Why it matters | Where it can be wrong |
|---|---|---|---|---|
| `provisioner-local-exec` | High | `provisioner "local-exec"` | Runs a command on the machine that runs Terraform, using that machine's credentials. | The command may be harmless. Read it. |
| `provisioner-remote-exec` | Medium | `provisioner "remote-exec"` | Runs commands on a remote host. | Often used in bootstrapping. Check the reviewed scope. |
| `external-data-source` | High | `data "external"` | Runs a program during plan. | The program may be a reviewed helper. Check what it reads and writes. |

## Modules, providers and state

| Rule | Severity | What it matches | Why it matters | Where it can be wrong |
|---|---|---|---|---|
| `module-unpinned` | Medium | A remote module with no `version` argument and no `ref=` in the source | Upgrades arrive without review. Unpinned modules are Medium in the severity scheme. | Local paths (`./`, `../`) are skipped. |
| `provider-unpinned` | Medium | A `required_providers` entry with no version constraint | Provider upgrades arrive without review. | Legacy shorthand strings are read as the constraint. |
| `provider-unbounded` | Low | A `>=` constraint with no `<` or `~>` | A major upgrade can arrive unreviewed. | A deliberate lower bound may be fine. |
| `no-lock-file` | Low | A folder with `required_providers` and no `.terraform.lock.hcl` | Provider versions and hashes are not fixed. | The lock file may be kept elsewhere. Check. |
| `backend-local` | Medium | `backend "local"` | State is on one machine, not shared, locked or access-controlled. | Acceptable for a throwaway sandbox. |
| `backend-lock-not-visible` | Medium | An `s3` backend with neither `dynamodb_table` nor `use_lockfile` | Without locking, two runs can write the same state at once. | UNVERIFIED argument names for s3 locking. Check the backend documentation. |
| `backend-encryption-not-visible` | Medium | An `s3` backend without `encrypt = true` | State can hold secrets, so it should be encrypted. | UNVERIFIED argument name. Check the backend documentation. |
| `no-backend-block` | Medium | Resources found and no backend block in any scanned file | State may be local. | A child module has no backend by design. Check the root module. |

Other backend types get no locking or encryption rule. Check them by hand.

## Lifecycle and tags

| Rule | Severity | What it matches | Why it matters | Where it can be wrong |
|---|---|---|---|---|
| `stateful-no-prevent-destroy` | High | A stateful resource with no `lifecycle { prevent_destroy = true }` | A missing `prevent_destroy` on a stateful resource is High in the severity scheme. | The type list is a suffix heuristic (`_db_instance`, `_s3_bucket`, `_kms_key`, `_iam_role` and similar). Other stateful types are not covered. |
| `missing-tags` | Low | A type in a short list of common AWS taggable types with no `tags` or `tags_all`, and no provider `default_tags` in the scan | Cost and ownership cannot be traced. | The list is a heuristic and was not checked against provider docs. Other providers are not covered. |

## Suppressions

| Rule | Severity | What it matches | Why it matters |
|---|---|---|---|
| `suppression-without-reason` | Low | `#checkov:skip=<id>` with no reason after the colon | Each suppression needs a reason, and a long skip list is a finding in itself. |

The scanner counts every `checkov:skip` line and reports the total as `suppressions_found`. Review each one for owner, reason and expiry.

## Limits that apply to every rule

- The scan reads `.tf` and `.tfvars` text. It does not fetch modules, resolve variables, read data sources, or call a cloud API.
- Comments are ignored, except for secret shapes and suppression lines.
- Directories `.terraform`, `.git` and `node_modules` are skipped. Symlinks are not followed. Files over 2 MB are skipped. The report counts the skips.
- The patterns are heuristics. Not every attribute name was verified against provider documentation, so every UNVERIFIED entry above needs a check with the provider or backend documentation before the finding is relied on.
- Severities are the scanner's mapping of the severity scheme in SKILL.md onto each rule. They are not a standard, and a reviewer may raise or lower them with a stated reason.
