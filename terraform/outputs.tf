output "aws_region" {
  description = "Region containing the lab resources."
  value       = var.aws_region
}

output "bucket_name" {
  description = "Name of the private S3 lab bucket."
  value       = aws_s3_bucket.lab.bucket
}

output "lambda_function_name" {
  description = "Name of the remediation Lambda function."
  value       = aws_lambda_function.remediator.function_name
}

output "eventbridge_rule_name" {
  description = "Name of the EventBridge rule for high-severity Macie findings."
  value       = aws_cloudwatch_event_rule.macie_high_findings.name
}
