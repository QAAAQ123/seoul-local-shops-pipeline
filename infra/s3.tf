# 원본(raw) 데이터
resource "aws_s3_bucket" "raw" {
  bucket = "seoul-shops-raw" #bucket 이름
}

# 버킷이 인터넷에 공개되지 않게 막는 설정
resource "aws_s3_bucket_public_access_block" "raw" {
  bucket = aws_s3_bucket.raw.id # 위에서 만든 raw 버킷에 적용

  block_public_acls       = true # 공개 ACL(객체·버킷별 접근 권한) 설정을 거부
  block_public_policy     = true # 공개 버킷 정책 설정을 거부
  ignore_public_acls      = true # 이미 있는 공개 ACL은 무시
  restrict_public_buckets = true # 공개 정책이 있어도 내 계정과 AWS 서비스만 접근
}

# 화면용 Parquet(mart) 데이터
resource "aws_s3_bucket" "mart" {
  bucket = "seoul-shops-mart"
}

resource "aws_s3_bucket_public_access_block" "mart" {
  bucket = aws_s3_bucket.mart.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}