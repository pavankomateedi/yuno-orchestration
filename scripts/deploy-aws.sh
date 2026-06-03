#!/usr/bin/env bash
# Redeploy Yuno to existing AWS infra (see DEPLOY-AWS.md for first-time setup).
# Builds + pushes the backend image, rolls the ECS service, and publishes the
# frontend to S3 + CloudFront. Run from the repo root.
#
#   scripts/deploy-aws.sh <image_tag> [--with-openclaw]
set -euo pipefail

TAG="${1:?usage: deploy-aws.sh <image_tag> [--with-openclaw]}"
BUILD_ARGS=()
[ "${2:-}" = "--with-openclaw" ] && BUILD_ARGS=(--build-arg WITH_OPENCLAW=1)

ECR=$(terraform -chdir=infra output -raw ecr_repository_url)
BUCKET=$(terraform -chdir=infra output -raw frontend_bucket)
DIST=$(terraform -chdir=infra output -raw cloudfront_distribution_id)
REGION=$(aws configure get region || echo us-east-1)

echo "==> Backend image $ECR:$TAG"
aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "$ECR"
docker build "${BUILD_ARGS[@]}" -t "$ECR:$TAG" backend
docker push "$ECR:$TAG"

echo "==> Rolling ECS service to $TAG"
terraform -chdir=infra apply -auto-approve -var "image_tag=$TAG"

echo "==> Frontend build + publish"
( cd frontend && pnpm install && pnpm build )
aws s3 sync frontend/dist "s3://$BUCKET" --delete
aws cloudfront create-invalidation --distribution-id "$DIST" --paths "/*" >/dev/null

echo "==> Done: $(terraform -chdir=infra output -raw app_url)"
