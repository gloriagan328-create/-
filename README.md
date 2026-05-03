# 草原牧场

线上养羊系统，一个本地运行的养羊牧场小游戏。后端使用 FastAPI + SQLite，前端是单页 HTML/CSS/JavaScript。

## 项目结构

```text
D:\game ai
├─ backend
│  ├─ main.py              # FastAPI API 和页面入口
│  ├─ database.py          # SQLite 初始化和连接
│  ├─ models.py            # 请求/响应模型
│  ├─ sheep_code.py        # 羊码、等级、价格逻辑
│  └─ ranch.db             # 本地数据库，不提交到 GitHub
└─ frontend
   ├─ index.html           # 游戏前端
   ├─ grass.PNG            # 草地背景
   └─ unnamed.png          # 羊精灵图
```

## 本地启动

如果 `8000` 已经被其他项目占用，推荐使用 `8001`：

```powershell
cd "D:\game ai\backend"
python -m uvicorn main:app --host 127.0.0.1 --port 8001
```

打开：

```text
http://127.0.0.1:8001/
```

如果想使用 `8000`，请先确认没有其他服务占用该端口。

## 安全测试脚本

这些脚本只做 smoke test，不会修改真实的 `ranch.db`：

```powershell
cd "D:\game ai\backend"
python test_code.py
python test_buy.py
python test_fix.py
```

## 已知后续优化

- 将 `main.py` 拆成 auth、sheep、market、stud、decorations 等路由模块。
- 将 `frontend/index.html` 拆分为独立 CSS 和 JS 文件。
- 密码哈希从 SHA-256 升级为 bcrypt 或 argon2。
- 市场增加搜索、排序、分页。
- 将价格、成长时间、税率、牧场容量等改为配置项。
