The harness's own infrastructure follows the same reviewed-PR process as other cloud workloads:
every change is a reviewed PR, never a console change.

- Use `workload-infrastructure` as an illustrative Terraform repository name, with `platform.tf` as
  an example file. The actual repository and layout are not confirmed (`TODO(platform_team)`).
  `agentic-bootstrap plan` prints the three-stage plan; it does not provision infrastructure.
- The platform team reviews Terraform changes (`*.tf`).
- Region from `policy/residency.yaml`; no global endpoints.
- GitHub access via a GitHub App; CI auth via the landing zone's WIF pool. No personal tokens.
- `agents-cli scaffold enhance` / `agents-cli infra cicd` output is a starting point only:
  review it against applicable security policies and fold it into the modules above.
- The webhook entry point (GitHub App events -> harness) needs an ingress route agreed
  with the platform team. Only the optional sandbox adapter needs a Cloud Run Job. [Antigravity](https://docs.cloud.google.com/gemini/enterprise/docs/ai-developer-tools-settings) is a candidate builder beside the GitHub Copilot coding agent (D-23, proposed; residency Q36).

## Agent-evals Workload Identity Federation

The generated agent workflow grants `id-token: write` only to `evals_no_regression`, and that job
runs in the GitHub environment `agent-evals-nonprod`. Configure its WIF provider to require the
exact repository, the `pull_request` event, and that environment in the provider attribute
condition. Bind only the non-production evaluation service account to that provider. Grant that
account permissions for Gemini model inference and evaluation on [Gemini Enterprise Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern) (formerly Vertex AI) only; it must not deploy agents, change IAM, or
access production resources.

Use the GitHub OIDC claims for repository, event name, and environment as the condition inputs.
**TODO(platform_team):** confirm the landing-zone provider's claim mapping, repository identity,
service-account name, and minimum Vertex role(s); keep all values environment-specific. Never put
service-account keys or personal tokens in the workflow.

[Agent Registry](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern) entries and [Agent Gateway](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern) and [IAM access policies](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern) will be generated as code and reviewed as PRs here (CP7, proposed; see the [roadmap](../../docs/ROADMAP.md)). For the plane split and the platform table, see the [control plane](../../docs/tech/CONTROL_PLANE.md).

## Evidence ledger dataset (CP2)

Planned, not written: no Terraform here creates it, and nothing has been applied. The control plane's `BigQueryLedger`
(`app/harness/control_plane/evidence/bigquery.py`) writes `evidence/v1` records to one table. What the platform team
needs to build:

| What | Value |
|---|---|
| Dataset location | `australia-southeast2` (`policy/residency.yaml`). The adapter refuses any location that policy does not allow. |
| Table | One table per schema version, columns as `TABLE_SCHEMA` in the adapter. A new schema version is a new table. |
| Writer | A service account used through Workload Identity Federation, never a key or a personal token. |
| Writer's access | Insert rows into the table, and read the dataset's metadata (`bigquery.datasets.get`, which the adapter's location check calls before its first insert). No read of rows, no update, no delete, no table or dataset admin. The adapter makes only those two calls, and IAM is what makes insert-only true. |
| Reader's access | Defined, value open: `TODO(AI governance team)`. |
| Retention | Defined, value open: `TODO(AI governance team)`. |
| Project, dataset and writer account | `TODO(platform_team)`. |

The adapter checks the dataset's real location on its first write and refuses one outside `policy/residency.yaml`.
Streaming-insert de-duplication on `record_id` is best effort, so insert-once is not guaranteed by BigQuery: readers
must treat `record_id` as the key. `TODO(platform_team)`: a durable write path (for example a load job into a staging
table and a keyed merge).

Not verified: which predefined BigQuery role gives insert without update or delete, and whether streaming inserts
(`insert_rows_json`) accept the JSON columns as written. `TODO(platform_team)`: confirm both against the provider
schema and Google's documentation before the first apply, with a test insert into the demo project. Until then the
adapter is tested only against a fake client. CP6 will join this table to platform logs by agent ID, commit SHA and
policy SHA.

## Demo environment (CP0)

`demo/` is reviewed Terraform for a sandbox Google Cloud project with one neutral demo agent in it: the
document-processing agent in [`../demo_agent/`](../demo_agent/README.md), which reads a synthetic document,
extracts fields and routes it for review. It is the **live target** for [CP5](../../docs/ROADMAP.md#cp5--reconciler),
[CP6](../../docs/ROADMAP.md#cp6--platform-evidence-ingestion) and [CP7](../../docs/ROADMAP.md#cp7--gateway-and-access-policy-as-code).
Those items are still built against fakes first (D-21); this is the real environment they point at once it exists.

**Status: written and reviewed, not applied.** Nothing here has been run against Google Cloud. The project, the
billing account, who may create the project and who pays are `TODO(platform_team)`. Applying it is done by a person
with that access, never from CI. CI uses Workload Identity Federation only (see above) and holds no credential for this.

### What it creates

| Piece | Resource | Notes |
|---|---|---|
| Project | `google_project` | No default network. `deletion_policy = "DELETE"`: destroying the environment deletes the project. |
| APIs | `google_project_service` | The Agent Gateway minimum list, plus the Agent Runtime build and logging APIs. |
| Agent identity | `google_service_account` + a custom role | The role holds `aiplatform.endpoints.predict` only, not `roles/aiplatform.user` (which includes creating and updating agents). No keys exist anywhere. `TODO(security)`: confirm that permission is enough for Gemini calls. |
| Image pull | `google_project_iam_member` | `roles/artifactregistry.reader` for Agent Runtime's own service agent, as Google's Terraform page requires; the engine depends on it. |
| Agent Runtime | `google_vertex_ai_reasoning_engine` | In `australia-southeast2`, scale to zero, at most 2 instances. Built from the Dockerfile in `demo_agent/`; the source archive holds an explicit allow-list of files, so a local `.env` is never uploaded. |
| Agent Registry | none declared | Google says supported runtimes register agents automatically. `TODO(platform_team)`: confirm it appears (Q37). |
| Agent Gateway | `google_network_services_agent_gateway` ×2 | Egress and ingress. **Off by default** (`enable_agent_gateway = false`) until Q37 is answered. |
| Egress allow-list | commented block | The IAM access policy needs the registered Gemini endpoint name, which is not known. `TODO(platform_team)`. |
| Audit logs | `google_project_iam_audit_config`, log bucket, sink | Data Access logs for `aiplatform.googleapis.com`; audit entries are also routed to a bucket in `australia-southeast2`. |

Every regional resource is in `australia-southeast2`. These are `global` because Google's API has no regional form:
the project, IAM, API enablement and the (commented) IAM access policy. Two things are **not** confirmed to be in
Melbourne and are open: the model the agent calls (`model_location`, an input; `policy/residency.yaml` notes
model processing for Australia is listed against Sydney) and Cloud Logging's automatic `_Required` and `_Default`
buckets, which are `global` and also receive audit entries (`TODO(security)`).

Full prompt and response logging stays **off**. Nothing here enables it (`TODO(security)`). With the gateway off, the
agent is not behind Agent Gateway and this code does not restrict its egress.

### Create

You need Terraform 1.5.0 or later, the `gcloud` CLI, and permission to create a project and link billing. Terraform
uses your own Application Default Credentials, so no key file or token is involved.

```bash
gcloud auth application-default login
cd deployment/terraform/demo
cp terraform.tfvars.example terraform.tfvars   # fill in the TODO(platform_team) values; the file is git-ignored
terraform init
terraform fmt -check
terraform validate
terraform plan -out=demo.tfplan
```

Read the plan, then a person applies it:

```bash
terraform apply demo.tfplan
```

Commit `.terraform.lock.hcl` after the first `init` run with registry access (the sandbox that wrote this code could
not reach the registry, so it has none). Do not commit state, `terraform.tfvars` or plan files.

### Inspect

```bash
terraform output
gcloud logging read 'logName:"cloudaudit.googleapis.com"' --project=PROJECT_ID \
  --bucket=demo-audit --location=australia-southeast2 --view=_AllLogs --limit=10
```

Also check in the console, in `australia-southeast2`: the agent under Agent Runtime, the same agent in Agent Registry,
and (if enabled) the gateways. `TODO(platform_team)`: how to call the deployed agent (the request body for `:query`)
was not verified. The container's side of the runtime contract is `demo_agent/server.py`.

### Tear down

```bash
terraform destroy
```

This deletes the project and everything in it, including the audit logs. `TODO(platform_team)`: how long Google keeps
a deleted project recoverable was not checked here.

### Cost to leave it running

`TODO(platform_team)`: no figure is given. Google's pricing pages are not reachable from the sandbox that wrote this,
so a number would be a guess. What drives the bill, from the Terraform itself: the agent scales to zero
(`min_instances = 0`) and is capped at two small instances; Data Access logs and the audit bucket grow with use; the
gateways (if enabled) and any model calls are charged separately. Set a budget alert on the billing account before the
first apply.

### Open items

- **The engine will not be created until a person decides two things.** `accept_unrestricted_egress` (needed while the
  gateway is off: nothing in this module limits the agent's outbound traffic) and `accept_global_default_log_buckets`
  (audit entries also go to Cloud Logging's global `_Required` and `_Default` buckets, which this module cannot move).
  Both default to `false`. Setting them is a recorded decision for the platform team and security, not a default.
- **Service agent in a new project:** `TODO(platform_team)`: the Agent Runtime service agent may not exist before the
  engine's first use, and the image-reader binding to it would then fail. Google's example does not bootstrap it and no
  confirmed resource does; if the first apply fails there, report it rather than work around it.
- **Q37:** whether Agent Gateway, Model Armor's features and the Gemini Enterprise app are available in
  `australia-southeast2`. Gateway stays off, and the Gemini Enterprise app is not used, until it is answered.
- **Not verified, needs a first apply:** that Agent Runtime builds the image from `demo_agent/` and serves the contract;
  that the agent registers itself; that the audit sink needs no extra grant.
- **No state backend yet:** `TODO(platform_team)`, see `versions.tf`.
