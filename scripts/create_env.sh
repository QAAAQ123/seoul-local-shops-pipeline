#!/usr/bin/env bash
# EC2에서 SSM Parameter Store의 비밀값을 받아 운영용 .env를 만든다
# 사용법: bash scripts/create_env.sh <만들 파일 경로>
set -euo pipefail

output="${1:?사용법: bash scripts/create_env.sh <만들 파일 경로>}"

# SSM에 /seoul-shops/prod/<이름>으로 등록한 비밀값
secrets=(
  DATA_GO_KR_API_KEY
  SGIS_SERVICE_ID
  SGIS_SERVICE_SECRET
  AIRFLOW_FERNET_KEY
  AIRFLOW_SECRET_KEY
  AIRFLOW_JWT_SECRET
  POSTGRES_PASSWORD
  AIRFLOW_ADMIN_PASSWORD
)

# 임시 파일에 다 쓴 뒤 옮긴다. 중간에 실패하면 기존 파일이 그대로 남는다
# mktemp로 만든 파일은 소유자만 읽고 쓸 수 있다(600)
tmp="$(mktemp "$output.XXXXXX")"
trap 'rm -f "$tmp"' EXIT

# 비밀이 아닌 값
cat > "$tmp" <<'EOF'
AIRFLOW_UID=1000
S3_ENDPOINT_URL=https://s3.ap-southeast-2.amazonaws.com
POSTGRES_USER=airflow
POSTGRES_DB=airflow
EOF

for name in "${secrets[@]}"; do
  value="$(aws ssm get-parameter --name "/seoul-shops/prod/$name" --with-decryption \
    --region ap-southeast-2 --query Parameter.Value --output text)"
  # 작은따옴표로 감싸야 Docker Compose가 값의 $와 #을 그대로 읽는다
  echo "$name='$value'" >> "$tmp"
done

mv "$tmp" "$output"
