# Everything the pipeline needs in Google Cloud.
#
# Deploy (first time, and after any change to main.py). Fill in terraform.tfvars
# from terraform.tfvars.example, then from this folder:
#
#   gcloud config set project <your-project-id>
#   TAG=$(date +%Y%m%d-%H%M)
#   terraform init
#   terraform apply -target=google_artifact_registry_repository.repo -var image_tag=$TAG
#   gcloud builds submit .. --tag $(terraform output -raw image_repository)/cubo-finance:$TAG
#   terraform apply -var image_tag=$TAG
#
# The repository is created on its own first, as Cloud Run needs an image to exist.
# Use a new TAG for each deploy, so Cloud Run picks up the new image.

locals {
  service_name = "cubo-finance"
  image_repo   = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.repo.repository_id}"
}


# --- Google APIs ---
# A new project has most APIs switched off. This switches on each one we use.
# "for_each" creates one copy of the block per item in the list.

resource "google_project_service" "apis" {
  for_each = toset([
    "run.googleapis.com",              # Cloud Run, runs the service
    "cloudbuild.googleapis.com",       # Cloud Build, builds the Docker image
    "artifactregistry.googleapis.com", # Artifact Registry, stores the image
    "storage.googleapis.com",          # Cloud Storage, the bucket
    "iam.googleapis.com",              # Service accounts and permissions
    "sheets.googleapis.com",           # Reading and writing the Google Sheet
    "drive.googleapis.com",            # Finding the Sheet by its title
  ])

  service            = each.value
  disable_on_destroy = false # Leave APIs on even if this config is removed
}


# --- Bucket ---
# Holds the raw bank exports (raw/transactions/) and the categorised
# snapshots the service writes (processed/transactions/).

resource "google_storage_bucket" "bucket" {
  name                        = var.bucket_name
  location                    = var.region
  uniform_bucket_level_access = true       # Permissions are set on the whole bucket, not per file
  public_access_prevention    = "enforced" # The bucket can never be made public

  # Keep old copies of any file that is overwritten or deleted...
  versioning {
    enabled = true
  }

  # ...and delete those old copies after a year
  lifecycle_rule {
    condition {
      days_since_noncurrent_time = 365
    }
    action {
      type = "Delete"
    }
  }

  # Terraform will refuse to delete this bucket, even if asked to
  lifecycle {
    prevent_destroy = true
  }

  depends_on = [google_project_service.apis] # Wait until the APIs are switched on
}


# --- Image repository ---
# Where the Docker image of the service is stored, ready for Cloud Run to run.

resource "google_artifact_registry_repository" "repo" {
  repository_id = local.service_name
  location      = var.region
  format        = "DOCKER"

  depends_on = [google_project_service.apis]
}


# --- Service account ---
# The identity the service runs as. It can read and write files in the bucket.
# It can only edit the Google Sheet once the Sheet is shared with its email
# (see the service_account_email output).

resource "google_service_account" "cloud_run" {
  account_id   = "${local.service_name}-run"
  display_name = "AFC Cubo finance Cloud Run service"

  depends_on = [google_project_service.apis]
}

resource "google_storage_bucket_iam_member" "cloud_run_bucket_access" {
  bucket = google_storage_bucket.bucket.name
  role   = "roles/storage.objectUser" # Read, write and list files (not change the bucket's settings)
  member = "serviceAccount:${google_service_account.cloud_run.email}"
}


# --- Cloud Run service ---
# Runs main.py from the Docker image. "v2" in the resource type is the version
# of Google's Cloud Run API that Terraform uses, not a version of our service.

resource "google_cloud_run_v2_service" "service" {
  name                = local.service_name
  location            = var.region
  deletion_protection = false # Let Terraform replace or remove the service if needed

  template {
    service_account = google_service_account.cloud_run.email

    # Never more than one copy running, so two updates can't happen at once
    scaling {
      max_instance_count = 1
    }

    containers {
      image = "${local.image_repo}/${local.service_name}:${var.image_tag}"

      # Settings main.py reads with os.environ.get(...)
      env {
        name  = "BUCKET_NAME"
        value = google_storage_bucket.bucket.name
      }
      env {
        name  = "SHEET_NAME"
        value = var.sheet_name
      }
      env {
        name  = "API_KEY"
        value = var.api_key
      }
    }
  }

  depends_on = [
    google_project_service.apis,
    google_storage_bucket_iam_member.cloud_run_bucket_access,
  ]
}

# Public URL, as the Apps Script can't send a Google login. Requests need the API key.
resource "google_cloud_run_v2_service_iam_member" "public_access" {
  name     = google_cloud_run_v2_service.service.name
  location = google_cloud_run_v2_service.service.location
  role     = "roles/run.invoker"
  member   = "allUsers"
}
