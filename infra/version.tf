terraform {
  required_version = "~> 1.17"

  required_providers {
    aws = {
      source  = "hashicorp/aws" # AWS 자원 만드는 플러그인
      version = "~> 6.65"
    }
  }
}