# 电商风险控制系统

面向电商场景的风险识别与人工复核平台：红黑线代码硬否决 → 灰区大模型审议 → 案件人工审核。  
提供中文管理台与 JSON API，数据库使用 PostgreSQL。

## 功能概览

| 模块 | 说明 |
|------|------|
| 风险检查 | 支持下单 / 支付 / 售后 / 物流投诉四类事件，按 `source_id` 幂等 |
| 特征计算 | 用户 / 订单 / 地址共 27 个特征 |
| 规则引擎 | 红线 / 黑线 / 灰区；条件支持比较、`and` / `or` / `in` |
| 决策链路 | 红黑线命中直接拒绝；灰区必调 LLM（失败则降级人工复核） |
| 案件审核 | 仅审核员可提交结论；管理员只读 |
| 黑名单 | 用户编号、地址关键词、IP 实时生效 |
| 画像 / 看板 | 用户回查、命中排行、近七日趋势 |
| 前端 | Jinja 中文管理台（`/ui`） |

## 技术栈

- Python 3.12 + FastAPI + SQLAlchemy + Jinja2  
- PostgreSQL 16（Docker Compose 部署）  
- 大模型：通义千问等 OpenAI 兼容接口（默认 `qwen-plus`）

## 目录结构

```text
app/                 # 应用代码（路由 / 服务 / 模板）
deploy/              # Postgres Compose 与建表脚本
docs/                # 设计与实现文档
scripts/e2e_demo.py  # 端到端验收脚本
seed_data.py         # 种子规则与演示黑名单
运行演示图/           # 界面截图
```

## 快速开始

### 1. 准备数据库

云服务器或本机用 Compose 启动 Postgres：

```bash
cd deploy
cp .env.example .env   # 填写 POSTGRES_PASSWORD
docker compose up -d
```

建表（本机连库执行）：

```powershell
# 根目录 .env 中配置 DATABASE_URL 后
python deploy\init_db.py
```

### 2. 配置环境变量

```powershell
copy .env.example .env
```

至少填写：

```env
DATABASE_URL=postgresql://risk:你的密码@主机:5432/risk_control
LLM_API_BASE=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_API_KEY=你的密钥
LLM_MODEL=qwen-plus
```

> `.env` 不要提交到 Git。未配置 LLM 时，灰区会降级为「人工复核」。

### 3. 安装依赖并启动

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt

python seed_data.py
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

- 管理台：http://127.0.0.1:8000/ui  
- 接口文档：http://127.0.0.1:8000/docs  
- 健康检查：http://127.0.0.1:8000/health  

### 4. 端到端验收（可选）

服务启动后：

```powershell
python scripts\e2e_demo.py
```

覆盖：健康检查、黑名单拒绝、干净放行、灰区 LLM、角色权限、IP 黑名单等。

## 演示建议

1. **管理员**：规则页确认存在红线 / 灰区规则（含 `or`、`in` 示例）。  
2. **风险检查**：用种子用户 `bad_user_001` → 应命中用户黑名单并建案。  
3. **正常用户** + 低风险表单 → 自动放行、不建案。  
4. **货到付款** 等灰区场景 → 走大模型审议。  
5. **审核员** 角色打开案件 → 提交通过 / 拒绝。  
6. **画像 / 看板** 回看数据；也可试地址关键词「虚假仓库」、IP `203.0.113.66`。

右上角可切换角色：管理员 / 审核员 / 查看人。写接口通过请求头 `X-Role` 校验。

## 主要 API

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/risk/check` | 风险检查 |
| GET/POST | `/api/risk/rules` | 规则查询 / 新建（写：管理员） |
| GET | `/api/risk/cases` | 案件列表 |
| POST | `/api/risk/cases/review` | 审核提交（仅审核员） |
| GET/POST | `/api/risk/blacklist` | 黑名单（写：管理员） |
| GET | `/api/risk/users/{user_id}/profile` | 用户画像 |
| GET | `/api/risk/dashboard` | 运营看板 |

## 文档

- [项目设计](docs/项目设计.md)  
- [项目实现](docs/项目实现.md)  

## 许可

仅供学习与课程 / 演示使用。
