# Values printed after `terraform apply`. Show them again with `terraform output`.

output "service_url" {
  description = "Paste this into SERVICE_URL in the Sheet's Apps Script."
  value       = google_cloud_run_v2_service.service.uri
}

output "service_account_email" {
  description = "Share the Sheet with this email as an Editor."
  value       = google_service_account.cloud_run.email
}

output "image_repository" {
  description = "Where the service image is pushed."
  value       = local.image_repo
}
