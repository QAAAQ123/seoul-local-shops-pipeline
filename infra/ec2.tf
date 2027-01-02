# 최신 Amazon Linux 2023 이미지 번호 (Session Manager용 프로그램이 들어 있음)
data "aws_ssm_parameter" "al2023" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

# 들어오는 연결은 모두 막고 나가는 연결만 허용
# Session Manager는 EC2와 PC가 각각 AWS로 연결하고 AWS가 중개하므로 들어오는 포트가 필요 없다
resource "aws_security_group" "ec2" {
  name        = "seoul-shops-ec2"
  description = "No inbound, all outbound"

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_instance" "pipeline" {
  ami                    = data.aws_ssm_parameter.al2023.insecure_value
  instance_type          = "m7i-flex.large"
  iam_instance_profile   = aws_iam_instance_profile.ec2.name
  vpc_security_group_ids = [aws_security_group.ec2.id]

  root_block_device {
    volume_type = "gp3"
    volume_size = 30
    encrypted   = true
  }

  metadata_options {
    http_tokens                 = "required" # IMDSv2만 허용
    http_put_response_hop_limit = 2          # 컨테이너 안에서도 IAM 역할을 쓰기 위해 필요
  }

  tags = {
    Name = "seoul-shops-pipeline"
  }

  lifecycle {
    ignore_changes = [ami] # 새이미지가 나와도 EC2를 지우고 다시 만들지 않음
  }
}