terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.40"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

provider "aws" {
  region = var.region
  default_tags {
    tags = {
      Project   = var.project
      ManagedBy = "terraform"
    }
  }
}

# CloudFront's ACM certs must live in us-east-1. We use the default CloudFront
# domain + cert here, so this alias is reserved for a future custom domain.
provider "aws" {
  alias  = "us_east_1"
  region = "us-east-1"
}
