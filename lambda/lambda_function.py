import json
import logging
import os

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3_client = boto3.client("s3")

PUBLIC_ACCESS_FINDING_TYPES = {
    "Policy:IAMUser/S3BlockPublicAccessDisabled",
    "Policy:IAMUser/S3BucketPublic",
}
SENSITIVE_DATA_FINDING_PREFIX = "SensitiveData:S3Object/"


def enable_bucket_public_access_block(bucket_name: str) -> None:
    """Enforce all four S3 Block Public Access settings on a bucket."""
    s3_client.put_public_access_block(
        Bucket=bucket_name,
        PublicAccessBlockConfiguration={
            "BlockPublicAcls": True,
            "IgnorePublicAcls": True,
            "BlockPublicPolicy": True,
            "RestrictPublicBuckets": True,
        },
    )
    logger.info("Enabled Block Public Access for the configured lab bucket.")


def tag_sensitive_object(
    bucket_name: str,
    object_key: str,
    finding_type: str,
    version_id: str | None = None,
) -> None:
    """Preserve existing object tags and add the Macie review tags."""
    version_args = {"VersionId": version_id} if version_id else {}
    response = s3_client.get_object_tagging(
        Bucket=bucket_name,
        Key=object_key,
        **version_args,
    )
    existing_tags = response.get("TagSet", [])
    updated_tags = [
        tag
        for tag in existing_tags
        if tag["Key"] not in {"SecurityStatus", "MacieFinding"}
    ]
    updated_tags.extend(
        [
            {"Key": "SecurityStatus", "Value": "QuarantineReview"},
            {"Key": "MacieFinding", "Value": finding_type[:120]},
        ]
    )

    s3_client.put_object_tagging(
        Bucket=bucket_name,
        Key=object_key,
        Tagging={"TagSet": updated_tags},
        **version_args,
    )
    logger.info("Tagged the affected object for review.")


def lambda_handler(event, context):
    """Handle a Macie finding for the explicitly configured lab bucket."""
    lab_bucket_name = os.environ.get("LAB_BUCKET_NAME")
    if not lab_bucket_name:
        raise RuntimeError("The LAB_BUCKET_NAME environment variable is required.")

    detail = event.get("detail", {})
    finding_type = detail.get("type", "")
    resources = detail.get("resourcesAffected", {})
    bucket_info = resources.get("s3Bucket") or {}
    object_info = resources.get("s3Object") or {}
    bucket_name = bucket_info.get("name")

    logger.info(
        "Received Macie finding id=%s type=%s",
        detail.get("id", "unknown"),
        finding_type or "unknown",
    )

    if not bucket_name:
        logger.info("Finding has no S3 bucket target; skipping.")
        return {"statusCode": 200, "body": "No S3 bucket target"}

    if bucket_name != lab_bucket_name:
        logger.info("Finding is outside the configured lab bucket; skipping.")
        return {"statusCode": 200, "body": "Outside configured lab bucket"}

    if finding_type in PUBLIC_ACCESS_FINDING_TYPES:
        enable_bucket_public_access_block(bucket_name)
    elif finding_type.startswith(SENSITIVE_DATA_FINDING_PREFIX):
        object_key = object_info.get("key")
        if not object_key:
            logger.info("Sensitive-data finding has no object key; skipping.")
            return {"statusCode": 200, "body": "No S3 object target"}

        tag_sensitive_object(
            bucket_name=bucket_name,
            object_key=object_key,
            finding_type=finding_type,
            version_id=object_info.get("versionId"),
        )
    else:
        logger.info("Finding type is not handled by this lab; skipping.")
        return {"statusCode": 200, "body": "Unsupported finding type"}

    return {
        "statusCode": 200,
        "body": json.dumps(
            {
                "message": "Remediation workflow executed",
                "bucket": bucket_name,
                "findingType": finding_type,
            }
        ),
    }
