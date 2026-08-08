#!/usr/bin/env bash
# 在已 docker compose up 的目录执行：初始化表结构
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

if [[ ! -f .env ]]; then
  echo "缺少 .env，请先: cp .env.example .env 并修改密码"
  exit 1
fi

# shellcheck disable=SC1091
set -a
source .env
set +a

SQL_FILE="${SCRIPT_DIR}/init/01_schema.sql"
CONTAINER="${POSTGRES_CONTAINER:-risk-postgres}"

if ! docker compose ps --status running | grep -q postgres; then
  echo "postgres 未运行，先执行: docker compose up -d"
  exit 1
fi

echo ">> 执行 ${SQL_FILE} ..."
docker compose exec -T postgres \
  psql -U "${POSTGRES_USER:-risk}" -d "${POSTGRES_DB:-risk_control}" \
  -v ON_ERROR_STOP=1 \
  < "$SQL_FILE"

echo ">> 当前表："
docker compose exec -T postgres \
  psql -U "${POSTGRES_USER:-risk}" -d "${POSTGRES_DB:-risk_control}" \
  -c '\dt'

echo ">> 初始化完成"
