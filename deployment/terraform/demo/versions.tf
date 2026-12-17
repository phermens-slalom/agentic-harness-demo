# CP0 demo environment: a sandbox project with one demo agent. Applied by a person, never from CI.
# Docs for each Google resource used here are linked from docs/tech/CONTROL_PLANE.md and the README.

terraform {
  # Google's "Provision agents with Terraform" page asks for 1.5.0 or later.
  required_version = ">= 1.5.0"

  required_providers {
    # Versions are pinned to a patch series (`~> 8.12.0` allows 8.12.x only). The pin was checked against the provider schema for 8.12.0
    # (resource types and arguments) on 17 December 2026. Commit the lock file once a person has run
    # `terraform init` with registry access: it was not generated in the sandbox that wrote this code.
    google = {
      source  = "hashicorp/google"
      version = "~> 8.12.0"
    }
    # Google's Agent Gateway page says to use google-beta for the reasoning engine's agent_gateway_config.
    google-beta = {
      source  = "hashicorp/google-beta"
      version = "~> 8.12.0"
    }
    # Packs deployment/demo_agent into the source archive that Agent Runtime builds.
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.8.0"
    }
  }

  # TODO(platform_team): remote state. A state file for this project holds resource IDs and the agent's
  # identity, so it belongs in a Cloud Storage bucket in australia-southeast2 with restricted access. The
  # bucket and who may read it are not decided. Until then the state is local and must not be committed.
}

provider "google" {
  project = var.project_id
  region  = local.region
  # No credentials, key files or tokens here. A person applies this with their own Application Default
  # Credentials (`gcloud auth application-default login`). CI never applies it.
}

provider "google-beta" {
  project = var.project_id
  region  = local.region
}
