output "app_url" {
  description = "Public URL of the app (SPA + API behind one CloudFront domain)."
  value       = "https://${aws_cloudfront_distribution.main.domain_name}"
}

output "ecr_repository_url" {
  description = "Push the backend image here, then apply with -var image_tag=<tag>."
  value       = aws_ecr_repository.backend.repository_url
}

output "frontend_bucket" {
  description = "Sync the built frontend (frontend/dist) to this S3 bucket."
  value       = aws_s3_bucket.frontend.id
}

output "cloudfront_distribution_id" {
  description = "Invalidate this distribution after a frontend deploy."
  value       = aws_cloudfront_distribution.main.id
}

output "alb_dns_name" {
  description = "Direct ALB hostname (debugging; public traffic goes via CloudFront)."
  value       = aws_lb.main.dns_name
}

output "rds_endpoint" {
  description = "RDS Postgres endpoint (empty unless enable_rds=true)."
  value       = var.enable_rds ? aws_db_instance.main[0].address : ""
}
