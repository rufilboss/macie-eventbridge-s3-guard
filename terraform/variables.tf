variable "aws_region" {
  description = "AWS Region for all lab resources."
  type        = string
  default     = "us-east-1"
}

variable "name_prefix" {
  description = "Lowercase prefix used in generated AWS resource names."
  type        = string
  default     = "macie-s3-guard"

  validation {
    condition     = length(var.name_prefix) <= 30 && can(regex("^[a-z0-9][a-z0-9-]*[a-z0-9]$", var.name_prefix))
    error_message = "name_prefix must be 2-30 lowercase letters, numbers, or hyphens, and start and end with a letter or number."
  }
}

variable "enable_bucket_versioning" {
  description = "Enable S3 bucket versioning for the lab bucket."
  type        = bool
  default     = true
}

variable "log_retention_days" {
  description = "Number of days to retain Lambda logs."
  type        = number
  default     = 14

  validation {
    condition     = contains([1, 3, 5, 7, 14, 30, 60, 90, 120, 150, 180, 365, 400, 545, 731, 1827, 3653], var.log_retention_days)
    error_message = "log_retention_days must be a supported CloudWatch Logs retention period."
  }
}

variable "tags" {
  description = "Additional tags to apply to supported AWS resources."
  type        = map(string)
  default     = {}
}
