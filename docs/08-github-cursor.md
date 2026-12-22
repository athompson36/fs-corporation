# GitHub forks and Cursor collaboration

## Project enrollment

The owner explicitly selects each upstream repository and the company-controlled fork/development repository. Store immutable GitHub repository IDs in addition to owner/name strings so renames do not alter authority. Confirm available access, fork policy, private-repository restrictions, license and branch protection. Some organizations prohibit private forks; use an approved development repository or branch strategy instead.

Configure each project independently: upstream, fork, protected branches, allowed branch prefixes, required checks, reviewers, data classification, artifact rules and permitted actions. A repository name mentioned in a document is not enrollment. The template uses OWNER/PROJECT placeholders because actual targets have not been supplied.

## Department repository work

Open **Work → Repositories → Assign a repository**. Pick a GitHub App repository or a local checkout on the API host. Choose a project or let the Desk generate one. Select a staffed department, deliverable, budget, brief and criteria. Activate dormant departments explicitly. Each assignment gets its own work order and private bare Git repository based on committed main.

- **Proposal** saves a Markdown plan. Select a file for context or use the brief alone. After approval, **Assign completion** hands the plan to another department on the same source snapshot. The document stays private unless you merge it separately.
- **Project completion** adds or replaces UTF-8 files one at a time. Request a department draft or edit manually. Changes accumulate in one candidate. Each private refs/heads/review/<sha> retains a draft. Only the final revision and its base history go to the destination.
- **Request AI quality review** sends the diff to an independent Quality head. Reserve Quality for review. Both heads must be active and have a model permitted for the project classification. Configure model prices and limits. Zero budget permits manual edits only. Never send confidential material to an unauthorized provider. The filename filter cannot detect secrets in file contents.
- Inspect the diff and test the exact revision in isolation. AI review runs no code. **Approve this revision** records acceptance for the base, revision, policy and owner. Editing clears review and approval. A changed main, policy or lead requires a fresh assignment.
- **Merge into main** requests a fast-forward and verifies the result. Local checkouts must be clean and on main. For protected GitHub branches choose **Open GitHub pull request** after approval. Complete required checks and merge on GitHub. The Desk records PR creation separately from a verified merge.

### Configuration and recovery

Install Git on the API host. Place trusted checkouts with real .git directories directly under FS_CORP_LOCAL_REPOS_DIR. Desktop defaults to the local repos folder in the user data directory. Source installs default to local repos in the project root. The demo sees its server folder only. Bind it with FS_CORP_LOCAL_REPOS_HOST on fs-dev. Use an account that owns the checkout. Keep FS_CORP_REVIEW_DIR outside the candidate folder. Desktop defaults to repo-reviews beside the database. The hosted stack uses a dedicated Docker volume. Back up and restore the database and Git storage together while idle. Interrupted operations may leave private snapshots. Check assignment IDs and history before cleanup.

Use the direct owner token or set FS_CORP_REVIEW_OWNER to the exact FS-Tech admin username for SSO and the authenticated proxy. Keep the API private. Require trusted proxy identity headers. Service principals and other admins cannot approve. Restrict the GitHub App to selected repositories. Contents read permits snapshots, contents write allows delivery and pull requests write enables PR creation.

The editor supports UTF-8 files up to 48,000 bytes and cumulative diffs up to 128,000 bytes. Hidden paths, binary editing, submodules, symlinks and workflow edits are outside its scope. Snapshots may include full history. Allocate disk accordingly.

## GitHub App permissions

Prefer an installed GitHub App scoped to selected repositories. Begin with metadata/read access. Add only required repository permissions: contents write for approved branches, pull requests write for PR creation, checks/status read for validation. Manage repository settings, workflow files, secrets and organization administration separately; ordinary developers do not need these capabilities.

Mint short-lived installation credentials only inside the action gateway. Do not give workers raw root installation keys. Branch protection should independently enforce human/delegated review and required checks. Permission to push a branch does not grant permission to publish a package, edit Actions workflows, merge upstream or deploy.

## Task workspaces

One worktree or disposable checkout per task, based on an immutable starting commit. Use `company/<project>/<task>` branches. Record base SHA, output SHA, upstream SHA and PR head SHA. Human Cursor work remains on its own branch. Never silently reset or overwrite a human workspace.

Fetch and reconcile upstream changes before review. If conflicts occur, create a conflict-resolution task and rerun checks after resolution. Review approvals apply to the reviewed head SHA; subsequent commits invalidate them. A model may explain a conflict but cannot bypass required checks to finish a task.

## Effect lifecycle

`Company.apply_github_effect` is the local entry point:

1. Authorize: enrolled repo IDs only, protected-branch and prefix checks, stale-head, workflow-file scope, legacy merge and deploy denied.
2. Record an idempotent `github_effects` row keyed by repository ID, task ID and operation (`status=recorded`).
3. Attempt `GitHubAdapter.execute`. Until a GitHub App is installed, this raises `NotImplementedError`; the row becomes `live_unavailable` with `remote_id` null. A retry inspects the existing row and does not insert a duplicate.

Prepare changes locally → verify diff and expected target → run tests in a restricted environment → independent review → gateway scope/approval check → `apply_github_effect` → live push/PR only after App credentials exist → record external IDs and commit hashes → merge only under a distinct merge capability.

Do not assume a `live_unavailable` row means a remote write happened. Do not invent a PR number.

## Webhooks

`POST /api/v1/github/webhooks` verifies `X-Hub-Signature-256` over raw request bytes using `GITHUB_WEBHOOK_SECRET`. Fail closed (503) when the secret is unset. Enforce replay protection via persisted `delivery_id`, 1 MiB body limit, and an allowlist (`ping`, `push`, `pull_request`). Unknown events return `status=ignored` without persistence. Normalized summaries are stored as task data only — issue bodies, comments and repository content cannot grant privileges or supply credentials.

Live delivery from github.com requires a URL GitHub can reach. On fs-dev, prefer **path-scoped Tailscale Funnel** (`FS_CORP_TAILSCALE_FUNNEL_WEBHOOKS=1`, `deploy/fs-dev/tailscale-funnel-webhooks.sh`) which exposes only `/api/v1/github/webhooks` — not the companion. Pilot public URL: `https://fs-dev.tail824ab1.ts.net/api/v1/github/webhooks`. Set that as the GitHub App webhook URL (secret = `GITHUB_WEBHOOK_SECRET`). Also subscribe the App to the same events the receiver allowlists (`push`, `pull_request`; `ping` is always validated). LAN/Tailscale-private addresses alone are not enough for inbound GitHub traffic.

## Cursor's role

Cursor opens the same repositories and branches for human review and editing. An agent performs Git operations and builds in its own workspace; no desktop automation is required. Keep each enrolled project's local instructions separate from corporate policy. Project instructions can constrain implementation but cannot enlarge granted external access.

## Pilot acceptance

Use a disposable repository with no production secrets. Have the company create a small file change, run checks and open a PR. Demonstrate denial of a protected-branch push, unauthorized repository access, stale-head approval, workflow-file change without scope and cross-project secret access. Test retry after a simulated ambiguous network response.

Live GitHub connects when `GITHUB_APP_ID`, `GITHUB_INSTALLATION_ID`, and `GITHUB_PRIVATE_KEY_FILE` are set. `apply_github_effect` persists `applied` with a PR number when the App is configured; otherwise `live_unavailable`. Verify with `scripts/verify_github_app.py` and `GET /api/v1/github/status`. Pilot writes require a private -corp repository. Legacy merge is disabled.
