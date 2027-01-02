# EC2가 사용할 Role
resource "aws_iam_role" "ec2" {
  name = "seoul-shops-ec2"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "ec2.amazonaws.com" }
    }]
  })
}

# 위 EC2 Role에게 줄 권한: S3 버킷 2개, SSM 비밀값 접근
resource "aws_iam_role_policy" "ec2" {
  name = "seoul-shops-ec2"   # EC2 권한 정책 이름
  role = aws_iam_role.ec2.id # EC2 Role과 연결

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = "s3:ListBucket"
        Resource = [aws_s3_bucket.raw.arn, aws_s3_bucket.mart.arn]
      },
      {
        # raw는 append-only여서 삭제 권한 부여하지 않음
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:PutObject"]
        Resource = "${aws_s3_bucket.raw.arn}/*"
      },
      {
        #mart는 배치가 돌 때마다(매일) 지우고 다시 써야함
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
        Resource = "${aws_s3_bucket.mart.arn}/*"
      },
      {
        # SSM에서 변수들 가져오기
        Effect   = "Allow"
        Action   = "ssm:GetParameter"
        Resource = "arn:aws:ssm:ap-southeast-2:*:parameter/seoul-shops/prod/*"
      }
    ]
  })
}

# Session Manager로 접속하기 위한 권한
resource "aws_iam_role_policy_attachment" "ec2_session_manager" {
  role       = aws_iam_role.ec2.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

# EC2에 역할을 붙일 때 쓰는 연결 자원
resource "aws_iam_instance_profile" "ec2" {
  name = "seoul-shops-ec2"
  role = aws_iam_role.ec2.name
}