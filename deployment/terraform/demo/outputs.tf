# Identifiers only. Nothing secret is ever output: there are no keys, tokens or secrets in this directory.

output "project_id" {
  description = "The sandbox project."
  value       = google_project.demo.project_id
}

output "region" {
  description = "Region of every regional resource."
  value       = local.region
}

output "agent_service_account" {
  description = "Runtime identity used when the gateway is off. It has no keys."
  value       = google_service_account.agent.email
}

output "agent_resource_name" {
  description = "Agent Runtime resource name, for inspecting and calling the agent."
  value       = google_vertex_ai_reasoning_engine.agent.name
}

output "audit_log_bucket" {
  description = "Regional log bucket that receives the audit logs."
  value       = google_logging_project_bucket_config.audit.id
}

output "agent_gateways" {
  description = "Names of the gateways, empty while enable_agent_gateway is false."
  value       = concat(google_network_services_agent_gateway.egress[*].name, google_network_services_agent_gateway.ingress[*].name)
}
