# Inputs to the config. Set them in terraform.tfvars, or with -var on the command line.

variable "project_id" {
  description = "The GCP project ID."
  type        = string
}

variable "region" {
  description = "Region for the bucket, image repository and Cloud Run service."
  type        = string
  default     = "europe-west2"
}

variable "bucket_name" {
  description = "Name of the bucket holding raw bank exports and processed snapshots. Must be globally unique."
  type        = string
  default     = "afc-cubo-finance"
}

variable "sheet_name" {
  description = "Exact title of the Google Sheet the service updates."
  type        = string
  default     = "Cubo Treasury"
}

variable "api_key" {
  description = "Secret the Apps Script sends in the X-API-Key header. Generate with: openssl rand -hex 32"
  type        = string
  sensitive   = true

  validation {
    condition     = length(var.api_key) >= 32
    error_message = "api_key must be at least 32 characters. Generate one with: openssl rand -hex 32"
  }
}

variable "image_tag" {
  description = "Tag of the cubo-finance image to deploy."
  type        = string
}
