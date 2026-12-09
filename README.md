# Automated S3 Security Remediation with Amazon Macie and AWS Lambda

A small, hands-on AWS security lab for **AWS Student Community Day UNILORIN 2026**. Amazon Macie findings are delivered through Amazon EventBridge to a Python Lambda function, which applies two deliberately narrow remediations to one lab bucket:

- Re-enable all four S3 Block Public Access settings when Macie reports `Policy:IAMUser/S3BlockPublicAccessDisabled`.
- Add review tags to an object when Macie reports a `SensitiveData:S3Object/...` finding.

This is a learning example, not a production incident-response system. It does not delete, move, or change object contents. Review the finding and the effects of each action before adapting this pattern for real data.

## What you'll build

```text
Amazon Macie ── Macie Finding (High) ──> Amazon EventBridge
                                              │
                                              ▼
                                      Lambda remediator
                                        │          │
                         Block Public Access     S3 object tags
```

The Lambda only operates on the single bucket configured in `LAB_BUCKET_NAME`. It ignores unsupported finding types and findings for other buckets. AWS API and configuration errors are logged and surfaced as failed Lambda invocations rather than reported as successful remediation.

## Repository layout

```text
.
├── eventbridge/
│   └── macie-high-finding-rule.json
├── iam/
│   └── lambda-remediator-policy.json
├── lambda/
│   ├── lambda_function.py
│   └── test_event.json
├── terraform/
│   ├── main.tf
│   ├── outputs.tf
│   ├── variables.tf
│   └── versions.tf
├── LICENSE
└── README.md
```

## Provision the lab with Terraform

The Terraform configuration provisions the private, versioned S3 bucket; enables Macie in the selected Region; creates the least-privilege Lambda role, function, and retained CloudWatch log group; and connects the high-severity Macie EventBridge rule to the function. Terraform packages the existing Lambda source automatically. It does not upload demo data or create/run a sensitive-data discovery job, avoiding an unexpected scan or charge.

> **Cost and account-wide impact:** Enabling Macie can incur ongoing charges and enables Macie for the AWS account in the chosen Region, not just this lab bucket. Macie monitors S3 bucket security metadata across the account, and discovery features may analyze data. Review [Macie pricing](https://aws.amazon.com/macie/pricing/) and your account's existing workloads before applying. This lab is intended for a dedicated personal or training account.

### Prerequisites

- Terraform 1.5 or later.
- AWS credentials configured using your normal AWS CLI profile, IAM Identity Center (SSO), or environment-based AWS authentication. Terraform does not create AWS credentials.
- An AWS principal permitted to create S3, Macie, IAM, Lambda, EventBridge, and CloudWatch Logs resources.

### Deploy

From the repository root, run:

```bash
cd terraform
terraform init
terraform fmt -check
terraform validate
terraform plan
terraform apply
```

Review the plan and type `yes` when prompted. No manual packaging, console setup, or bucket-name editing is needed. The bucket name is generated from your AWS account and a random suffix. The default Region is `us-east-1`; to choose another Region, add `-var="aws_region=eu-west-1"` to `terraform plan` and `terraform apply`. Pass the same variable to later commands such as `terraform destroy`, or set the value in an untracked `terraform.tfvars` file.

Terraform prints the bucket, Lambda, and EventBridge rule names when deployment completes. The bucket is private, has all four Block Public Access settings enabled, uses default S3-managed encryption, and has versioning enabled by default.

If Macie was already enabled manually in the selected account and Region, import the existing Macie account into Terraform state before applying:

```bash
terraform import aws_macie2_account.this YOUR_AWS_ACCOUNT_ID
```

For a non-default Region, pass the same `-var="aws_region=..."` setting to the import command as well.

Terraform creates local state in this directory. Keep that state private and back it up appropriately; do not commit it. The Terraform lock file should be committed to keep provider versions reproducible.

### Test the deployed resources

1. Copy the generated bucket name from the Terraform output.
2. In the Lambda console, create a test event from [`lambda/test_event.json`](lambda/test_event.json), replacing `YOUR_UNIQUE_BUCKET_NAME` with the generated name.
3. Run the event to exercise the bucket public-access remediation, then verify the four Block Public Access settings in S3.
4. To test object tagging, upload a harmless synthetic file to the bucket and run a test event with `detail.type` set to `SensitiveData:S3Object/Personal` and `detail.resourcesAffected.s3Object.key` set to that object's key.
5. Review the Lambda log group and EventBridge metrics in CloudWatch.

The synthetic Lambda test event validates the Lambda-to-S3 action, not Macie detection. The Terraform event rule receives actual Macie findings. Use synthetic data only and do not make the bucket public to test this lab.

### Destroy the lab

After testing, remove any uploaded objects and object versions, then run:

```bash
terraform destroy
```

Review and confirm the destruction. The bucket is intentionally configured with `force_destroy = false`, so Terraform will refuse to delete it while objects or versions remain. Destroying the Macie account resource disables Macie for this account and Region; check whether other workloads depend on it first. Charges can continue until billable services are disabled or removed.

Use the console-only steps below only if you are not deploying with Terraform. Do not mix the console and Terraform workflows for the same resources.

## Before you start

- Use a **personal or training AWS account**, never an employer or production account.
- Choose one AWS Region and use it for the S3 bucket, Macie, EventBridge, and Lambda.
- Have permission to create S3 buckets, enable Macie, create IAM roles and policies, create a Lambda function, and create an EventBridge rule.
- Use only synthetic data. Do not upload real personal information, credentials, or production data.

### Cost and safety

AWS charges may apply for Macie, S3, Lambda, EventBridge, and CloudWatch Logs. Macie charges depend on enabled features and data analyzed; check the current [Amazon Macie pricing](https://aws.amazon.com/macie/pricing/) before enabling it. Set an AWS Budget if this is a new account.

Keep S3 Block Public Access enabled throughout the lab. You can test remediation with the provided Lambda test event without making a bucket or object public. Never put real or sensitive data in a publicly accessible bucket. Delete the lab resources after testing.

## Console-only deployment (alternative to Terraform)

### Step 1: Create a private lab bucket

1. In the AWS console, open **S3** and select **Create bucket**.
2. Select the same Region you will use for the rest of the lab.
3. Give the bucket a globally unique name, for example `unilorin-macie-lab-2026-yourname`.
4. Leave **Block all public access** enabled.
5. Optionally enable **Bucket Versioning**. The Lambda supports findings that identify a specific object version.
6. Create the bucket and note its exact name.
7. Upload a small, harmless text file such as `lab/sample.txt`. Use synthetic content only.

In the steps below, replace `YOUR_UNIQUE_BUCKET_NAME` with that exact bucket name.

### Step 2: Enable Amazon Macie

1. Open **Amazon Macie** in the same Region and choose **Get started** / **Enable Macie** if it is not already enabled.
2. Review the Macie dashboard and discovery settings. Automated sensitive data discovery availability and behavior can depend on the account and Region.
3. For an optional discovery exercise, create a one-time sensitive data discovery job that includes only your lab bucket. Use a harmless synthetic sample and review the job's estimated cost before running it.

Macie does not necessarily create a finding immediately for an existing bucket setting. For the repeatable first test, use the Lambda console test in Step 6. Macie also offers sample findings for exploring the event structure; sample findings are illustrative and do not necessarily target your lab bucket.

### Step 3: Create the Lambda execution role

1. In **IAM → Roles → Create role**, choose **AWS service** as the trusted entity and **Lambda** as the use case.
2. Attach the AWS-managed `AWSLambdaBasicExecutionRole` policy for CloudWatch Logs.
3. Name the role `s3-self-healing-remediator-role` and create it.
4. Open the role, select **Add permissions → Create inline policy**, choose the JSON editor, and paste the contents of [`iam/lambda-remediator-policy.json`](iam/lambda-remediator-policy.json).
5. Replace every occurrence of `YOUR_UNIQUE_BUCKET_NAME` in the resource ARNs and save the policy.

The policy permits changing bucket-level public-access settings only on the lab bucket, and reading/writing object tags only on objects in that bucket. Version-tag actions are included for the optional versioning exercise. It does not grant object read, write, or delete access.

### Step 4: Create and configure the Lambda function

1. In **Lambda → Create function**, select **Author from scratch**.
2. Set the function name to `s3-self-healing-remediator` and choose Python 3.10 or later.
3. Under **Change default execution role**, choose **Use an existing role** and select `s3-self-healing-remediator-role`.
4. Create the function.
5. In **Configuration → Environment variables**, add:

   | Key | Value |
   | --- | --- |
   | `LAB_BUCKET_NAME` | `YOUR_UNIQUE_BUCKET_NAME` |

6. In the function's code editor, replace `lambda_function.py` with [`lambda/lambda_function.py`](lambda/lambda_function.py), then choose **Deploy**.

The Python Lambda runtime includes `boto3`; no dependency installation is needed for this example.

### Step 5: Create the EventBridge rule

1. In **Amazon EventBridge → Rules → Create rule**, set the name to `macie-high-finding-remediation`.
2. Use the **default** event bus and choose a rule with an event pattern.
3. Select **Custom pattern (JSON editor)** and paste [`eventbridge/macie-high-finding-rule.json`](eventbridge/macie-high-finding-rule.json).
4. Choose **AWS service** as the target type, then select the Lambda function `s3-self-healing-remediator`.
5. Complete the wizard. Allow the console to add permission for EventBridge to invoke the Lambda.

The pattern matches high-severity Macie findings. The function itself further restricts actions to the supported finding types and configured lab bucket; other high-severity findings are safely ignored.

### Step 6: Test and verify

### Test the public-access remediation without making the bucket public

1. In **Lambda → Functions → s3-self-healing-remediator → Test**, create a test event using [`lambda/test_event.json`](lambda/test_event.json).
2. Replace `YOUR_UNIQUE_BUCKET_NAME` with your bucket name. The sample describes a `Policy:IAMUser/S3BlockPublicAccessDisabled` finding.
3. Run the test. A successful response means Lambda called S3 to set all four bucket-level Block Public Access flags to `true`.
4. Verify the setting in **S3 → your bucket → Permissions → Block public access (bucket settings)**.

The sample event is synthetic; it tests the Lambda action, not Macie's detection or EventBridge delivery.

### Test sensitive-object tagging

1. Upload `lab/sample.txt` to the lab bucket if you have not already.
2. Create another Lambda test event using the same structure, setting:
   - `detail.type` to `SensitiveData:S3Object/Personal`
   - `detail.resourcesAffected.s3Object.key` to `lab/sample.txt`
3. Run it, then check **S3 → your bucket → Objects → `lab/sample.txt` → Properties → Tags**.
4. The Lambda adds or replaces `SecurityStatus=QuarantineReview` and `MacieFinding=SensitiveData:S3Object/Personal`, preserving other existing tags.

For versioned buckets, if the event includes `detail.resourcesAffected.s3Object.versionId`, the tags are applied to that version.

### Verify logs and EventBridge delivery

- Review `/aws/lambda/s3-self-healing-remediator` in **CloudWatch → Log groups**.
- To test the full Macie-to-EventBridge path, use a real or Macie sample finding in the same Region and account, and confirm the EventBridge rule has an invocation. Sample findings might not target your configured bucket, so the Lambda will ignore them unless their affected bucket is the lab bucket.
- If an invocation fails, inspect the Lambda error and CloudWatch logs. Common causes include a missing or incorrect `LAB_BUCKET_NAME`, a bucket in a different Region, or an execution-role policy that still contains the placeholder bucket name.

## How the sample behaves

| Macie finding type | Lambda action |
| --- | --- |
| `Policy:IAMUser/S3BlockPublicAccessDisabled` | Sets all four bucket-level Block Public Access flags to `true`. |
| `SensitiveData:S3Object/...` with an object key | Preserves existing tags and adds/replaces the two review tags. |
| Any other type, missing target, or a bucket other than `LAB_BUCKET_NAME` | Skips remediation. |

The function does not treat every policy finding as a public-access issue. In particular, findings about external sharing or encryption need separate investigation and remediation choices.

## Cleanup

1. Disable or delete the EventBridge rule.
2. Delete the Lambda function.
3. Delete the Lambda execution role and its inline policy.
4. Empty and delete the lab bucket. For versioned buckets, delete all object versions and delete markers before deleting the bucket.
5. If you enabled Macie only for this lab, disable it after checking whether other account workloads depend on it. Review any discovery jobs and account-level settings before doing so.
6. Review CloudWatch log groups and delete the lab log group if you no longer need it.
7. Check your AWS billing dashboard after the exercise.

## References

- [Amazon Macie finding event schema](https://docs.aws.amazon.com/macie/latest/user/findings-publish-event-schemas.html)
- [Types of Macie findings](https://docs.aws.amazon.com/macie/latest/user/findings-types.html)
- [Amazon S3 Block Public Access](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html)
- [Amazon Macie pricing](https://aws.amazon.com/macie/pricing/)

## License

This project is available under the [MIT License](LICENSE).
