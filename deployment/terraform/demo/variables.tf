# Inputs. The three project inputs have no default on purpose: they are decisions for the platform team.

variable "project_id" {
  description = "ID of the sandbox project to create (globally unique, 6 to 30 characters)."
  type        = string
  # TODO(platform_team): which project ID to use is not decided. No default.
}

variable "billing_account_id" {
  description = "Billing account that pays for the sandbox project, for example 000000-000000-000000 (a format example only)."
  type        = string
  # TODO(platform_team): which billing account pays, and who may link it, is not decided. No default.
}

variable "parent" {
  description = "Where the project is created: \"organizations/<number>\" or \"folders/<number>\"."
  type        = string
  # TODO(platform_team): which organisation or folder to use, and who may create projects in it, is not
  # decided. No default.

  validation {
    condition     = can(regex("^(organizations|folders)/[0-9]+$", var.parent))
    error_message = "parent must look like organizations/123456789 or folders/123456789."
  }
}

variable "model_location" {
  description = "Location the agent's Gemini calls are sent to. Must be an allowed location in policy/residency.yaml."
  type        = string
  # TODO(platform_team): Q37. Per-model Gemini availability in australia-southeast2 was not checked.
  # policy/residency.yaml notes that model processing for Australia is listed against Sydney
  # (australia-southeast1), so this is its own input and is not assumed to equal the agent's region.
  # Never "global": a global endpoint carries no residency guarantee.

  validation {
    condition     = contains(["australia-southeast1", "australia-southeast2"], var.model_location)
    error_message = "model_location must be australia-southeast1 or australia-southeast2 (policy/residency.yaml)."
  }
}

variable "agent_model" {
  description = "Gemini model ID the demo agent uses, for example one from Google's model list."
  type        = string
  # TODO(platform_team): Q37. Which model is available in model_location is not confirmed. No default.
}

variable "enable_agent_gateway" {
  description = "Create an Agent Gateway and route the agent's outbound traffic through it."
  type        = bool
  default     = false
  # TODO(platform_team): Q37. Google's location page lists Agent Gateway for australia-southeast2, but the
  # control plane doc says to confirm it before relying on it. Left off until the platform team confirms.
  # With this off the agent is NOT behind Agent Gateway and its egress is not restricted by this code.
}

variable "accept_unrestricted_egress" {
  description = "Acknowledge that, with the gateway off, nothing in this module limits the agent's outbound traffic."
  type        = bool
  default     = false
  # The engine is not created unless enable_agent_gateway is true or this is true. A person sets it only
  # after the platform team has decided to run the demo without a gateway (Q37), for synthetic documents only.
  # TODO(platform_team): who may make that decision is not decided.
}

variable "accept_global_default_log_buckets" {
  description = "Acknowledge that audit entries are also stored in Cloud Logging's global _Required and _Default buckets."
  type        = bool
  default     = false
  # The engine is not created unless this is true. TODO(security): decide whether that is acceptable for
  # residency. This module cannot move those buckets (see the note by the audit sink in main.tf).
}

variable "enable_data_access_logs" {
  description = "Turn on Data Access audit logs for the Agent Platform service (aiplatform.googleapis.com)."
  type        = bool
  default     = true
}

variable "audit_log_retention_days" {
  description = "Retention for the regional audit log bucket."
  type        = number
  default     = 30
  # An engineering default for a sandbox, not a policy. TODO(security): the retention the evidence trail needs.
}

variable "labels" {
  description = "Labels on the project and the resources that take labels."
  type        = map(string)
  default     = { purpose = "agentic-harness-demo", item = "cp0" }
}
