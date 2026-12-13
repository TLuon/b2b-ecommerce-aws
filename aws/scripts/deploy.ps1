param(
    [ValidateSet("dev", "prod")]
    [string]$Stage = "dev",
    [string]$Region = "ap-southeast-1",
    [ValidateSet("true", "false")]
    [string]$EnablePaidAddons = "false",
    [string]$AlertEmail = "",
    [switch]$Seed
)

$ErrorActionPreference = "Stop"
$StackName = "officehub-$Stage"

Write-Host "=== OfficeHub B2B AWS SAM Deployment ($StackName @ $Region) ==="

if (-not (Get-Command aws -ErrorAction SilentlyContinue)) {
    Write-Error "AWS CLI ('aws') is not installed. Install with: winget install Amazon.AWSCLI"
}
if (-not (Get-Command sam -ErrorAction SilentlyContinue)) {
    Write-Error "AWS SAM CLI ('sam') is not installed. Install with: winget install Amazon.SAM-CLI"
}

Write-Host "[1/4] Validating SAM template..."
sam validate -t aws/template.yaml --region $Region
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[2/4] Building SAM application..."
sam build -t aws/template.yaml --base-dir .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[3/4] Deploying stack '$StackName' (EnablePaidAddons=$EnablePaidAddons)..."
$overrides = "Stage=$Stage EnablePaidAddons=$EnablePaidAddons AlertEmail=$AlertEmail"
sam deploy `
    --stack-name $StackName `
    --region $Region `
    --capabilities CAPABILITY_IAM `
    --resolve-s3 `
    --no-confirm-changeset `
    --no-fail-on-empty-changeset `
    --parameter-overrides $overrides
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if ($Seed) {
    Write-Host "[4/4] Seeding DynamoDB tables in $Region..."
    $env:APP_ENV = "aws"
    $env:AWS_REGION = $Region
    $env:TABLE_PREFIX = "oh-$Stage-"
    .\.venv\Scripts\python.exe -m backend.database.seed
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} else {
    Write-Host "[4/4] Skipping seed (pass -Seed to populate DynamoDB tables)."
}

Write-Host "=== Deployment completed successfully! ==="
