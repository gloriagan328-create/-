# 草原牧场

草原牧场是一个本地运行的线上养羊经营小游戏。玩家可以注册账号、购买羊、繁殖后代、经营牧场、参与市场交易，并通过种公服务和排行榜形成轻量多人互动。

## 项目亮点

- 账号注册、登录、自动 token 鉴权
- 羊只购买、出售、繁殖、成长和血统记录
- 羊码生成、等级继承、近亲系数计算
- 心情系统和饮水槽装饰
- 玩家市场挂牌、购买、取消挂牌和交易税
- 种公服务注册、付费配种和关闭服务
- 排行榜和羊只详情面板
- 单页前端，无需复杂构建流程即可本地运行

## 技术栈

| 层级 | 技术 |
| --- | --- |
| 后端 | FastAPI, Pydantic, SQLite |
| 前端 | HTML, CSS, JavaScript |
| 资源 | PNG 草地背景和羊精灵图 |
| 本地服务 | Uvicorn |

## 项目结构

```text
D:\game ai
├─ backend
│  ├─ main.py              # FastAPI API 和页面入口
│  ├─ database.py          # SQLite 初始化、连接、索引
│  ├─ models.py            # 请求/响应模型
│  ├─ sheep_code.py        # 羊码、等级、价格逻辑
│  ├─ requirements.txt     # Python 依赖
│  └─ ranch.db             # 本地数据库，不提交到 GitHub
├─ frontend
│  ├─ index.html           # 游戏前端
│  ├─ grass.PNG            # 草地背景
│  └─ unnamed.png          # 羊精灵图
├─ README.md
└─ .gitignore
```

## 本地启动

推荐使用 Python 3.12。

```powershell
cd "D:\game ai\backend"
python -m pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8001
```

打开浏览器访问：

```text
http://127.0.0.1:8001/
```

如果想使用 `8000`，请先确认该端口没有被其他项目占用。

## 测试

这些 smoke test 使用临时数据或内存数据库，不会修改真实的 `backend/ranch.db`。

```powershell
cd "D:\game ai\backend"
python -m py_compile main.py database.py models.py sheep_code.py test_code.py test_buy.py test_fix.py
python test_code.py
python test_buy.py
python test_fix.py
```

## 主要 API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `POST` | `/auth/register` | 注册并自动登录 |
| `POST` | `/auth/login` | 登录 |
| `GET` | `/me` | 获取当前玩家 |
| `GET` | `/sheep/{player_name}` | 获取玩家羊群 |
| `GET` | `/sheep/detail/{code}` | 获取羊只详情、血统和后代 |
| `POST` | `/buy` | 购买羊 |
| `POST` | `/breed` | 开始繁殖 |
| `POST` | `/breed/collect/{player_name}` | 领取小羊 |
| `POST` | `/sell` | 卖给系统 |
| `GET` | `/market` | 查看市场 |
| `POST` | `/market/list` | 挂牌出售 |
| `POST` | `/market/buy` | 从市场购买 |
| `POST` | `/market/cancel` | 取消挂牌 |
| `GET` | `/stud` | 查看种公服务 |
| `POST` | `/stud/register` | 注册种公 |
| `POST` | `/stud/breed` | 使用种公配种 |
| `POST` | `/stud/unregister` | 关闭种公服务 |
| `GET` | `/leaderboard` | 排行榜 |

## 数据和安全说明

- `backend/ranch.db` 是本地运行数据，包含玩家、token 和游戏状态，已通过 `.gitignore` 排除。
- `.venv`、`node_modules`、日志和缓存文件不会上传到 GitHub。
- 当前密码哈希仍是基础实现，正式部署前建议升级为 bcrypt 或 argon2。
- 当前 CORS 策略适合本地开发，正式部署前建议限制允许的域名。

## 后续路线图

- 牧场容量升级和设施升级
- 羊毛/羊奶产出系统
- 喂草、喂水、健康和护理系统
- 市场搜索、排序、筛选、分页
- 更多品种、稀有突变和图鉴收集
- 好友拜访、点赞和牧场展示
- 成就、每日任务和随机事件
- 将 `main.py` 拆分为多个路由模块
- 将 `frontend/index.html` 拆分为独立 CSS 和 JS 文件

## GitHub 仓库设置建议

建议在 GitHub 仓库右侧 About 区域填写：

- Description: `FastAPI + SQLite 的线上养羊经营小游戏`
- Topics: `fastapi`, `sqlite`, `javascript`, `game`, `ranch`, `simulation-game`

