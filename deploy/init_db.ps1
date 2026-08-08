# 在 deploy 目录执行：对正在运行的 postgres 容器灌入 01_schema.sql
# 前置：docker compose up -d 且本机已安装 Docker（或已把端口映射到本机）

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".env")) {
    Write-Error "缺少 .env，请先复制 .env.example 为 .env 并修改密码"
}

$sqlFile = Join-Path $PSScriptRoot "init\01_schema.sql"
if (-not (Test-Path $sqlFile)) {
    Write-Error "找不到 $sqlFile"
}

$running = docker compose ps --status running 2>$null
if ($running -notmatch "postgres") {
    Write-Error "postgres 未运行，请先: docker compose up -d"
}

Write-Host ">> 执行 $sqlFile ..."
Get-Content -Raw $sqlFile | docker compose exec -T postgres `
    psql -U risk -d risk_control -v ON_ERROR_STOP=1

Write-Host ">> 当前表："
docker compose exec -T postgres psql -U risk -d risk_control -c '\dt'
Write-Host ">> 初始化完成"
