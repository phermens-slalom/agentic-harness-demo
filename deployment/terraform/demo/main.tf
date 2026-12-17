# CP0 demo environment: sandbox project, least-privilege agent identity, audit logs, one demo agent.
#
# Region rule: every regional resource is in local.region (australia-southeast2, Melbourne). Where Google
# offers a regional option nothing here uses `global`. The few resources that exist only as `global` in
# Google's API (the project itself, IAM, API enablement, the IAM access policy) are marked below.
# Residency source: policy/residency.yaml.

locals {
  region = "australia-southeast2"

  org_id    = startswith(var.parent, "organizations/") ? split("/", var.parent)[1] : null
  folder_id = startswith(var.parent, "folders/") ? split("/", var.parent)[1] : null

  # APIs the demo needs. The gateway list is Google's "minimum required APIs" for Agent Gateway; aiplatform,
  # cloudbuild and artifactregistry are what Agent Runtime's source build uses; logging holds the audit logs.
  services = [
    "aiplatform.googleapis.com",
    "agentregistry.googleapis.com",
    "artifactregistry.googleapis.com",
    "cloudbuild.googleapis.com",
    "compute.googleapis.com",
    "iam.googleapis.com",
    "iap.googleapis.com",
    "logging.googleapis.com",
    "networksecurity.googleapis.com",
    "networkservices.googleapis.com",
  ]

  agent_name = "demo-document-agent"

  # The source archive is built from this explicit allow-list, never from "everything in the folder", so a local
  # .env, key file, notes or cache cannot be uploaded and copied into the image.
  agent_dir = "${path.module}/../../demo_agent"
  agent_code_files = [
    "Dockerfile",
    "agent.py",
    "config.py",
    "processing.py",
    "requirements.txt",
    "server.py",
    "tools.py",
  ]
  # The synthetic documents are named one by one too: a wildcard would ship any untracked local file (a real
  # invoice, a credentials.txt) and the document tools would serve it. Adding a document means editing this list.
  agent_document_files = [
    "documents/delivery_note_incomplete.txt",
    "documents/invoice_0001.txt",
    "documents/invoice_0002_high_value.txt",
    "documents/purchase_order_0001.txt",
  ]
  agent_shipped  = concat(local.agent_code_files, local.agent_document_files)
  agent_excluded = [for f in fileset(local.agent_dir, "**") : f if !contains(local.agent_shipped, f)]
}

# ---- Project (a project has no region of its own; this resource is not regional) ----------------------

resource "google_project" "demo" {
  project_id      = var.project_id
  name            = "Agentic harness demo CP0"
  billing_account = var.billing_account_id
  org_id          = local.org_id
  folder_id       = local.folder_id
  labels          = var.labels

  # No default VPC network: the default network is a global resource and the demo does not need one.
  auto_create_network = false

  # A sandbox is meant to be torn down. `terraform destroy` deletes the project (Google keeps a deleted
  # project recoverable for a period; see the README). Change to PREVENT if this project is ever kept.
  deletion_policy = "DELETE"
}

resource "google_project_service" "enabled" {
  for_each = toset(local.services)

  project            = google_project.demo.project_id
  service            = each.value
  disable_on_destroy = false
}

# ---- Agent identity: least privilege ------------------------------------------------------------------
# No key is ever created for this service account (there is no google_service_account_key anywhere in
# this directory). The agent runs as the account, or as its Agent Identity when the gateway is on.

resource "google_service_account" "agent" {
  project      = google_project.demo.project_id
  account_id   = local.agent_name
  display_name = "Demo document agent (runtime identity)"
  description  = "Runtime identity of the CP0 demo agent. No keys. See deployment/terraform/README.md."

  depends_on = [google_project_service.enabled]
}

# Inference only. Google's role page says roles/aiplatform.user includes aiplatform.reasoningEngines.create,
# update and delete, so a compromised agent holding it could create or change agents in the project. This custom
# role holds the one permission needed to call a model, aiplatform.endpoints.predict (it appears in Google's role
# page). TODO(security): that permission being sufficient for Gemini calls was not confirmed here. If the first
# call fails on a missing permission, add that permission to this role deliberately; do not fall back to
# roles/aiplatform.user.
resource "google_project_iam_custom_role" "agent_inference" {
  project     = google_project.demo.project_id
  role_id     = "demoAgentInference"
  title       = "Demo agent: model inference only"
  description = "CP0 demo. Lets the agent call a model and nothing else."
  permissions = ["aiplatform.endpoints.predict"]

  depends_on = [google_project_service.enabled]
}

resource "google_project_iam_member" "agent_model_user" {
  project = google_project.demo.project_id
  role    = google_project_iam_custom_role.agent_inference.name
  member  = "serviceAccount:${google_service_account.agent.email}"
}

# Agent Runtime's own service agent (not the account above) pulls the built image from Artifact Registry. Google's
# "Provision agents with Terraform" page says to manage this binding explicitly and make the engine depend on it,
# or pod provisioning can fail with IMAGE_PULL_BACKOFF. The page notes this service agent is shared by every agent
# in the project that has no dedicated identity, so only this one role is granted to it.
#
# TODO(platform_team): in a brand-new project this service agent may not exist until the runtime first uses it, and
# an IAM binding to a missing service account fails. Google's example binds it directly and does not bootstrap it,
# and no resource that creates this particular service agent was confirmed (google_project_service_identity, in
# google-beta, takes a service name; which agent it creates for aiplatform.googleapis.com was not checked). If the
# first apply fails here, say so on the PR rather than guess a workaround.
resource "google_project_iam_member" "runtime_service_agent_image_reader" {
  project = google_project.demo.project_id
  role    = "roles/artifactregistry.reader"
  member  = "serviceAccount:service-${google_project.demo.number}@gcp-sa-aiplatform-re.iam.gserviceaccount.com"

  depends_on = [google_project_service.enabled]
}

# With Agent Gateway on, the engine runs as its Agent Identity instead (Google requires it, and the
# service_account field must then be unset). Its principal only exists once the engine is created, so
# this grant is made afterwards, as Google's Terraform page describes.
resource "google_project_iam_member" "agent_identity_model_user" {
  count = var.enable_agent_gateway ? 1 : 0

  project = google_project.demo.project_id
  role    = google_project_iam_custom_role.agent_inference.name
  member  = "principal://${google_vertex_ai_reasoning_engine.agent.spec[0].effective_identity}"
}

# ---- Cloud Audit Logs ---------------------------------------------------------------------------------
# Admin Activity and System Event logs are always on and cannot be switched off. Data Access logs are off
# by default; Google's audit-logging page says to enable them explicitly. Its service name for Agent
# Platform is aiplatform.googleapis.com and it lists ADMIN_READ, DATA_READ and DATA_WRITE operations.
#
# TODO(security): full prompt and response logging stays OFF. Nothing here turns on request-response
# logging or any Gemini Enterprise logging setting. Enabling it is a security decision, not a demo default.
#
# There is deliberately no switch to turn this off: CP6 needs these records, and the engine depends on this resource.
#
# TODO(platform_team): other services with Data Access logs worth enabling (agentregistry, iap,
# networkservices) were not confirmed in Google's audit-logging page, so they are not enabled here.

resource "google_project_iam_audit_config" "agent_platform" {
  project = google_project.demo.project_id
  service = "aiplatform.googleapis.com"

  dynamic "audit_log_config" {
    for_each = ["ADMIN_READ", "DATA_READ", "DATA_WRITE"]
    content {
      log_type = audit_log_config.value
    }
  }
}

# A regional bucket for the audit trail, so CP6 has records in Melbourne to ingest.
resource "google_logging_project_bucket_config" "audit" {
  project        = google_project.demo.project_id
  location       = local.region
  bucket_id      = "demo-audit"
  description    = "Cloud Audit Logs for the CP0 demo, kept in ${local.region}."
  retention_days = var.audit_log_retention_days

  depends_on = [google_project_service.enabled]
}

resource "google_logging_project_sink" "audit" {
  project                = google_project.demo.project_id
  name                   = "demo-audit-to-regional-bucket"
  destination            = "logging.googleapis.com/${google_logging_project_bucket_config.audit.id}"
  filter                 = "logName:\"cloudaudit.googleapis.com\""
  unique_writer_identity = true
  # TODO(platform_team): confirm on the first apply that a same-project log bucket needs no extra IAM grant
  # for the sink's writer identity. None is added here.
}

# The provider (8.12.0) has no project-level resource for the default log location (only folder and organisation
# settings), so this module cannot make the `_Default` bucket regional. Until security decides, the engine is not
# created unless var.accept_global_default_log_buckets is true.
# TODO(security): Cloud Logging's automatic `_Required` and `_Default` buckets are in `global`, and audit
# entries are also written there. Whether that is acceptable for residency, or an exclusion on the `_Default`
# sink is needed, is not decided and was not checked against Google's documentation. No exclusion is declared.

# ---- Demo agent on Agent Runtime ---------------------------------------------------------------------
# The Terraform resource for Agent Runtime is google_vertex_ai_reasoning_engine (Google's "Provision
# agents with Terraform" page). The source is packed from deployment/demo_agent, which holds a Dockerfile,
# and Agent Runtime builds the image (the page's "deploy from Dockerfile" path).

data "archive_file" "agent_source" {
  type        = "tar.gz"
  source_dir  = local.agent_dir
  output_path = "${path.module}/.build/agent_source.tar.gz"
  # Files must sit at the archive root (Google's page); source_dir does that. Everything that is not on the
  # allow-list above is excluded.
  excludes = local.agent_excluded
}

resource "google_vertex_ai_reasoning_engine" "agent" {
  provider = google-beta

  project      = google_project.demo.project_id
  region       = local.region
  display_name = local.agent_name
  description  = "CP0 demo: reads a synthetic document, extracts fields and routes it for review. Synthetic data only."
  labels       = var.labels

  spec {
    agent_framework = "google-adk"

    # Gateway on: Agent Identity (the service_account field must then be unset). Off: the service account above.
    identity_type   = var.enable_agent_gateway ? "AGENT_IDENTITY" : "SERVICE_ACCOUNT"
    service_account = var.enable_agent_gateway ? null : google_service_account.agent.email

    source_code_spec {
      inline_source {
        source_archive = filebase64(data.archive_file.agent_source.output_path)
      }
      # An empty image_spec tells the runtime to build from the Dockerfile.
      image_spec {}
    }

    deployment_spec {
      # Scale to zero and keep it small: this is a sandbox, and idle instances are what cost money.
      min_instances = 0
      max_instances = 2
      resource_limits = {
        cpu    = "1"
        memory = "2Gi"
      }

      env {
        name  = "MODEL"
        value = var.agent_model
      }
      env {
        name  = "MODEL_REGION"
        value = var.model_location
      }
      env {
        name  = "DEMO_PROJECT_ID"
        value = google_project.demo.project_id
      }

      dynamic "agent_gateway_config" {
        for_each = var.enable_agent_gateway ? [1] : []
        content {
          agent_to_anywhere_config {
            agent_gateway = "projects/${google_project.demo.project_id}/locations/${local.region}/agentGateways/${google_network_services_agent_gateway.egress[0].name}"
          }
          client_to_agent_config {
            agent_gateway = "projects/${google_project.demo.project_id}/locations/${local.region}/agentGateways/${google_network_services_agent_gateway.ingress[0].name}"
          }
        }
      }
    }

    # The container (deployment/demo_agent/server.py) implements these two methods and no others.
    class_methods = jsonencode([
      { name = "query", api_mode = "" },
      { name = "stream_query", api_mode = "stream" },
    ])
  }

  lifecycle {
    precondition {
      condition     = var.enable_agent_gateway || var.accept_unrestricted_egress
      error_message = "No egress control is configured. Turn on enable_agent_gateway (and complete the egress policy), or set accept_unrestricted_egress = true once the platform team has decided to run without one (Q37)."
    }
    precondition {
      condition     = var.accept_global_default_log_buckets
      error_message = "Audit entries are also stored in Cloud Logging's global _Required and _Default buckets. Set accept_global_default_log_buckets = true only after security has decided that is acceptable."
    }
  }

  depends_on = [
    google_project_service.enabled,
    google_project_iam_member.agent_model_user,
    google_project_iam_member.runtime_service_agent_image_reader,
    # Record before running: entries logged before the sink exists are not backfilled into the regional bucket
    # that CP6 reads, so the engine waits for the Data Access config and the sink (which waits for the bucket).
    google_project_iam_audit_config.agent_platform,
    google_logging_project_sink.audit,
  ]
}

# ---- Agent Registry -----------------------------------------------------------------------------------
# Google's Agent Registry page says supported runtimes register their agents AUTOMATICALLY, so no
# google_agent_registry_service resource is declared: that resource (which does exist in the provider) is for
# cross-project and custom agents and would register a second entry.
#
# TODO(platform_team): Q37. Confirm that the engine above appears in the Agent Registry for
# australia-southeast2 after the first apply, and whether automatic registration needs a project-level
# setting. Until someone has looked, the "registered in Agent Registry" box is NOT met.

# ---- Agent Gateway ------------------------------------------------------------------------------------
# google_network_services_agent_gateway exists in the provider schema. Two gateways, both Google-managed
# and both in local.region, as Google requires the gateway and the agent to share a region (and, for
# ingress, a project):
#   egress  (AGENT_TO_ANYWHERE): governs the agent's outbound calls.
#   ingress (CLIENT_TO_AGENT):   governs calls into the agent.
# Off by default: see var.enable_agent_gateway and Q37.

resource "google_network_services_agent_gateway" "egress" {
  count = var.enable_agent_gateway ? 1 : 0

  project     = google_project.demo.project_id
  location    = local.region
  name        = "demo-egress"
  description = "CP0 demo: governs outbound calls from the demo agent."
  labels      = var.labels
  registries  = ["//agentregistry.googleapis.com/projects/${google_project.demo.project_id}/locations/${local.region}"]

  google_managed {
    governed_access_path = "AGENT_TO_ANYWHERE"
  }

  depends_on = [google_project_service.enabled]
}

resource "google_network_services_agent_gateway" "ingress" {
  count = var.enable_agent_gateway ? 1 : 0

  project     = google_project.demo.project_id
  location    = local.region
  name        = "demo-ingress"
  description = "CP0 demo: governs calls into the demo agent."
  labels      = var.labels
  registries  = ["//agentregistry.googleapis.com/projects/${google_project.demo.project_id}/locations/${local.region}"]

  google_managed {
    governed_access_path = "CLIENT_TO_AGENT"
  }

  depends_on = [google_project_service.enabled]
}

# ---- Egress limited to the hosts the agent needs ------------------------------------------------------
# Google's pages say an Agent-to-Anywhere gateway DENIES all outbound traffic unless an IAM Unified Access
# Policy allows the agent identity iap.googleapis.com/resources.egressViaIAP for a registered destination.
# So turning the gateway on is what limits egress, and the policy below is what lets the agent reach the
# one thing it needs: the Gemini API in model_location. The resource types google_iam_project_access_policy
# and google_iam_projects_policy_binding exist in the provider schema.
#
# TODO(platform_team): Q37. This block is commented out because three inputs are not known and must not be
# guessed: (1) the Agent Registry name of the Gemini API endpoint for model_location, which goes in the CEL
# condition; (2) the organisation number, which is part of the principalSet; (3) whether the organisation
# policy constraints/iam.managed.disableAccessPolicyBindings is off for this project (Google says it is
# enabled for new organisations and blocks binding a policy). Start the binding in dry-run mode.
#
# resource "google_iam_project_access_policy" "agent_egress" {
#   count            = var.enable_agent_gateway ? 1 : 0
#   project          = google_project.demo.project_id
#   location         = "global" # Google's API has no regional access policy; this is the one global resource.
#   access_policy_id = "demo-agent-egress"
#   display_name     = "Demo agent: Gemini API only"
#   details {
#     rules {
#       effect      = "ALLOW"
#       description = "Allow the demo agent to call the Gemini API endpoint only"
#       principals  = ["principal://${google_vertex_ai_reasoning_engine.agent.spec[0].effective_identity}"]
#       operation {
#         permissions = ["iap.googleapis.com/resources.egressViaIAP"]
#       }
#       conditions {
#         service    = "iap.googleapis.com"
#         expression = "TODO(platform_team): destination.agent_registry.endpoint.name == '<registered Gemini endpoint>'"
#       }
#     }
#   }
# }
#
# resource "google_iam_projects_policy_binding" "agent_egress" {
#   count             = var.enable_agent_gateway ? 1 : 0
#   project           = google_project.demo.project_id
#   location          = "global"
#   policy_binding_id = "demo-agent-egress"
#   policy_kind       = "ACCESS"
#   policy            = "projects/${google_project.demo.project_id}/locations/global/accessPolicies/${google_iam_project_access_policy.agent_egress[0].access_policy_id}"
#   target {
#     resource = "TODO(platform_team): target resource for the binding (Google's page: a project or a gateway)"
#   }
# }
