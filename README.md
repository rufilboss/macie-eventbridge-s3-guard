# Macie + EventBridge + S3 Guard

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
├── LICENSE
└── README.md
```

## Before you start

- Use a **personal or training AWS account**, never an employer or production account.
- Choose one AWS Region and use it for the S3 bucket, Macie, EventBridge, and Lambda.
- Have permission to create S3 buckets, enable Macie, create IAM roles and policies, create a Lambda function, and create an EventBridge rule.
- Use only synthetic data. Do not upload real personal information, credentials, or production data.

### Cost and safety

AWS charges may apply for Macie, S3, Lambda, EventBridge, and CloudWatch Logs. Macie charges depend on enabled features and data analyzed; check the current [Amazon Macie pricing](https://aws.amazon.com/macie/pricing/) before enabling it. Set an AWS Budget if this is a new account.

Keep S3 Block Public Access enabled throughout the lab. You can test remediation with the provided Lambda test event without making a bucket or object public. Never put real or sensitive data in a publicly accessible bucket. Delete the lab resources after testing.

## Step 1: Create a private lab bucket

1. In the AWS console, open **S3** and select **Create bucket**.
2. Select the same Region you will use for the rest of the lab.
3. Give the bucket a globally unique name, for example `unilorin-macie-lab-2026-yourname`.
4. Leave **Block all public access** enabled.
5. Optionally enable **Bucket Versioning**. The Lambda supports findings that identify a specific object version.
6. Create the bucket and note its exact name.
7. Upload a small, harmless text file such as `lab/sample.txt`. Use synthetic content only.

In the steps below, replace `YOUR_UNIQUE_BUCKET_NAME` with that exact bucket name.

## Step 2: Enable Amazon Macie

1. Open **Amazon Macie** in the same Region and choose **Get started** / **Enable Macie** if it is not already enabled.
2. Review the Macie dashboard and discovery settings. Automated sensitive data discovery availability and behavior can depend on the account and Region.
3. For an optional discovery exercise, create a one-time sensitive data discovery job that includes only your lab bucket. Use a harmless synthetic sample and review the job's estimated cost before running it.

Macie does not necessarily create a finding immediately for an existing bucket setting. For the repeatable first test, use the Lambda console test in Step 6. Macie also offers sample findings for exploring the event structure; sample findings are illustrative and do not necessarily target your lab bucket.

## Step 3: Create the Lambda execution role

1. In **IAM → Roles → Create role**, choose **AWS service** as the trusted entity and **Lambda** as the use case.
2. Attach the AWS-managed `AWSLambdaBasicExecutionRole` policy for CloudWatch Logs.
3. Name the role `s3-self-healing-remediator-role` and create it.
4. Open the role, select **Add permissions → Create inline policy**, choose the JSON editor, and paste the contents of [`iam/lambda-remediator-policy.json`](iam/lambda-remediator-policy.json).
5. Replace every occurrence of `YOUR_UNIQUE_BUCKET_NAME` in the resource ARNs and save the policy.

The policy permits changing bucket-level public-access settings only on the lab bucket, and reading/writing object tags only on objects in that bucket. Version-tag actions are included for the optional versioning exercise. It does not grant object read, write, or delete access.

## Step 4: Create and configure the Lambda function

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

## Step 5: Create the EventBridge rule

1. In **Amazon EventBridge → Rules → Create rule**, set the name to `macie-high-finding-remediation`.
2. Use the **default** event bus and choose a rule with an event pattern.
3. Select **Custom pattern (JSON editor)** and paste [`eventbridge/macie-high-finding-rule.json`](eventbridge/macie-high-finding-rule.json).
4. Choose **AWS service** as the target type, then select the Lambda function `s3-self-healing-remediator`.
5. Complete the wizard. Allow the console to add permission for EventBridge to invoke the Lambda.

The pattern matches high-severity Macie findings. The function itself further restricts actions to the supported finding types and configured lab bucket; other high-severity findings are safely ignored.

## Step 6: Test and verify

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
