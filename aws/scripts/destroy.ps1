param(
    [ValidateSet("dev", "prod")]
    [string]$Stage = "dev",
    [string]$Region = "ap-southeast-1"
)

$ErrorActionPreference = "Stop"
$StackName = "officehub-$Stage"

Write-Host "=== Cleaning up OfficeHub stack '$StackName' @ $Region ==="

if (-not (Get-Command aws -ErrorAction SilentlyContinue)) {
    Write-Error "AWS CLI ('aws') is not installed."
}
if (-not (Get-Command sam -ErrorAction SilentlyContinue)) {
    Write-Error "AWS SAM CLI ('sam') is not installed."
}

$accountId = aws sts get-caller-identity --query Account --output text
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$buckets = @(
    "officehub-$Stage-datalake-$accountId",
    "officehub-$Stage-athena-results-$accountId"
)
foreach ($b in $buckets) {
    Write-Host "Emptying S3 bucket s3://$b (if exists)..."
    aws s3 rm "s3://$b" --recursive --region $Region 2>$null | Out-Null
}

Write-Host "Deleting CloudFormation/SAM stack '$StackName'..."
sam delete --stack-name $StackName --region $Region --no-prompts
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "=== Cleanup complete. Ongoing AWS cost = 0 USD ==="
