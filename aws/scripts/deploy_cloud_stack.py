"""
Deploy OfficeHub B2B Cloud Stack to AWS Academy Learner Lab (us-east-1, LabRole).
1. Packages `backend/` and uploads to S3 artifacts bucket
2. Deploys CloudFormation stack `OfficeHub-B2B-Dev` (S3, 11 Person B DynamoDB tables,
   EventBridge, SNS, SecretsManager, Glue, Athena, Lambda, HTTP API Gateway)
3. Uploads all 55+ WebP media assets from `backend/static/uploads/` to `officehub-media-dev-*`
"""

from __future__ import annotations

import io
import os
import sys
import zipfile
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
TEMPLATE_PATH = ROOT_DIR / "aws" / "cloudformation-learner-lab.yaml"
STACK_NAME = "OfficeHub-B2B-Dev"
REGION = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")


def build_backend_zip() -> bytes:
    buf = io.BytesIO()
    backend_dir = ROOT_DIR / "backend"
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in backend_dir.rglob("*.py"):
            if "__pycache__" in file_path.parts:
                continue
            zf.write(file_path, file_path.relative_to(ROOT_DIR).as_posix())
    return buf.getvalue()


def ensure_bucket(s3, bucket_name: str) -> None:
    try:
        s3.head_bucket(Bucket=bucket_name)
    except ClientError:
        s3.create_bucket(Bucket=bucket_name)
        print(f"Created bucket: {bucket_name}")


def main() -> None:
    sts = boto3.client("sts", region_name=REGION)
    account_id = sts.get_caller_identity()["Account"]
    print(f"Account: {account_id} | Region: {REGION}")

    s3 = boto3.client("s3", region_name=REGION)
    artifacts_bucket = f"officehub-artifacts-dev-{account_id}"
    ensure_bucket(s3, artifacts_bucket)

    code_key = "artifacts/officehub-backend.zip"
    zip_bytes = build_backend_zip()
    s3.put_object(Bucket=artifacts_bucket, Key=code_key, Body=zip_bytes)
    print(f"Uploaded {code_key} ({len(zip_bytes)} bytes) to s3://{artifacts_bucket}")

    cfn = boto3.client("cloudformation", region_name=REGION)
    template_body = TEMPLATE_PATH.read_text(encoding="utf-8")
    params = [
        {"ParameterKey": "Stage", "ParameterValue": "dev"},
        {"ParameterKey": "LabRoleArn", "ParameterValue": f"arn:aws:iam::{account_id}:role/LabRole"},
        {"ParameterKey": "ArtifactsBucket", "ParameterValue": artifacts_bucket},
        {"ParameterKey": "CodeZipKey", "ParameterValue": code_key},
    ]

    exists = False
    try:
        resp = cfn.describe_stacks(StackName=STACK_NAME)
        status = resp["Stacks"][0]["StackStatus"]
        if status == "ROLLBACK_COMPLETE":
            print(f"Deleting old ROLLBACK_COMPLETE stack {STACK_NAME}...")
            cfn.delete_stack(StackName=STACK_NAME)
            cfn.get_waiter("stack_delete_complete").wait(StackName=STACK_NAME)
        else:
            exists = True
    except ClientError:
        exists = False

    if exists:
        try:
            cfn.update_stack(StackName=STACK_NAME, TemplateBody=template_body, Parameters=params)
            print(f"Updating stack {STACK_NAME}...")
            cfn.get_waiter("stack_update_complete").wait(StackName=STACK_NAME)
        except ClientError as exc:
            if "No updates are to be performed" in str(exc):
                print(f"Stack {STACK_NAME} already up to date.")
            else:
                raise
    else:
        cfn.create_stack(StackName=STACK_NAME, TemplateBody=template_body, Parameters=params)
        print(f"Creating stack {STACK_NAME} (waiting for CREATE_COMPLETE)...")
        cfn.get_waiter("stack_create_complete").wait(StackName=STACK_NAME)

    stack_info = cfn.describe_stacks(StackName=STACK_NAME)["Stacks"][0]
    print(f"Stack {STACK_NAME} status: {stack_info['StackStatus']}")
    outputs = {o["OutputKey"]: o["OutputValue"] for o in stack_info.get("Outputs", [])}
    for k, v in outputs.items():
        print(f"  {k} = {v}")

    # Upload 55+ WebP media assets to S3 MediaBucket
    media_bucket = outputs.get("MediaBucketName", f"officehub-media-dev-{account_id}")
    uploads_root = ROOT_DIR / "backend" / "static" / "uploads"
    count = 0
    for fpath in uploads_root.rglob("*.webp"):
        rel = fpath.relative_to(uploads_root).as_posix()
        s3.upload_file(
            str(fpath),
            media_bucket,
            f"uploads/{rel}",
            ExtraArgs={"ContentType": "image/webp"},
        )
        count += 1
    print(f"Uploaded {count} WebP media assets to s3://{media_bucket}/uploads/")


if __name__ == "__main__":
    main()
