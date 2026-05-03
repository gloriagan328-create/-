# 草原牧场 - 项目笔记

## 项目结构

```
D:\game ai\
  backend/
    main.py          -- FastAPI 后端服务器
    database.py      -- SQLite 数据库初始化和连接
    models.py        -- Pydantic 请求/响应模型
    sheep_code.py    -- 羊码生成、等级遗传、价格计算
    ranch.db         -- SQLite 数据库文件（自动生成）
  frontend/
    index.html       -- 单页应用（HTML + CSS + JS 全部在一起）
    grass.PNG        -- 草坪背景图
    unnamed.png      -- 羊精灵图（4096x2236, 16列x12行=192帧）
  CLAUDE.md          -- 本文件
```

## 启动方式

```bash
cd D:\game ai\backend
C:\Users\34746\AppData\Local\Programs\Python\Python312\Scripts\uvicorn main:app --port 8000
```
访问 http://127.0.0.1:8000

## 数据库

- 路径：`D:\game ai\backend\ranch.db`
- 每次启动时 `init_db()` 自动建表/升级

### 主要表结构

**players**：`id, name, password_hash, coins, created_at`

**sheep**：`id, code, player_id, breed, gender, grade, name, age, is_pregnant, born_at, father_code, mother_code, sprite_idx, mood, mood_updated_at`

**breed_tasks**：`id, player_id, father_id, mother_id, finish_at, done`

**decorations**：`id, player_id, type, pos_x, pos_y, placed_at`

**auth_tokens**：`token, player_id, expires_at`

**market_listings**：`id, sheep_id, seller_id, price, listed_at, status`

**breeding_services**：`id, stud_id, stud_code, owner_id, fee, is_active, created_at`

**meta**：`key, value`（存储羊码计数器 `sheep_counter`）

## API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | 返回 index.html |
| POST | `/auth/register` | 注册（自动登录） |
| POST | `/auth/login` | 登录 |
| POST | `/auth/logout` | 登出 |
| GET | `/me` | 获取当前登录玩家信息 |
| GET | `/player/{name}` | 获取玩家信息 |
| GET | `/sheep/{player_name}` | 获取玩家所有羊 |
| GET | `/sheep/detail/{code}` | 获取单只羊完整信息（含血统、子女、近亲系数） |
| POST | `/buy` | 购买羊（需登录） |
| POST | `/breed` | 开始繁殖（需登录） |
| POST | `/breed/collect/{name}` | 领取小羊（需登录） |
| POST | `/sell` | 出售羊给系统（需登录） |
| POST | `/mood/update` | 批量更新羊的心情 |
| GET | `/mood/{name}` | 获取所有羊的心情 |
| POST | `/decorations/buy` | 购买装饰设施 |
| GET | `/decorations/{name}` | 获取玩家装饰 |
| POST | `/market/list` | 挂牌出售（需登录） |
| GET | `/market` | 获取市场所有挂牌 |
| GET | `/market/my` | 获取我的挂牌 |
| POST | `/market/buy` | 购买挂牌的羊（需登录，含8%交易税） |
| POST | `/market/cancel` | 取消挂牌（需登录） |
| POST | `/stud/register` | 注册种公服务（需登录） |
| GET | `/stud` | 获取所有活跃种公 |
| POST | `/stud/breed` | 使用种公配种（需登录） |
| POST | `/stud/unregister` | 关闭种公服务（需登录） |

## 精灵图规格

- 文件：`D:\game ai\frontend\unnamed.png`
- 尺寸：4096 x 2236 像素
- 布局：16 列 x 12 行 = 192 帧
- 每帧：256 x 186 像素（最后一行高 190）
- sprite 坐标数组：
  ```javascript
  SPRITE_XS = [0,256,512,768,1024,1280,1536,1792,2048,2304,2560,2816,3072,3328,3584,3840]
  SPRITE_YS = [0,186,372,558,744,930,1116,1302,1488,1674,1860,2046]
  SPRITE_WS = [256,256,256,256,256,256,256,256,256,256,256,256,256,256,256,256]
  SPRITE_HS = [186,186,186,186,186,186,186,186,186,186,186,190]
  ```
- scale = 0.33，每帧 84x61px
- clip-path: inset(4px 0 0 0) 消除顶部透明空白
- 内容实际 y=13~185（172px），at 0.33x 显示完整

## 重要修复记录

### 1. 精灵图坐标错误（已修复）
- **问题**：原 JS 坐标从 x=11 开始，每帧宽 254（实际是 256），导致只有 idx=4/6 能凑合显示
- **修复**：根据实际图片尺寸重新计算所有坐标

### 2. 羊码计数器重置导致重复（已修复）
- **问题**：`_counter` 存在内存中，服务器重启后从 1 开始，导致羊码重复
- **修复**：用 `meta` 表持久化计数器，`_next_id()` 使用 `BEGIN IMMEDIATE` 事务原子递增

### 3. sprite_idx 未持久化（已修复）
- **问题**：旧羊 `sprite_idx=null`，刷新页面后无法恢复外观
- **修复**：后端 `get_sheep` 自动为 NULL 的羊生成并持久化随机 sprite_idx

### 4. DOM 中 spriteDiv 重复 appendChild（已修复）
- **问题**：`appendChild` 移动已存在节点而非复制，导致羊"分成两半"
- **修复**：移除重复的 `el.appendChild(spriteDiv)`

### 5. JS 语法错误 `const label` 重复定义（已修复）
- **问题**：`renderSheepOnRanch` 中 `const label` 声明了两次，JS 解析失败
- **修复**：删除重复的声明

### 6. 精灵图帧裁切偏下导致羊脚被截（已修复）
- **问题**：scale=0.35 时，185*0.35=64.75 > 65px 容器，底部被截；亚像素偏移导致顶部漏边
- **修复**：scale=0.33 + `clip-path: inset(4px 0 0 0)` + 尺寸取整

## 已实现功能

### 认证系统
- 用户名+密码注册/登录
- JWT token（64字符hex，7天有效期）
- 所有写操作需登录
- token 存 localStorage，自动登录

### 心情系统
- 羊有心情状态：`happy` ❤️ `thirsty` 💧 `hungry` 🌿 `tired` 💤
- 每 20 秒前端自动轮询更新心情
- 心情在羊头顶以浮动动画显示
- 有饮水槽 120px 范围内 → 心情强制 happy
- 无饮水槽 → 60% happy / 25% thirsty / 10% hungry / 5% tired

### 饮水槽系统
- 商店可购买饮水槽（60金币）
- 随机放置在牧场范围内
- 饮水槽用 🚿 图标显示，轻微摇晃动画
- 可叠加多个，覆盖更大范围

### 交易市场
- 玩家可将自己成年羊挂牌出售（设定价格）
- 所有玩家可见市场列表
- 购买时扣款+转羊+下架原子完成（含8%交易税）
- 可随时取消挂牌
- 查看自己所有挂牌及总估值

### 种公服务
- 成年公羊可注册为种公（设定配种费）
- 其他玩家付费使用（母羊+种公→繁殖）
- 配种费实时转入种公主人账户
- 可随时关闭服务

### 羊信息面板（详尽版）
- 基本信息：羊码/品种/性别/等级/状态/心情/年龄/市场价/近亲系数/子女数
- 血统：父母信息（若已被卖显示"已出售"）
- 子女列表：显示品种/羊码/等级/性别，最多5只
- 种公状态：公羊显示当前服务状态，可一键注册/关闭
- 异步加载：先显示缓存数据，再拉取完整详情

### 近亲繁殖系数
- 后端 `_calc_inbreeding()` 计算
- 追溯2代内共同祖先，每有一个+6.25%
- 面板红色警告 >12.5%，橙色 >0%

### 羔羊成长系统
- 数据库 `sheep.grown_at` 字段记录长大时间
- `GROW_TIME_SECONDS = 60`（可调整）
- 获取羊时自动检查：`grown_at <= now` → `age = 'adult'`
- API 返回 `growth_progress` (0-100) 和 `growth_remaining` (秒)
- 前端羔羊头顶显示进度条，每秒更新

## 规划中功能

## 更新日志

### 2026-04-03

**项目部署**
- 生成了 `backend/requirements.txt`，方便服务器部署
- 项目可整体压缩上传，服务器上 `pip install -r requirements.txt` 即可

**多人游戏讨论**
- 讨论了增加多人游戏性的方向：好友/拜访系统、排行榜、牧场评比、跨服交易市场、多人任务/事件、聊天系统、公会/联盟等
- 讨论了蒙古包+家具装饰系统方案（待实现）

**羊行走动画**
- 当前状态：羊只有静态单帧图片，moveSheep() 只移动位置，无帧动画
- 精灵图 192 帧是不同品种的羊，不是同一动作的动画帧
- 确定了最佳方案：上下弹跳 + 方向翻转(scaleX) + 轻微摇摆 + 落地伸缩感
- 方案待实现：每个 sheepPos 加随机 phase 偏移让弹跳错开

**规划中功能**

- [x] 羔羊成长可见化（倒计时条，age 从 lamb → adult）P0+P1 完成
- [ ] 羊行走动画（弹跳+方向翻转+摇摆）
- [ ] 蒙古包+家具装饰系统
- [ ] 好友/拜访系统
- [ ] 排行榜
- [ ] 数据库索引（sheep.code / market_listings.sheep_id / breed_tasks.player_id）
- [ ] Token 过期自动清理
- [ ] 每日登录奖励
- [ ] 随机事件（狼群袭击等）
- [ ] 等级可视化（A1羊金色光晕）
- [ ] 成就系统
- [ ] 牧场容量升级（金币扩建）
- [ ] 市场搜索/排序/分页
- [ ] 心情影响繁殖成功率/售价
- [ ] 交易流水日志
