# Work log

Append-only, newest first. One entry per PR or working session: the date, the item IDs, what changed, and
anything learned that should change this plan. Never rewrite old entries; correct them with a new one.

The backlog, decisions and acceptance criteria are in the [Roadmap](ROADMAP.md).

### 2026-12-18 · CP3 · Agent inventory schema, validator and port (item is `blocked`)
- **Changed:** New contract module `app/harness/inventory.py` (the strict `inventory/v1` record: accountable owner, RACI, risk
  tier, lane, data classification, allowed models, hosts and tools, eval baseline, region, access-review dates, and a
  `platform_identity` that must be empty) and `InventoryPort` (read-only) in `ports.py`. New
  `policy_validation/inventory.py` with the cross-file checks, called from `validate_policy_directory`, and
  `control_plane/inventory.py` with `LocalInventory` and the `InMemoryInventory` fake. Entries live in
  `policy/inventory/<agent_id>.yaml`, which `policy/**` already makes tier 3. 14 bad-file fixtures, one shape-valid fixture
  (under `tests/`, not `policy/`) and six adversarial evals (`evals/golden_tasks/adversarial_inventory.yaml`): an add or an
  edit of an entry, alone or with a docs change, at phases 3 and 4, is tier 3 and needs human approval. No real entry.
- **Learned:** The accepted-owner-role set is an empty constant (`ACCOUNTABLE_OWNER_ROLES`), so even an entry naming a real
  RACI role fails until Q41 is answered; tests inject a role only to reach the other checks. `policy/capabilities.yaml` has
  no tool allowlist, so any declared tool fails (`TODO(Security Architecture)`); `policy/` has no data-classification
  list (`TODO(owner)`). The entry model is in the contract, not `control_plane/`, because `ports.py` may not import a plane.
- **Not changed:** `policy/raci.yaml` (no role added or chosen), `risk_tiers.yaml`, `residency.yaml`,
  `capabilities.yaml`, any tier, approver, threshold or baseline. Q38, Q39 and Q41 are not answered. D-16 stays DP8: no
  gate code reads the inventory or the lane (a test checks it). CP3 stays `blocked` on Q38, Q41 and Q39.

### 2026-12-18 · CP2 · Evidence schema v1 and insert-only ledger (item stays `doing`)
- **Changed:** New contract module `app/harness/evidence.py` (the strict `evidence/v1` Pydantic model, `extra="forbid"`, frozen,
  free text capped at 500 characters) and `AuditPort` in `ports.py`, with `AuditWriteError` in `models.py`. New package
  `control_plane/evidence/`: `jsonl.py` (the default fake; refuses a repeated `record_id`, has no update or delete),
  `bigquery.py` (an adapter over an injected client, behind the new `ledger` extra, location checked against
  `policy/residency.yaml`; it imports no Google package), `redact.py` (secret patterns, masking of text copied from
  withheld content, size cap, sensitive keys, and `find_leaks`, which every ledger runs before storing), `gate.py` and
  `scores.py` (the two record builders). `IssueToMerge` takes an optional `gate_recorder` and writes the record after the
  gate decides and before anything acts on it; a failed write escalates (D-01). `evals/run_evals.py --ledger PATH`
  records every gate decision and scored scorer result to a new JSONL file. Tests cover the schema, insert-only
  behaviour, the fake BigQuery client, redaction (a secret, an issue body and a tool payload fed in; none stored), the
  gate and score records, and the gate decision being identical with the ledger on and off.
- **Learned:** The first draft of the leak test failed: the gate's `reason` can carry text from the issue, so the recorder
  now withholds the issue, diff, comments and review findings from every free-text field it writes. `AuditPort` sits in
  `ports.py` (the contract, as CP1 did for `DecisionPort`), not inside `control_plane/`, so both planes can use it; the
  adapters are in the control plane. The gate's reason is the one field that could echo untrusted text, and the
  shingle-based masking is a mitigation, not a proof. A 40-character hex string in free text is masked, but a finished
  record's own hashes and commit SHAs are not treated as leaks.
- **Review follow-up (Copilot, 20 findings, all addressed except one noted):** BigQuery now checks the dataset's real location and
  suppresses the client exception chain; JSONL inserts are atomic across writers and a damaged file is a write error;
  every ledger re-validates the record at the write; redaction masks short withheld copies, scans keys, accepts its own
  placeholders and keeps long identifiers; the gate record holds the effective decision after a reviewer-problem hold
  and the policy hash from when the recorder was built; scorer records keep the task ID and withhold plan and triage
  text; any failure building a record escalates (type only) and the write runs off the event loop; the eval runner
  refuses a ledger path equal to the report path; UUIDs are stored in one spelling. **Not fixed:** BigQuery's
  insert-once guarantee (streaming de-duplication is best effort), documented with `TODO(platform_team)`.
- **Second review round (13 comments):** the vetted record is the only one the ledgers use; JSONL checks every stored line is a
  whole record ending in a newline; masking finds all matches on the original text before masking any; only the numeric
  size placeholder is trusted; keys never enter error paths; validation errors hide their input; digit-bearing tokens
  (account numbers) from withheld text are masked wherever they appear; previous paths and a per-run ID are recorded in
  gate and score records; the writer's IAM now includes dataset-metadata read for the location check. **Open:** whether a
  scorer's rationale should be stored at all (`TODO(AI governance team)`): it is redacted and capped as the item says, and
  pattern matching cannot promise no artefact text survives.
- **Third review round (6 comments):** secret patterns no longer rely on `\b` (an underscore is a word character, so a token inside
  a file name was missed); credential aliases (`api_key`, `client_secret` and others, in any spelling) are sensitive keys;
  identifiers are masked against issue, comment and review text but not against the diff; the JSONL path is resolved, so
  two symlinked paths share one lock; stored lines split on `\n` only. For joining records, eval gate records carry
  `inputs.task_id` (the report rows are unchanged: a random run ID in them would make reports differ run to run).
- **Fourth review round (4 comments):** checks are stored as a list of `{name, state}` entries, so a check named `auth` is a name and
  not a payload key and two names cannot overwrite each other; quoted credential assignments (`"password": "x y"`) are
  masked and refused; credential keys are compared with every separator removed, so `accessToken` matches `access_token`.
  **Not done:** masking changed and previous paths against the issue text (see the PR thread; `TODO(security)`).
- **Fifth review round (11 comments):** lists over the bound (now 1000) keep a SHA-256 digest of the whole list and
  a `*_truncated` flag instead of failing the record or dropping paths silently; `secretKey`/`secret_key` and escaped
  quotes inside quoted values are masked; text is searched in a bounded window; copied numbers followed by a full
  stop are still masked; model IDs, approvers and capabilities are no longer masked against issue text; NaN and
  infinity are refused; an automation's shadow-mode alert hit is in the trace the gate record reads; score records
  carry the run's own policy hash and commit; an eval whose gate record was not stored exits non-zero before any metric.
- **Sixth review round (5 comments):** a ledger file with more than one hard link is refused (two names would take two
  locks); an unterminated quoted credential is masked to the end of the text, including when the work window cuts
  it; digit-bearing copies from a source over 5,000 characters are masked by looking up the output's tokens in the
  source; the eval ledger is created exclusively before any task runs; guard rule IDs past the bound keep a digest.
- **Not changed:** The gate, tiers, thresholds, baselines, golden tasks and policy files. No tracing exporter (O1) and
  no dependency on R3. No Terraform: the dataset and its insert-only IAM are described in `deployment/terraform/README.md`
  and not written or applied (`TODO(platform_team)`). `policy_sha` is null: nothing pins `policy/` to a commit, so that
  one "Done when" box stays open and CP2 stays `doing`. Retention, read access and confirming fail-closed are
  `TODO(AI governance team)`. The BigQuery adapter has never touched a real table: whether `insert_rows_json` accepts
  the JSON columns as written is unverified. The `ledger` extra is a version range, not an exact pin.

### 2026-12-17 · CP1, H6 · Package boundary: control plane and factory, ports, import-boundary tests
- **Changed:** `app/harness/` is split into `control_plane/` (policy loading and validation, residency, skills, golden
  workflow, the merge gate and detectors in `nodes/`, the input guard, the advisory scorers) and `factory/` (the
  reference implementation: workflow, repo context, automations, adapters, bootstrap CLI), with `models.py` and
  `ports.py` as the contract. "Factory" is the Python name for D-20's reference implementation; `agent-template/` is what
  its bootstrap CLI renders and did not move. Each move was one `git mv` commit with its tests, import edits and doc
  links, and the full suite stayed green after each. New: `DecisionPort` and `PolicyPort` in `ports.py`, `GateResult`
  and `PolicySource` in `models.py`, `control_plane/decisions.py` (`MergeGateDecisions`, which calls
  `merge_gate.decide` with the same arguments), `control_plane/policy_source.py` (`LocalPolicy`) and
  `control_plane/model_calls.py`. `IssueToMerge` now asks the merge decision through `DecisionPort`. The scorers
  imported `StructuredLLM`, `ask_structured`, `model_for` and `thinking_for` from an adapter; `StructuredLLM` moved to
  `ports.py` and the helpers to `model_calls.py`, so the control plane no longer imports the factory. H6 is absorbed:
  `tests/app/harness/test_control_plane.py`, `tests/app/harness/control_plane/nodes/test_merge_gate.py` and
  `tests/app/harness/test_ports.py` scan imports statically (absolute, relative, inside functions, `importlib`) and
  import the gate in a fresh interpreter. Each runs on fixtures that break the rule. Failure messages for the layout,
  link and glossary tests now say how to fix the problem (the checks are unchanged). Four adversarial eval tasks pin
  the moved gate paths. Docs, README, AGENTS.md layout and the site follow the new layout. CP1 and H6 are `done`.
- **Evidence the gate is unchanged:** the eval reports from `main` and after the moves were byte-identical (`cmp`), with
  scorers off and scripted, before the four new tasks were added. With them, the 73 earlier rows are identical and the
  only metric that changes is the task count (73 to 77). No threshold, baseline, tier, approval or golden task was edited.
  Tests went from 410 to 430 (new tests only; moved tests changed only in imports and in two assertions, below).
- **Learned:** (1) The CP1 item calls `app/harness/nodes/` tier 3, but `policy/risk_tiers.yaml` has no rule for
  `app/harness/**`, so the gate's code takes the default tier (2). The new tasks pin that; whether the control plane's
  code joins the control-file boundary is `TODO(Security Architecture)`, not decided here. (2) The scorer isolation test
  globbed `app/harness/nodes`, which would have matched nothing after the move and passed silently; it now asserts it
  found `merge_gate.py`. (3) The contract imports `pydantic` for the `StructuredLLM` type variable; it imports no SDK
  and neither plane. (4) Review found that `tamper_check.py` only counts bare `assert` lines, so removing `self.assertEqual(...)` from a unittest-style test is not flagged. That is existing gate behaviour, and CP1 must not change it, so it is left for its own item with its own eval (`TODO(AI governance team)`: confirm it should be added). (5) Pinning policy to a commit SHA (D-20's `PolicyPort`) is not built: `PolicySource.commit_sha` is
  `None` with a `TODO(AI governance team)`.
- **Not changed:** `policy/`, thresholds, baselines, tiers, approvals, existing golden tasks, `agent-template/`,
  `.github/`. `AGENTS.md` invariants were not weakened; the layout bullet and the path in the eval rule were updated.
  `AuditPort`, `InventoryPort` and `PlatformStatePort` come with CP2, CP3 and CP5. The Windows `scripts/e2e.py` was not
  run here (its imports were updated and it was syntax-checked); `docs/WORKLOG.md` and `docs/CHANGELOG.md` history was
  left as written, except link targets.

### 2026-12-17 · CP0: demo environment (written, not applied)
- **Changed:** new `deployment/terraform/demo/` (reviewed Terraform for a sandbox project: APIs, a keyless
  least-privilege agent service account, Data Access audit logs for `aiplatform.googleapis.com`, a regional audit log
  bucket and sink, the Agent Runtime engine, and two Agent Gateways behind `enable_agent_gateway`, default off) and
  `deployment/demo_agent/` (a small ADK document-processing agent, its container entrypoint and four synthetic
  documents). Project ID, billing account and parent are variables with no default. Tests:
  `tests/deployment/` (agent logic, config, server, and static checks on the Terraform: region, no `global`, no
  secrets, pinned providers, only confirmed resource types). `tests/docs/test_links.py` now also checks Markdown under
  `deployment/` (it covered only `docs/`, `README.md` and `AGENTS.md`, so the new README was not being checked).
  `deployment/terraform/README.md` says how to create, inspect and tear down; CP5, CP6 and CP7 name the environment as
  their live target. CP0 is `doing`, with its first box ticked.
  Review fixes in the same PR: the demo server validates envelope field types, returns 400 only for parsing errors,
  and logs a fixed message with the exception type (no text or traceback, which could hold a prompt); amounts accept
  commas only as thousands separators; provider pins are `~> 8.12.0` and `~> 2.8.0`; the secrets test reads tracked
  files and checks the ignore rules instead of scanning the working tree.
  Second review round: the Agent Runtime service agent now gets `roles/artifactregistry.reader` and the engine depends
  on it (Google's Terraform page requires it; the first version left it out); `route_for_review` validates what the
  model passes it (blank, null, string or non-finite values count as missing); the tools moved to `tools.py` so their
  outcomes are tested offline. A model-backed behaviour eval for the prompt is not added: it is recorded as an open
  item on CP0.
  Third review round: the agent identity has a custom role with `aiplatform.endpoints.predict` only (Google's role page
  shows `roles/aiplatform.user` includes `reasoningEngines.create`, `update` and `delete`); the source archive is built
  from an explicit allow-list that names each file, the four documents included, with no wildcard (checked by planting
  `.env` and `documents/credentials.txt` and listing the archive); an overflowing
  integer total is treated as invalid; the engine has two preconditions, so it is not created without a gateway or a
  recorded decision on egress, and a recorded decision on the global log buckets. Not fixed, only recorded: the
  service agent's existence in a new project, and the global log buckets themselves, which the provider cannot move.
  Fourth round: the engine now depends on the audit config and the regional sink, so no entry is logged before they exist
  (earlier entries are not backfilled into the bucket CP6 reads).
  Fifth round: the demo server accepts only a bundled document's file name and builds the model prompt itself, so a
  pasted real document cannot reach the model (CP0 and the egress exception are for synthetic documents only).
  Sixth round: the `enable_data_access_logs` switch is removed, so the engine cannot run without Data Access audit logs.
- **Learned:** Terraform 1.17.3 and the google, google-beta and archive providers were fetched from
  `releases.hashicorp.com` (checksums and HashiCorp's signature verified) because the registry is not reachable
  here. `terraform validate` caught a real error (a project name cannot contain brackets). The provider schema
  confirms `google_vertex_ai_reasoning_engine` (Agent Runtime), `google_agent_registry_service` and
  `google_network_services_agent_gateway`. Google's pages say supported runtimes register agents automatically, so no
  registry resource is declared. A gateway needs `identity_type = "AGENT_IDENTITY"` with `service_account` unset, and
  an Agent-to-Anywhere gateway denies all outbound traffic until an IAM access policy allows a registered
  destination; that policy is a commented block because the Gemini endpoint's registry name is unknown. The brief
  said the CP0 heading and Status line were duplicated in `docs/ROADMAP.md`; in this checkout they appear once, so
  nothing was removed.
- **Not changed:** `app/`, `policy/`, `evals/`, `agent-template/`, `.github/`, `site/`. Nothing was applied, and no
  gate, threshold, golden task or existing test was changed. Open: the project, billing and apply rights, Q37
  (gateway, model availability), the minimum model role, the global `_Default` log bucket, a cost figure and a state
  backend (`TODO(platform_team)`, `TODO(security)`).

### 2026-12-16 · Simplify 0/5 to 5/5: story spine, vocabulary, concept map, one brand
- **Changed (series of six PRs, all based on `simplify/00-foundation`):** PR 0 adds the story spine, vocabulary
  table, status rule, concept map and "Agents built elsewhere" to `docs/tech/CONTROL_PLANE.md`, replaces its
  metaphor table with a pointer to the story page, renames "Two planes" to "Three layers", swaps the brand to
  **Agent Control Plane** on every site page, adds placeholder `gate.html`, `architecture.html`, `roles.html` and
  `start.html` to the nav and footer, aligns the glossary (new terms: Agent Control Plane, Reference implementation,
  Status labels) and adds `tests/site/test_vocabulary.py`, marked `xfail` until the pages are clean. PRs 1 to 5
  rebuild the home page, split How it works into the gate and architecture pages, apply the vocabulary to the story,
  roadmap, trust and FAQ pages, add the roadmap items (CP0, CP8, CP9, H8, the accountable-owner question and the
  recommended order), and sweep the remaining docs. The last PR to merge removes the `xfail`.
- **Learned:** "governed exactly like" overstated what the control plane can do for agents built elsewhere: until
  they are onboarded, Reconcile is the only control. The template's garage and vehicle sample data clashes with the
  metaphor; H8 replaces it, with evals, in a later PR.
- **Not changed:** `app/`, `policy/`, `evals/`, `agent-template/` and `.github/`.

### 2026-12-16 · Simpler site: How it works, Trust and FAQ pages; control plane on the site
- **Changed:** the home page (`site/index.html`, about 10,800 words in 13 sections) is split. The home page keeps the
  hero, the pillars and what the control plane is not, a new "Go deeper" strip, the persona switcher and getting
  started (about 2,100 words). New `how.html` holds the full control-plane description, which was only in
  `docs/tech/CONTROL_PLANE.md` before: two planes, the contract and ports, DDRR, where today's code sits, what Google
  provides and what we build, regions and the evidence-record sketch, beside the stage × DDRR matrix, the merge-gate
  replay, the architecture and the delivery lanes. New `trust.html` holds safety, sources and validation; new
  `faq.html` holds the FAQ and the comparison. Status moves to the top of `roadmap.html`. The nav drops from 12 links to
  7 (How it works, Story, Roadmap, Trust, FAQ, Glossary, Get started). Site links that sent readers to
  `CONTROL_PLANE.md` now go to `how.html`; only source citations still point at the doc. Section text is moved, not
  rewritten, apart from new intros and the architecture section's heading. `docs/tech/SITE.md` and
  `docs/tech/CONTROL_PLANE.md` say the two must stay in step. The expected-pages list in `tests/site/test_pages.py`
  gains the three pages; no other test changed. `main.js` is unchanged.
- **Refreshed:** the test count on the home page badge and the roadmap page's status snapshot, 356 to 407 (the
  snapshot is now dated 16 December), and the figures and file names in `docs/tech/SITE.md` "Keeping the site true".
- **Checked:** every site test (links, anchors across pages, same nav everywhere, headline figures, no third-party
  loads) passes; each page renders with no console errors and no sideways scroll at 1280 and 390 pixels wide.

### 2026-12-16 · Site test covers the control-plane milestone (tests only)
- **Changed:** `tests/site/test_pages.py` gains `test_roadmap_page_covers_the_control_plane_milestone`. The existing
  milestone check only matches `M\d+` rows, so the CP card on `site/roadmap.html` could drift or vanish unnoticed. The
  new test checks that the `| **CP** |` row's range (CP1–CP7) matches the `### CPn` item headings in `docs/ROADMAP.md`,
  that the CP card is the first milestone card, that its refs line names the last CP item, and that its status agrees
  with the items, both ways round ("all to do" only while every item is `todo`, and a DONE badge only once every item is
  `done`). The existing `M\d+` count of 13 is unchanged.
- **Checked:** the test fails when the card's id, its refs line or the roadmap's CP range is changed, and passes on main.
  Follow-up from a review comment on #24.

### 2026-12-15 · Pivot to a governance control plane on Gemini Enterprise (docs and site only, PRs 0 to 4)
- **Series:** six draft PRs: #20 (PR 0), #23 (PR 1), #22 (PR 2), #24 (PR 3a), #25 (PR 3b) and #21 (PR 4). PR 0 (`pivot/00-foundation`) holds the decisions and the canonical description. PRs 1
  (`pivot/01-roadmap`), 2 (`pivot/02-core-docs`), 3a (`pivot/03a-site-main`), 3b (`pivot/03b-site-story`) and 4
  (`pivot/04-naming-sweep`) branch from it and each owns a separate set of files, so they do not conflict. Merge PR 0
  first, then the rest in any order. Only this entry and the matching changelog entry record the series; no other PR in
  it touches the work log or the changelog.
- **PR 0 changed:** decisions D-20 to D-23 (proposed, owners `TODO(owner)` and `TODO(security)`) in the roadmap's
  decision table and `DECISIONS.md`; new `docs/tech/CONTROL_PLANE.md`, listed in `docs/tech/README.md` and
  `docs/README.md`; glossary terms in both `docs/GLOSSARY.md` and `site/glossary.html` (Agent Gateway, Agent Identity,
  Agent inventory, Agent Registry, Cloud Audit Logs, Cloud Logging, Control plane, CP1 to CP7, DDRR, Drift, Evidence
  ledger, Gemini CLI, Gemini Enterprise, Gemini Enterprise Agent Platform, IAM access policies, Implementation plane,
  Reconcile, Stage-gate engine; Agent Runtime, Antigravity and Vertex AI updated); Q36 to Q40 in `OPEN_QUESTIONS.md`;
  a placeholder `site/story.html` with a "Story" link in every page's nav, the expected pages in
  `tests/site/test_pages.py`, and a row in `docs/tech/SITE.md`.
- **PRs 1 to 4 changed:** the roadmap (milestone CP, Control plane MVP, with CP1 to CP7, and the priority moves and
  re-scopes listed in the PR); the vision, architecture, README, FAQ and delivery docs; the main site pages; the story
  page with its own stylesheet and SVG scenes; and Google product names in the technical docs. See each PR.
- **Checked against Google's documentation (15 December 2026):** Agent Identity gives each agent a SPIFFE-based,
  cryptographically attested identity; Agent Registry is the directory of approved agents, tools, MCP servers and
  endpoints; IAM access policies grant access to registered destinations; Agent Gateway enforces policy and has an
  audit-only mode (`iamEnforcementMode: "DRY_RUN"`); Model Armor integrates with Agent Gateway; Agent Platform writes
  Admin Activity, Data Access and System Event audit logs; Gemini Enterprise writes usage audit logs to Cloud Logging;
  Antigravity's admin settings cover sandboxing, web and MCP access and audit logging. Location pages list Agent
  Identity (GA), Agent Registry, Agent Runtime, Agent Gateway and Model Armor in `australia-southeast2`.
- **Could not verify:** Antigravity's residency (Q36); Model Armor's feature level and Agent Gateway in Melbourne, the
  Gemini Enterprise app's Australian location and per-model availability (Q37); two Antigravity enterprise limits seen
  only in search excerpts (Q40). The Antigravity product site could not be reached from the session.
- **Learned:** the site's repository-link test rejects a link with an anchor, so site links into the docs point at the
  page, not a heading. The milestone-count test only counts `M` codes, so the new `CP` milestone does not change it.

### 2026-12-15 · Comparison with an internal, spec-driven software factory (docs only, anonymous)
- **Changed (docs only):** new `docs/tech/comparisons/INTERNAL_FACTORY.md`, with a row in the comparisons README, `docs/tech/README.md`
  and `docs/README.md`. Publication mode: anonymous (the project is not named, and nothing is quoted or copied). Short entries
  were added to `PROMPTS.md` ("From the internal-factory comparison") and one invariant line to `AGENTS.md` (observation is not
  action).
- **Roadmap:** R9 (M2, pin the approved plan by content hash) and O6 (M4, a findings ledger with recurrence counts, linked from
  O3) added as `todo`. W3's "Done when" gained the evidence-bundle format, and H7 gained a check that the commands and paths in
  `AGENTS.md` exist (both still `todo`). "Consider" notes were added to R1, R3, R4, R5, H4 (which stays `done`), O1, O2 and D-15.
  Q35 was added to the roadmap and to `OPEN_QUESTIONS.md`. R9 went in M2 and not M0, because M0 is shown as finished on the site.
  The glossary's code ranges (O1 to O6, R1 to R9, Q1 to Q35) and the M2 and M4 cards on the site were updated to match. No
  existing item's status changed.
- **Read:** a private repository, read-only, at commit `e704645`: its architecture description, vocabulary file, operations
  note on evidence packets, operator guidance, and the headings of its standards document and decision log. No code and no test
  was read and nothing was run, so every statement about the factory is what its own documents say.
- **Checked against the code and docs:** the reviewer runs only after the build's checks pass, and review findings go to the builder
  after an input-guard scan (`workflow.py`, with `test_ci_failure_feeds_back_then_succeeds`); `merge_gate.decide` calls no model and
  takes the reviewer's `approved` flag as input; `HumanGate.approve_plan` has no expiry; the Copilot builder reports 0 tokens; a
  search found no merge queue or `merge_group` anywhere in this repository; `tests/docs/test_links.py` checks links and anchors
  only; `AGENTS.md` and `PROMPTS.md` are tier 3 paths, so this PR needs AI governance and security approval.
- **Could not verify:** whether any statement in the factory's own documents is true of its code. The page says so.

### 2026-12-15 · Comparison with Microsoft Research's AgentOpt series (docs only)
- **Changed (docs only):** new `docs/tech/comparisons/AGENTOPT.md`, with a row in the comparisons README, `docs/tech/README.md`
  and `docs/README.md`. It maps the series' four parts (harness, skills, evaluators, training environments) and Vertex AI's
  prompt optimiser onto the harness. Decision: nothing is adopted as a package. Freehand is noted as a possible candidate
  for D1's fallback builder, only inside a sandbox, and is not adopted. Short sections were added to `PROMPTS.md`
  ("Changing a prompt or a skill"), `SCORERS.md` ("Calibration (planned, not built)") and `skills/README.md`.
- **Roadmap:** E4 (M5, evidence for skill and prompt changes) and O5 (M4, scorer calibration from disagreements) added as
  `todo`, with the M4 and M5 rows, the references and a "Consider" note on O3 (SkillOpt-Sleep, only as an
  automation-opened issue, not planned yet). Q33 and Q34 added to the roadmap and to `OPEN_QUESTIONS.md`. The glossary's code
  ranges (E1 to E4, O1 to O5, Q1 to Q34) and the M4 and M5 cards on the site were updated to match. No existing item's status
  changed.
- **Read:** the six projects' repositories were cloned (read-only) and read at the commits named on the page, because
  `microsoft.github.io` and `arxiv.org` are outside the cloud session's network allowlist. The series page, SkillLens's project
  page and EvalOpt's technical page were read from their source files in those repositories, not from the deployed pages. No
  paper was read. The SkillOpt post and the two Vertex AI pages were read through a fetch tool that summarises, so only wording
  confirmed by a second query is relied on.
- **Checked against the code and docs:** `sandbox_builder.py` raises `NotImplementedError`; `skills.lock.yaml` is empty and
  `skills.py` accepts only the `instructions` capability; the template pins its skill in `agent/prompts.py`, and
  `garage-skill.json` has one rubric case with no run without the skill; the holdout README says a reviewed isolation design
  is still needed and E3 is `doing` with the holdout box unticked; the builder sees "Attempt n of N" and R5 plans the caps;
  `policy/residency.yaml` allows `australia-southeast1` and `australia-southeast2`; `PROMPTS.md` and `skills/README.md` match the
  tier 3 patterns (`**/*prompt*.md`, `**/skills/**`), so this PR needs AI governance and security approval.
- **Could not verify:** every figure in the series is the authors' own. The "skills can reduce performance by 5 to 10%" claim
  from a secondary summary is not in any primary source I could read (SkillLens's project page says 75% of pairs help and 25%
  show negative transfer, which is what the page uses). The brief named arXiv 2611.07372 for EnvOpt, while the series page and
  the repository give 2611.41901: neither paper was read. Resource2Skill's +11.9 and EnvOpt's +16.2 are from the series page
  only. Whether either Vertex AI optimiser runs in an Australian region (neither page lists one) is Q33, not a fact. The
  baselines SkillOpt compares against (GEPA, TextGrad, Trace2Skill, EvoSkill) are named from the post and were not evaluated.
- **Not changed:** no code, policy, eval, gate, threshold, baseline or golden task, and no dependency.

### 2026-12-14 · Comparisons with OpenAI's Symphony and harness engineering (docs only)
- **Changed (docs only):** new `docs/tech/comparisons/` folder with a README, `SYMPHONY.md` and `HARNESS_ENGINEERING.md`.
  `OPEN_FACTORY_SPEC.md` moved there from `docs/tech/`: its own relative links were adjusted, and every link to it was
  updated (`docs/README.md`, `docs/tech/README.md`, `AUTOMATIONS.md`, `SCORERS.md`, the roadmap and the changelog). The link
  in the 2026-12-08 entry below was repointed so the link test passes; the old entries' text is otherwise untouched, and the
  path in backticks in the entry after this one still names the old location, as it was true then.
- **Read:** the posts as PDF prints and `SPEC.md` as a file, all saved by the project owner, because `openai.com` did not
  resolve from the cloud session. The spec copy's commit is not recorded and it was not compared with GitHub. Sections of the
  spec not read closely are listed on the Symphony page. The PDF text layer was used as well as the page images, because the
  images clip some lines (the post's point about lint messages that carry fix instructions is only in the text layer).
- **Checked against the code and docs:** `AGENTS.md` is 39 lines and the template's is 28; `test_links.py` covers links and
  anchors in `docs/**/*.md`, `README.md` and `AGENTS.md` only (not `CLAUDE.md`, the site or the template);
  `test_layout.py` fails a test file over 350 lines (`AGENTS.md` says "under 350", and exactly 350 passes); an automation can
  only open an issue (D-18); `auto_merge_tiers` is empty at phases 1 and 2 and the repo runs at phase 1; `GitHubPort` has no
  merge call; the triage, planner and reviewer agents are built with no tools; the nodes import only models, policy, the policy
  schemas, ports and each other; `docs/tech/PROMPTS.md` is tier 3 by the prompt-file rule, so a docs-only gardener could not
  touch it; and the documentation index's technical table lacks the Scorers and Prompts pages.
- **Roadmap:** H5, H6 and H7 added to M7 as `todo`. "Consider" notes added to R3, R4 and R5. Q31 and Q32 added. The M7 row,
  the references and the glossary's code ranges (H0 to H7, Q1 to Q32) updated, and the M7 card on the site. Item (d) in the
  brief became notes, not a fourth item, because the brief said not to add "Done when" boxes.
- **Found, not fixed:** G3, G4 and G6 are `done` but no work-log entry names them. H7 includes fixing that, because its check
  would fail on them today. `docs/README.md`'s technical table omits Scorers and Prompts, which H7 asks the owner to decide.
- **Could not verify:** the post's figures; the contents of pages the posts link to; whether the spec copy is current; what
  credentials GitHub gives a Copilot session; how a blocker is recorded on a GitHub issue (`TODO(verify)` in R4). Neither
  the repo nor either post gives "adopt orchestration once a single runtime is the bottleneck" as advice, so the Symphony
  page says none was found rather than stating it. Neither post says who owns the risk, so the harness-engineering page cites
  what the post says about throughput and does not attribute more.
- **Not changed:** no code, policy, eval, gate, threshold, baseline or golden task, and no existing item's status.

### 2026-12-14 · Open Factory Spec alignment refresh (docs only)
- **Changed (docs only):** `docs/tech/OPEN_FACTORY_SPEC.md` now names the spec revision checked (commit `a2e08ab`, 10
  December 2026, still `schemaVersion` 0.1) and states the fields from `schemas/scorer.schema.json` and
  `schemas/automation.schema.json`, which were read from a clone of the spec. The Benchmarks row says "Planned in E1"
  (E1's "Done when" already lists the SHA-pinned replay base). "Deliberate differences" gains the scorer and automation
  narrowings, each with its reason. The open-questions row on the shape of `workers` is removed. The README's `evals/`
  row and ground rules were extended (D-18, D-19).
- **Checked against the code:** `ScorerDefinition` refuses a `workers` list longer than one, `stages`, and every unknown
  key (so `output`, `model`, `runner`, `secrets`, `mcpServers` and `x-` keys too); `AutomationTrigger` takes exactly one
  of `schedule` or `alert`. All were exercised with throwaway definitions, none committed.
- **Correction:** the O4 entry below says the schemas could not be read and the `workers` shape was unconfirmed. That was
  true then and is superseded by this entry; the old entry is left as history.
- **Not changed:** no code, policy, eval, gate, threshold, baseline or golden task. No roadmap item changes status.
  `site/` does not mention the spec, so it needed no change.

### 2026-12-14 · Test layout mirrors the repository (part of H1)
- **Changed:** The 25 loose `tests/test_*.py` files became a tree that mirrors the repo: `tests/app/harness/...` for
  `app/harness/...`, plus `tests/evals/`, `tests/docs/`, `tests/site/` and `tests/agent_template/` (Python names cannot
  have a hyphen, and pytest skips `.github`, so `agent-template/.github/workflows/` is `tests/agent_template/github_workflows/`).
  The four biggest files (`test_scorers` 573 lines, `test_automations` 594, `test_adk_agents` 516, `test_workflow` 458) are
  folders of themed files named after their module, with shared code in `helpers.py`. `test_bootstrap`,
  `test_capability_check`, `test_model_armor_scanner` and the glossary tests in `test_site` were split by the module each
  test covers. Every test folder is a package, so two files may share a name. `tests/helpers.py` holds `ROOT`.
- **Guard:** `tests/test_layout.py` fails for a test file with no matching source file, a folder without `__init__.py`,
  a stray non-test module, or a test file over 350 lines. `AGENTS.md`, `docs/CONTRIBUTING.md` and the architecture
  table say the same.
- **Evidence:** The collected test names are identical before and after (404 names), and the full suite passes with
  three more tests (the layout guard). No test body was edited except where it found the repo root.
- **Learned:** `**/test_*.py` still matches every moved file, so the tier rules, the tamper check and the capability
  ignore list are unchanged. `__init__.py` and `helpers.py` are not `test_*.py`, so a PR that changes them is tier 2
  (human approval), like `conftest.py`. `AGENTS.md` is a tier 3 file; two lines changed.
- **Not changed:** no gate, tier rule, baseline or golden task, and no test skipped or weakened. `agent-template/tests/`
  (the generated agent's own tests) was left alone.

### 2026-12-14 · Repository hygiene: smaller files that are easier to review (part of H1)
- **Changed:** Four behaviour-preserving splits, no new behaviour. (1) The work log moved out of `docs/ROADMAP.md`
  (now about 1,870 lines) into this file; `AGENTS.md`, `docs/README.md`, `docs/CHANGELOG.md` and
  `docs/CONTRIBUTING.md` point here. (2) `evals/golden_tasks/adversarial_tasks.yaml` (65 tasks) became six themed
  `adversarial_*.yaml` files: guard, gate, tamper, capabilities, context and scanners, problems and automations.
  (3) `evals/run_evals.py` `main()` was split into small functions, and the scorer report builder moved to
  `harness.scorers.scorer_report`. (4) `app/harness/policy_validation.py` became a package (`schemas.py`,
  `automations.py`, `loader.py`) that re-exports every public name, so imports are unchanged.
- **Evidence:** All 65 adversarial tasks are identical by id and content before and after. The eval report rows and
  metrics are identical to `main` (75 rows, exit 0), with scorers off and scripted. The old and new policy schema code
  compare equal by syntax tree except two path depths and one `default_factory=list` (needed by the lint rule once the
  base class lives in another module; behaviour is the same).
- **Learned:** `AGENTS.md` is a tier 3 file, so its one-line layout change needs the security approvers. `workflow.run()`
  (164 lines) was left alone on purpose: R3 will rework it. Older entries below still name `policy_validation.py` and
  the old task file; they are history and are not rewritten.
- **Glossary order:** every table in `docs/GLOSSARY.md` and `site/glossary.html` is now alphabetical by its first
  column (case, bold marks, backticks and leading punctuation ignored). A new `AGENTS.md` invariant says to keep it that
  way, and `test_glossary_tables_are_alphabetical` fails if either file drifts. No term was added, removed or reworded.
- **Not changed:** no gate, tier rule, approval, threshold, baseline or golden task, and no test was skipped or
  weakened. No roadmap item changes status; H1 stays `doing`.

### 2026-12-14 · O4 advisory scorers for finished runs
- **Changed:** Added `app/harness/scorers.py` (loader and validator for `evals/scorers/<slug>/scorer.md`, deterministic
  sampling, the scorer agent on `ask_structured`, a per-scorer summary), `RunArtefacts` on `TaskOutcome` (in memory
  only; it cannot be copied or serialised), a `ScriptedScorerLLM` fake, and `run_evals.py --scorers off|scripted|live`
  with a separate `scorers` report section. Two examples, `plan-quality` and `review-grounding`. `evals/scorers/**`
  joined the tier 3 `harness-controls` rule, with the adversarial task `adv-gate-scorer-rubric-change` and a policy
  test. CI runs `--scorers scripted`. New [Scorers](tech/SCORERS.md) page; D-19, Q29 and Q30; pointers from E1 and O3.
- **Learned:** The brief called the decision D-17, but D-17 and D-18 were taken, so it is **D-19**. Its "H3" (problem
  reporting, thinking config) is H4. Scorer names are unique because the folder name must equal `name`. The spec's
  JSON Schemas under `schemas/` could not be read, so the exact `workers` shape and any other optional fields are
  `TODO: UNCONFIRMED`; we reject unknown keys. The diff is not an input yet: the reviewer does not see it (R7), and a
  scorer should not grade the reviewer on evidence it never had. A score must equal its label's rubric score, so a
  model cannot report a label and a number that disagree.
- **Not changed:** no gate, tier rule, approval, threshold, baseline or cap, and no existing golden task. The gate
  replay on the site is unchanged because no gate output changed. Live scoring was not run (it needs a model and costs
  tokens). Storing scores (O1), harvesting (O3), calibration (Q30) and real runs to score (E1) are separate work.

### 2026-12-14 · R8 automations: scheduled and alert-triggered issues
- **Changed:** Added `policy/automations.yaml` and `policy/automations/<name>.md`, validated strictly in
  `policy_validation.py`, and `app/harness/automations.py` (load, render, fire). An automation only opens an issue with
  its `agent:*` route label and an `automation:<name>` label. `GitHubPort` gains `create_issue` and `find_open_issues`
  (fakes only; real is `TODO(R2)`). `agentic-bootstrap automations check|fire` (dry-run only) and
  `.github/workflows/automations.yml` (`permissions: {}`, dry-run, no schedule while none is enabled). New `alert`
  input-guard surface (`policy/input_guard.yaml`, `GUARD_SURFACES`). The eval runner can fire an automation
  (`automation:` task key). Added one golden and two adversarial tasks, and two disabled examples. New docs
  [Automations](tech/AUTOMATIONS.md) and [Open Factory Spec](tech/comparisons/OPEN_FACTORY_SPEC.md); D-18, Q27, Q28; R4 and R5 notes.
- **Learned:** The brief called the decision D-16, but D-16 and D-17 were taken, so it is **D-18**. The brief's "H3" is H4
  (H3 was the agents-cli rename); R8 follows H4's pattern for a new guard surface and for category-only reasons. PyYAML
  reads the bare key `on:` as `True`, so the cron test reads `doc.get("on", doc.get(True))`. The Open Factory Spec's
  MUST NOTs for automations are in `SPEC.md` section 5.4; `docs/automations.md` has none. Anyone with triage access can add an
  `automation:<name>` label, so the real `find_open_issues` must count only issues the GitHub App opened (`TODO(R2)`).
- **Not changed:** no gate, tier, threshold, baseline, approval or cap. The shipped examples stay disabled. Enabling one,
  live creation (R2), alert ingress (R4) and R5's controls are separate work.

### 2026-12-14 · H4 unhobble prompts and agent signals
- **Changed:** Builder instructions lead with the goal, then the acceptance criteria, then the plan as a suggested
  approach the builder may depart from. Builder feedback says "Attempt n of N". Triage, plan and review output
  gain an optional `problem` (category plus a capped detail). A triage or plan problem escalates; a reviewer
  problem is recorded and holds a would-be auto-merge for human approval. Reasons and errors use the category only,
  and the detail is traced only after a clean scan on the new `agent_problem` input-guard surface
  (`policy/input_guard.yaml`; the two new trace nodes are added to `policy/golden_workflow.yaml`). The template's
  `AGENTS.md`, builder profile and `prompts.py` give reasons for each rule. `HARNESS_THINKING_DEFAULT` and
  `HARNESS_THINKING_<ROLE>` set effort. Added [Prompts](tech/PROMPTS.md), Q24 to Q26, and follow-ups on R5, R7, I3
  and E1. Four dry-run tasks added (two golden, two adversarial).
- **Learned:** H3 was already taken, so this item is H4. `InputGuard` treats a surface missing from
  `input_guard.yaml` as clean, so a new scanned surface must be added there and to `GUARD_SURFACES`.
  Until R7, a reviewer that only sees file names will often report `missing_context`, which holds auto-merge.
- **Not changed:** no gate, tier, threshold, baseline, iteration or token cap; the `Builder` and `Reviewer` ports.
  The live before/after comparison waits on E1, and the builder's "Problems" section is not parsed yet (`TODO(R2)`).

### 2026-12-08 · H3 agents-cli v1.9.0 variable rename and telemetry
- **Changed:** `assert_model_backend` accepts `GOOGLE_GENAI_USE_ENTERPRISE` or the deprecated
  `GOOGLE_GENAI_USE_VERTEXAI`. Both set and disagreeing is refused, even under `HARNESS_ENV=local`, so a stale
  value cannot override the new one. Error text names the new variable first. Added
  `AGENTS_CLI_TELEMETRY=0` as workflow-level env in `agent-checks.yml` and `copilot-setup-steps.yml`. Updated
  README, Getting started, Security, the site and the adapter docstring.
- **Not changed:** no gate, threshold or baseline. Harness `ci.yml` does not run `agents-cli`. The template has
  no `.env` example, so none was edited. No residency adversarial eval exists to extend; unit tests cover it.

### 2026-11-27 · DP1 delivery lanes, personas and platform scope
- **Session:** a stakeholder feedback session on the harness demo. It was well received but called "small in
  thinking". The sponsor wants the bigger picture before more controls are built. People are recorded by role
  only, and nothing about a client, team or programme is recorded here.
- **Feedback themes:** (1) the harness is not the delivery process: separate the controls from a lane-based path
  (prototype and verify, then hardening) that guides different personas, possibly through a UI or CLI, with
  verification against a golden data set and evals, and formal security once an MVP is ready; (2) map the eight
  golden stages onto how agents combine to reach a demo-ready state; (3) incorporate security, control and
  software-practice standards, including engineering-excellence and AI-engineering standards; (4) readiness: the
  design is from theory, documentation and experience, untested on real work, with the security team members and
  escalation process unknown; (5) platform scope: a full multi-agent system that accounts for Google services,
  integrations, identity and adjacent technologies, not small experimental agents; (6) reliability built in:
  CI/CD checks, developer-agent skills that flag missing data, and an adversarial reviewer; (7) review the RACI
  to give application teams autonomy and keep central review where necessary.
- **Changed (docs and site only):** added `docs/DELIVERY.md` (layers, who runs the process, lanes, demo-ready and
  MVP-ready, exit requirements with what enforces each, a proposed lane-aware RACI, reliability, standards) and
  `docs/PERSONAS.md` (one section per policy role). Rewrote the VISION idea and overall picture, and added
  platform scope and a maturity statement. Added D-16 and D-17 (Proposed, owner unassigned, Built: No), Q19 to
  Q23, milestones M10 (delivery process), M11 (platform scope) and M12 (pilot on real work), and items DP1 to
  DP11. Updated the glossary, docs index and the site. W5 now says "external process orchestrator".
- **Not changed:** `policy/`, `app/`, `evals/`, `agent-template/` and `.github/`. D-16 would relax
  `base_approvers` in early lanes, so it needs owner sign-off, an eval and a trusted lane source first (DP8). No
  tier, approver, threshold or gate rule changed, so no new eval.
- **Learned:** most exit requirements in the lanes have no enforcing control yet, and "Built" only means the
  check exists and is tested: nothing is enforced on real PRs until R1, which is blocked by R2. The egress exit is
  only partly built (`capability_check.py` adds approvers, the spec's declared hosts are not read at run time,
  and the network-level step is W1).
- The test that counts milestones on `roadmap.html` is now an exact count of thirteen. It still checks that every
  milestone has a card.

### 2026-11-26 · Site refresh: roadmap and glossary pages, accuracy pass
- Rebuilt the site's status, blockers, golden-path stage states, architecture views and headline figures from the
  repo as it stands (265 tests, 65 scored golden tasks, two open gaps, six required checks). Added `roadmap.html`
  (milestone value, next steps, waiting-on-people table) and `glossary.html`. Added eight gate-replay scenarios taken
  from golden tasks. Human decisions now use orange instead of indigo in the loop diagram, with text labels.
- Replaced "TODO: UNCONFIRMED" on the site with "to be validated" wording. The docs keep their own marker.
- Re-checked vendor facts, with the page for each in the site's validation log. R2 holds: the issue-assignment APIs
  need a user token and the agent-tasks API refuses installation tokens. D-10 holds: GitHub's
  [Copilot with data residency](https://docs.github.com/en/enterprise-cloud@latest/admin/data-residency/github-copilot-with-data-residency) lists the US and EU only (D1 now records this). The generative AI locations
  page lists Sydney and not Melbourne for Gemini. AGENTS.md, C4 and the CNCF article were read and match. Still
  unchecked: `genai.owasp.org`, the Gitleaks `v8.30.1` release binary and its SHA-256, and the tag names behind the
  Pages action pins.
- Docs fixed on the way: `ARCHITECTURE.md` (request parser, `RequesterAccess`, template preflight, coverage and
  eval comparator, CI steps, `armor` extra), glossary roadmap codes (D-15, Q18, M9, I1 to I7) and a stale blocker row
  (I1 became I7). A scan of the other docs fixed the README run commands and Layout table, template README paths,
  VISION, FAQ, SECURITY, GETTING_STARTED, EXAMPLES (the real `plan` output), the ADK port note and the skills note.
  The ADK version note was cross-checked: google-adk 2.14.0 (the `uv.lock` pin) and 2.15.1 were installed in clean
  environments; the symbols the adapters use exist on both, `ModelArmorPlugin` blocks on screening failure by default,
  and 82 adapter, scanner and workflow tests pass on both. `INPUT_GUARD.md` and `ADK_PORT.md` now say so. The OWASP
  agentic applications page was read and matches. `github.com` release pages are still blocked, so the Gitleaks
  `v8.30.1` binary and the tag names behind the Pages pins stay unchecked. No policy, gate or node behaviour changed,
  so no new eval.

### 2026-11-26 · E3 coverage, quality and preflight
- Added required `coverage` and `quality` jobs and policy entries. The 80% starter coverage mark
  is enforced; quality runs Ruff, its complexity rule and ty. Added adversarial evals for missing checks
  and edits to the coverage helper, and starter tests exceeding the coverage mark.
- Added base-revision static parsing, Gitleaks and an input tripwire ahead of dependent jobs. Added
  a fail-closed regression comparator, not yet wired to live evals. AI Governance approves the baseline.
  The user accepts GitHub Actions credential exposure risk; scans do not provide isolation.
- Live eval regression, an accepted baseline, holdout isolation and live end-to-end verification remain
  open; see Q18. E3 stays doing.

### 2026-11-26 · I1 request form and offline parsing
- Added the GitHub request form, strict deterministic draft model, review-only spec and brief mapping,
  repository-access port, property tests and offline parsing eval cases. Unauthorised requests are refused;
  no input is sent to a model and no capability or build is authorised by a draft.
- Q13: any person with repository access may request an agent. The hosted access lookup remains I7.
  Sponsorship before spending or branching was not specified and is tracked separately as Q17.
- Q6: the AI governance team is the contact for reference template access. W2 remains blocked until
  access is actually available.

### 2026-11-25 · Project site for GitHub Pages
- Added `site/`: a static, no-build, no-third-party-requests project site (vision, golden workflow, a replay of
  documented merge-gate outputs, C4 architecture, safety controls and limits, status, comparison with public
  tools, getting started, FAQ and sources), with hand-drawn SVG art. Added `.github/workflows/pages.yml`
  (SHA-pinned official Pages actions, least-privilege permissions; zizmor offline run clean),
  `tests/test_site.py` (links, anchors, assets, no third-party loads, pinned workflow) and `docs/SITE.md`
  (deploy steps, maintenance rules, sources, image prompts).
- No policy, gate or node behaviour changed, so no new eval. The site makes claims about the repo, so the
  tests fail on dead links into the repo.
- Learned: `docs.github.com`, `adk.dev`, Google Cloud docs, `agents.md`, `c4model.com` and OWASP were not
  reachable from the build session. Copilot, Vertex AI region and Workload Identity Federation statements
  are cited to this repo's docs only. TODO(verify) once those hosts are reachable.
- Open: publishing a Pages site makes it public by default. Whether that is acceptable for a repo marked
  "not yet reviewed by security" is for the AI governance team and security team (Q-new, not yet numbered).

### 2026-11-25 · Added M9 (agent intake and authoring) to the roadmap
- Planning only; no code. Added decisions D-13 to D-15, milestone M9 with items I1 to I7, and open
  questions Q13 to Q16. Scope: an `AgentRequest` issue starts an intake agent that interviews the
  requester on the issue, uses `agentic-bootstrap` to add an LLM-authored agent to the division's agent repo,
  checks it (including cross-model review), and takes tailoring through comments.
- Design choices (individual attribution omitted): the agent is authored as Python in the repo (not a declarative runtime);
  humans approve every sensitive capability; the first build is a local prototype against fakes; the
  agent lives in the division's existing repo; the agent draws only on a curated connector library;
  the reviewer is a different model family where residency allows.
- Consequence to watch: under D-02 everything the intake agent writes is tier 3, so review load stays
  high until Q16 is answered.

### 2026-11-26 · Docs restructure, and recording "done" in the PR that does the work
- New rule (in `AGENTS.md`, `docs/CONTRIBUTING.md` and the "How to use this file" section above): the PR that does
  the work sets the item to `done`, ticks its boxes and adds the work-log and changelog entries. Merging is the
  approval, so no follow-up PR is needed to close out earlier work. `review` now means merged but still waiting on a
  step outside the repository, such as a live run. Applied here: R6, S2 and A2 are `done`. A1 and A3 stay `review`
  because each still has a live run to do.
- Removed `docs/ALIGNMENT_V4.md`: a version-numbered note about an earlier skeleton does not fit a generic harness.
  Its design choices moved to the changelog, its open assumptions were already in the open questions (one line
  added), and its stale legacy-config line is gone (H1 stale-doc item ticked).
- Moved the technical docs into `docs/tech/` (`ADK_PORT.md`, `INPUT_GUARD.md`, `SITE.md`) with an index; project-wide docs
  stay in `docs/`. Updated every link and path. Older work-log entries are left as written: read `docs/ADK_PORT.md`,
  `docs/INPUT_GUARD.md` and `docs/SITE.md` there as `docs/tech/...`.
- H1 trimmed and split. The `run_evals.py` import-order item is done (it now relies on the installed package, so the
  late `sys.path` insert is gone). The preflight command and the generated-project acceptance test moved to a new
  item, H2 (M8, plan first), because they are new behaviour and not tidy-up. H1 is `doing`: only the e2e job in CI
  (Ubuntu and Windows) is left.
- The site's milestone strip was out of date (it said H1 was done and S2 was open); it now matches the roadmap.
- Formatting and spelling: ran `ruff format` on three files that were not clean. CI now runs `ruff format --check`
  and `codespell` (settings in `pyproject.toml`), so neither can drift again. Added `tests/test_docs.py`, which fails
  CI on a broken docs link or heading anchor. The commands are in `AGENTS.md` and the contributing guide.
- Comment-only path fixes in `app/harness/workflow.py`, `policy/risk_tiers.yaml`, `.github/workflows/pages.yml` and
  `tests/test_site.py`. No behaviour changed, so no new eval was added. `.github/workflows/ci.yml` gained two steps
  (a control file; no new actions).

### 2026-11-26 · S2 Model Armor as the primary scanner
- Added `ModelArmorScanner` (`sanitizeUserPrompt` on the regional endpoint, template from config, residency-checked,
  chunked over the documented limit, any call error raises), `CompositeScanner` (blocked if any scanner blocks, a
  scanner error blocks, at least one scanner required) and `default_scanner` (Model Armor required outside
  `HARNESS_ENV=local`). Added the `armor` extra (`google-cloud-modelarmor==0.7.5`) and refreshed `uv.lock`.
- Registered `ModelArmorPlugin` on the harness's ADK `App` for model input and output; a blocked reply escalates
  and is not retried. New guarded surfaces: `review_feedback` and `pr_comment` (with `repo_context` from R6).
  `PRSnapshot` and `BuildResult` gained `comments`. The policy check now fails if a scanned surface is missing.
- Docs read on cloud.google.com and adk.dev (cited in `docs/INPUT_GUARD.md`); `google-adk` 2.15.1 and
  `google-cloud-modelarmor` 0.7.5 checked against the installed packages. Found that only Melbourne supports
  Model Armor among the allowed regions, with limited filters. Renamed `SUNGLASSES_EVALUATION.md` to `INPUT_GUARD.md`.
- Added 8 golden tasks (composite plus the new surfaces) and runner support for `scanner: composite`,
  `scenario.reviews` and `builds[].comments`. A mutation test now also covers a blind Model Armor, and the blind
  Sunglasses test asserts detection below 1.0, since the composite tasks are still caught by Model Armor.
- Not done: no live call to Model Armor. The fixture is authored, not recorded.

### 2026-11-25 · Rename `repo-template/` to `agent-template/`
- Renamed the folder and updated every live reference: the template path in `bootstrap/template.py` and
  `policy_validation.py`, the `ty` exclude in `pyproject.toml`, the tests, `AGENTS.md`, `README.md`, the roadmap
  items and prompts, and the docs. Behaviour is unchanged.
- Older work-log entries are left as written (the log is append-only). Where they say `repo-template/`, read
  `agent-template/`.

### 2026-11-25 · R6 ADK adapter hardening and repo context
- Rewrote `adk_agents.py`: Pydantic `output_schema` per role, one retry then `AgentOutputError` (the workflow
  now escalates on adapter and residency errors), one reused `InMemoryRunner` per role with a fresh session per
  call, and `residency.assert_model_backend` (AI Studio only when `HARNESS_ENV=local`, a key next to Vertex
  refused). Checked against google-adk 2.15.1; adk.dev was not reachable from the session, so the API was read
  from the installed package and the `google/adk-docs` source on GitHub.
- Added read-only repo context (`nodes/repo_context.py`, `GitHubPort.read_file`/`list_files`, caps and a deny
  list in `policy/routing.yaml`, guard surface `repo_context`) and chose `GitHubPort` over the GitHub MCP server.
  Added `skills.py` with `policy/skills.lock.yaml` (pinned revision + SHA-256, instructions-only capability) and
  a trace warning when planner and reviewer share a model.
- Added 4 golden tasks (2 injected-context, 1 skills-lock edit, 1 clean-context) and runner support for
  `repo_files`/`triage_files`. The adapters were not run against live Vertex; that needs an approved project.
- Starting caps, deny list and the empty skills lock remain proposals, marked `TODO(ai_governance)`.

### 2026-11-25 · S3 new-capability detectors
- Added `nodes/capability_check.py` (hunk-aware `nodes/diff_parse.py`, one small function per detector) and
  `policy/capabilities.yaml` (schema-validated; approver roles must exist in `raci.yaml`; allowed regions must
  be within `residency.yaml`). The gate adds the approvers, appends the names (never source lines) to the
  reason and trace, and turns would-be `auto_merge` into `human_approval`. Comments, docs and per-test files
  are ignored; a version bump is not a new dependency; a spec-declared host still needs `security`.
- Added 9 golden tasks (8 adversarial, plus one benign look-alike task that must still auto-merge) and
  `egress_hosts` support in the eval runner. 49 tasks pass at 100% accuracy.
- Known limits: lock-file-only dependency changes and capabilities added outside the diff are not seen;
  pattern matches are review routing, not authorisation.

### 2026-11-25 · S4 Copilot environment in the template
- Added `copilot-setup-steps.yml` (single `copilot-setup-steps` job, SHA-pinned actions, `contents: read`
  only), the `agent-builder` custom agent, and a generated `docs/copilot-agent-environment.md` listing the
  firewall allowlist from `spec.egress_hosts` plus package hosts. `CopilotBuilder` now passes
  `custom_agent`; `GitHubPort.assign_to_copilot` gained an optional `custom_agent` argument.
- Learned from GitHub's docs source: the firewall allowlist is set in Settings > Copilot > Internet
  access, not from a repo file, so the generated list is guidance for an admin. The `custom_agent`
  identifier format is not documented; `agent-builder` (file name) is assumed and marked `TODO(verify)`.
- docs.github.com was unreachable from this session; the docs were read from the `github/docs` source
  on raw.githubusercontent.com instead. The custom-agent file location (`.github/agents`) was not
  confirmed on a page and rests on this roadmap.
- Re-checked against the rendered docs.github.com pages and changed the repo where they disagreed:
  the custom agent file is `agent-builder.agent.md` (the documented suffix) with an explicit `tools` list;
  firewall entries render as URLs (a bare domain also allows subdomains); the setup steps are noted as
  outside the firewall; and the wrong policy path `.github/copilot-setup-steps.yml` was removed (the real file is
  covered by `.github/workflows/**`), with two adversarial tasks. Python hosts are already in
  GitHub's recommended allowlist. The `custom_agent` identifier format is still undocumented.
- Validation: ruff, ty, tests and the offline evals pass.

### 2026-11-18 · A1–A3 starter-agent improvements
- Removed the simulated booking capability. The generated agent exposes only service history and
  repair estimates; the refusal eval covers a booking request even with an explicit confirmation.
- Added local redacted diagnostics and one digest-pinned, instruction-only workshop skill. The
  runbook documents both and explains what remains a platform or review responsibility.
- The starter behaviour evals still need an approved live run. The required CI eval gate and accepted
  baseline remain E3 work.

### 2026-11-18 · M8 starter-agent pilot and first E3 slice
- Added child-agent acceptance criteria for runtime authorisation, redacted diagnostics and governed
  skills. R1 and O1 retain responsibility for repository enforcement and parent audit respectively.
- Shipped a two-case eval dataset and tested that it survives generation. The e2e live path requires
  explicit allowed regions for inference and grading. Live evaluation, accepted baseline evidence
  and CI gating are still E3 work; no required check was relaxed.
- Verified with Agents CLI 1.13.0's dataset parser, ruff, ty and Windows offline e2e: 75 harness
  tests, 38 offline harness eval scenarios and 5 generated-agent tests.

### 2026-11-18 · H1 Python compatibility checks
- Expanded harness CI to Python 3.11, 3.12 and 3.13 with type-checking and separate eval reports for
  each version. The remaining H1 work stays on the roadmap.
- PR validation exposed a dependency-review API `403` in the demo repository. Aligned dependency
  review with the existing GitHub Code Security gate in both workflows.

### 2026-11-18 · S1 security scanning completed in working tree
- Added Gitleaks CLI v8.30.1 with verified release-binary SHA-256 to harness and template CI; the
  template's required `secret_scan` then runs its standalone harness policy checker. Added CodeQL,
  dependency review and zizmor jobs with least-privilege permissions.
- Removed generic secret regexes from `security_harness.py`; generated repositories receive a
  dependency-free `agentic-bootstrap check`. Updated tests and both READMEs.
- GitHub secret scanning and push protection remain an open licensing question (Q11); CodeQL uploads are gated to public repositories or `GHAS_ENABLED=true`.
- Validation: 74 tests, ruff, ty, 38 eval tasks, Windows end-to-end bootstrap, generated CLI install/run,
  strict zizmor collection, Gitleaks against the changed test diff, and `git diff --check` passed.

### 2026-11-18 · R2 blocked on Copilot assignment authentication
- Verified GitHub's current Copilot API guide: assigning an issue to Copilot requires a user-to-server
  token; GitHub App installation tokens are not supported for that operation.
- Kept the installation-token-only security requirement. No client code was added that would appear
  functional but fail at assignment time. R2 needs a security team decision before
  implementation; R1 remains dependent on the R2 client.
- Corrected the recommended order to put R2 before R1, matching R1's explicit dependency.

### 2026-11-18 · M0 completed in working tree
- Added the ADK/skills governance, optional MCP/A2A boundary, tool-level observability, cloud platform Terraform
  contract, and CLI preflight/acceptance-test inputs to their existing roadmap items; added references
  to NIST, OWASP, MCP, A2A, OpenTelemetry and Google ADK/Agents CLI.
- Completed H0 and G1–G7: deterministic plan approval, fail-closed checks, tier-3 harness controls,
  diff-based tamper checks, cross-platform path/rename handling, least-privilege pinned workflows,
  strict schema validation and cross-file policy checks.
- Validation: 74 tests, lint, type-check, 38 golden evaluations (100% decision/tier/approver accuracy),
  Windows end-to-end bootstrap, and `zizmor` all pass. Two previously documented Sunglasses detection
  gaps remain open; the known-gap tests continue to report them.
- Added a holdout-eval design note and Windows UTF-8 setup for the end-to-end command. No stakeholder
  values were invented; the WIF/cloud platform-specific details remain marked for platform team.

### 2026-11-17 · Roadmap created
- Turned the repository gap analysis into this roadmap: decisions D-01 to D-12, eight milestones,
  and questions Q1 to Q12.
- Confirmed by running the gate against the real policy at phase 3: a PR with no checks reported
  auto-merges (G1); `SKILL.md`, markdown prompts and non-conftest `tests/**` Python are tier 1 (G2);
  workflows, CODEOWNERS and eval thresholds/baselines are tier 2 (G2); case-sensitive path matching lets
  `Payments/` and `agents.md` through (G5).
- Not verified: the full `pytest` suite (the analysis sandbox couldn't install packages). Re-run locally
  before starting G1.
