import sys
import os
import random
import hashlib
import secrets
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.staticfiles import StaticFiles
from typing import Optional

from database import init_db, get_conn
from models import (
    RegisterRequest, LoginRequest, AuthResponse,
    BuyRequest, BreedRequest, SellRequest, CreatePlayerRequest,
    MoodUpdateRequest, BuyDecorRequest,
    ListSheepRequest, BuyFromMarketRequest, CancelListingRequest,
    RegisterStudRequest, UseStudRequest,
)
from sheep_code import (
    generate_code, random_grade, inherit_grade,
    calc_sell_price, BREEDS
)

app = FastAPI(title="草原牧场 API")
MAX_SHEEP = 10
SPRITE_TOTAL = 192
TOKEN_EXPIRE_HOURS = 24 * 7  # 7 天有效期
TAX_RATE = 0.08  # 交易税 8%
GROW_TIME_SECONDS = 60  # 羔羊成长时间（秒），测试用

frontend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'frontend')

if os.path.exists(frontend_dir):
    app.mount("/static", StaticFiles(directory=frontend_dir), name="static")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ──────────────────────────────────────────
#  工具函数
# ──────────────────────────────────────────

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def generate_token() -> str:
    return secrets.token_hex(32)


def get_current_player(authorization: str = Header(None)) -> dict:
    """从 Authorization: Bearer <token> 提取当前玩家。"""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="未登录，请先登录")
    token = authorization[7:]
    conn = get_conn()
    row = conn.execute(
        "SELECT p.* FROM auth_tokens t JOIN players p ON t.player_id = p.id "
        "WHERE t.token = ? AND t.expires_at > ?",
        (token, datetime.now().isoformat())
    ).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=401, detail="登录已过期，请重新登录")
    return dict(row)


def require_player_name(authorization: str = Header(None)) -> str:
    """兼容旧接口：如果没有 token，用 player_name 参数。"""
    if authorization and authorization.startswith("Bearer "):
        return get_current_player(authorization)["name"]
    return None  # 降级由具体接口处理


@app.on_event("startup")
def startup():
    init_db()


# ──────────────────────────────────────────
#  认证
# ──────────────────────────────────────────

@app.post("/auth/register", response_model=AuthResponse)
def register(req: RegisterRequest):
    """注册新玩家，初始 100 金币"""
    if len(req.name) < 2 or len(req.name) > 16:
        raise HTTPException(status_code=400, detail="名字长度 2-16 字符")
    if len(req.password) < 4:
        raise HTTPException(status_code=400, detail="密码至少 4 字符")
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO players (name, password_hash, coins) VALUES (?, ?, ?)",
            (req.name, hash_password(req.password), 100)
        )
        conn.commit()
    except Exception:
        conn.close()
        raise HTTPException(status_code=400, detail="玩家名已存在")
    # 自动登录
    player = conn.execute("SELECT * FROM players WHERE name = ?", (req.name,)).fetchone()
    token = generate_token()
    conn.execute(
        "INSERT INTO auth_tokens (token, player_id, expires_at) VALUES (?, ?, ?)",
        (token, player["id"], (datetime.now() + timedelta(hours=TOKEN_EXPIRE_HOURS)).isoformat())
    )
    conn.commit()
    conn.close()
    return AuthResponse(token=token, player_name=player["name"], coins=player["coins"])


@app.post("/auth/login", response_model=AuthResponse)
def login(req: LoginRequest):
    """登录"""
    conn = get_conn()
    player = conn.execute(
        "SELECT * FROM players WHERE name = ? AND password_hash = ?",
        (req.name, hash_password(req.password))
    ).fetchone()
    if not player:
        conn.close()
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    token = generate_token()
    conn.execute(
        "INSERT INTO auth_tokens (token, player_id, expires_at) VALUES (?, ?, ?)",
        (token, player["id"], (datetime.now() + timedelta(hours=TOKEN_EXPIRE_HOURS)).isoformat())
    )
    conn.commit()
    conn.close()
    return AuthResponse(token=token, player_name=player["name"], coins=player["coins"])


@app.post("/auth/logout")
def logout(authorization: str = Header(None)):
    """登出"""
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]
        conn = get_conn()
        conn.execute("DELETE FROM auth_tokens WHERE token = ?", (token,))
        conn.commit()
        conn.close()
    return {"ok": True}


# ──────────────────────────────────────────
#  玩家
# ──────────────────────────────────────────

@app.post("/player/create")
def create_player(req: CreatePlayerRequest, authorization: str = Header(None)):
    """老接口，保留兼容（无需登录）"""
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO players (name, coins) VALUES (?, ?)",
            (req.name, 100)
        )
        conn.commit()
        return {"ok": True, "message": f"欢迎来到草原，{req.name}！"}
    except Exception:
        raise HTTPException(status_code=400, detail="玩家名已存在")
    finally:
        conn.close()


@app.get("/player/{name}")
def get_player(name: str, authorization: str = Header(None)):
    """获取玩家信息"""
    conn = get_conn()
    player = conn.execute("SELECT * FROM players WHERE name = ?", (name,)).fetchone()
    conn.close()
    if not player:
        raise HTTPException(status_code=404, detail="玩家不存在")
    return {"name": player["name"], "coins": player["coins"]}


@app.get("/me")
def get_me(authorization: str = Header(None)):
    """获取当前登录玩家信息"""
    player = get_current_player(authorization)
    return {"name": player["name"], "coins": player["coins"], "created_at": player.get("created_at", "")}


# ──────────────────────────────────────────
#  羊详情
# ──────────────────────────────────────────

@app.get("/sheep/detail/{code}")
def get_sheep_detail(code: str, authorization: str = Header(None)):
    """获取某只羊的完整信息（含父母信息、子女列表）"""
    current = get_current_player(authorization)
    conn = get_conn()

    sheep = conn.execute("SELECT * FROM sheep WHERE code = ?", (code,)).fetchone()
    if not sheep:
        conn.close()
        raise HTTPException(status_code=404, detail="羊不存在")

    sd = dict(sheep)

    # 近亲系数
    sd['inbreeding'] = _calc_inbreeding(conn, sd.get('father_code'), sd.get('mother_code'))

    # 子女
    offspring = conn.execute(
        "SELECT code, breed, gender, grade, name, age FROM sheep WHERE father_code = ? OR mother_code = ?",
        (code, code)
    ).fetchall()
    sd['offspring'] = [dict(o) for o in offspring]
    sd['offspring_count'] = len(sd['offspring'])

    # 父母信息（如果能查到）
    father_detail = None
    mother_detail = None
    if sd.get('father_code'):
        fr = conn.execute(
            "SELECT code, breed, gender, grade, name FROM sheep WHERE code = ?",
            (sd['father_code'],)
        ).fetchone()
        if fr:
            father_detail = dict(fr)
    if sd.get('mother_code'):
        mr = conn.execute(
            "SELECT code, breed, gender, grade, name FROM sheep WHERE code = ?",
            (sd['mother_code'],)
        ).fetchone()
        if mr:
            mother_detail = dict(mr)
    sd['father_detail'] = father_detail
    sd['mother_detail'] = mother_detail

    # 出生来源（通过繁殖任务推断）
    breed_task = conn.execute(
        "SELECT id FROM breed_tasks WHERE father_id = ? OR mother_id = ? LIMIT 1",
        (sheep['id'], sheep['id'])
    ).fetchone()
    sd['source'] = 'breeding' if breed_task else 'shop'

    # 估算市场价
    sd['est_price'] = calc_sell_price(sd['breed'], sd['grade'])

    # 种公状态
    if sheep['gender'] == 'male' and sheep['age'] == 'adult':
        stud = conn.execute(
            "SELECT fee, is_active FROM breeding_services WHERE stud_id = ?",
            (sheep['id'],)
        ).fetchone()
        sd['stud'] = dict(stud) if stud else None
    else:
        sd['stud'] = None

    # 成长进度
    if sd['age'] == 'lamb' and sd.get('born_at') and sd.get('grown_at'):
        try:
            now_dt = datetime.now()
            born = datetime.fromisoformat(sd['born_at'])
            grown = datetime.fromisoformat(sd['grown_at'])
            elapsed = (now_dt - born).total_seconds()
            total = (grown - born).total_seconds()
            sd['growth_progress'] = min(100, max(0, int(elapsed / total * 100))) if total > 0 else 100
            sd['growth_remaining'] = max(0, int((grown - now_dt).total_seconds()))
        except (ValueError, TypeError):
            sd['growth_progress'] = 0
            sd['growth_remaining'] = GROW_TIME_SECONDS
    else:
        sd['growth_progress'] = 100
        sd['growth_remaining'] = 0

    conn.close()
    return sd


# ──────────────────────────────────────────
#  羊
# ──────────────────────────────────────────

@app.get("/sheep/{player_name}")
def get_sheep(player_name: str, authorization: str = Header(None)):
    """获取某个玩家所有羊（带扩展信息）"""
    conn = get_conn()
    player = conn.execute("SELECT * FROM players WHERE name = ?", (player_name,)).fetchone()
    if not player:
        conn.close()
        raise HTTPException(status_code=404, detail="玩家不存在")

    null_sheep = conn.execute(
        "SELECT id FROM sheep WHERE player_id = ? AND (sprite_idx IS NULL OR sprite_idx < 0 OR sprite_idx >= ?)",
        (player["id"], SPRITE_TOTAL)
    ).fetchall()
    for s in null_sheep:
        conn.execute(
            "UPDATE sheep SET sprite_idx = ? WHERE id = ?",
            (random.randint(0, SPRITE_TOTAL - 1), s["id"])
        )
    if null_sheep:
        conn.commit()

    # 自动成长：羔羊检查
    now = datetime.now().isoformat()
    grown_lambs = conn.execute(
        "SELECT id, code FROM sheep WHERE player_id = ? AND age = 'lamb' AND grown_at IS NOT NULL AND grown_at <= ?",
        (player["id"], now)
    ).fetchall()
    for gl in grown_lambs:
        conn.execute("UPDATE sheep SET age = 'adult', name = ? WHERE id = ?",
                     ("成年羊", gl["id"]))
    if grown_lambs:
        conn.commit()

    sheep = conn.execute("SELECT * FROM sheep WHERE player_id = ?", (player["id"],)).fetchall()
    task = conn.execute(
        "SELECT * FROM breed_tasks WHERE player_id = ? AND done = 0",
        (player["id"],)
    ).fetchone()

    # 预计算每只羊的近亲系数和子女数量
    sheep_list = []
    now_dt = datetime.now()
    for s in sheep:
        sd = dict(s)
        # 近亲系数：通过共同祖先计算（简化版）
        sd['inbreeding'] = _calc_inbreeding(conn, sd['father_code'], sd['mother_code'])
        # 子女数量
        offspring = conn.execute(
            "SELECT COUNT(*) as c FROM sheep WHERE father_code = ? OR mother_code = ?",
            (sd['code'], sd['code'])
        ).fetchone()['c']
        sd['offspring_count'] = offspring
        # 成长进度
        if sd['age'] == 'lamb' and sd.get('born_at') and sd.get('grown_at'):
            try:
                born = datetime.fromisoformat(sd['born_at'])
                grown = datetime.fromisoformat(sd['grown_at'])
                elapsed = (now_dt - born).total_seconds()
                total = (grown - born).total_seconds()
                sd['growth_progress'] = min(100, max(0, int(elapsed / total * 100))) if total > 0 else 100
                sd['growth_remaining'] = max(0, int((grown - now_dt).total_seconds()))
            except (ValueError, TypeError):
                sd['growth_progress'] = 0
                sd['growth_remaining'] = GROW_TIME_SECONDS
        else:
            sd['growth_progress'] = 100
            sd['growth_remaining'] = 0
        sheep_list.append(sd)

    conn.close()
    return {
        "player": player_name,
        "coins": player["coins"],
        "sheep": sheep_list,
        "breed_finish_at": task["finish_at"] if task else None
    }


def _calc_inbreeding(conn, father_code: str, mother_code: str) -> float:
    """简化近亲系数计算：检查父母是否有共同祖先（往上追溯2代）"""
    if not father_code or not mother_code:
        return 0.0
    # 获取父亲的祖先集合（2代内）
    father_ancestors = set()
    def add_ancestors(code, gen):
        if not code or gen >= 2:
            return
        father_ancestors.add(code)
        row = conn.execute(
            "SELECT father_code, mother_code FROM sheep WHERE code = ?", (code,)
        ).fetchone()
        if row:
            add_ancestors(row['father_code'], gen+1)
            add_ancestors(row['mother_code'], gen+1)
    add_ancestors(father_code, 0)
    # 检查母亲是否在父亲祖先中
    mother_ancestors = set()
    def add_mother_ancestors(code, gen):
        if not code or gen >= 2:
            return
        mother_ancestors.add(code)
        row = conn.execute(
            "SELECT father_code, mother_code FROM sheep WHERE code = ?", (code,)
        ).fetchone()
        if row:
            add_mother_ancestors(row['father_code'], gen+1)
            add_mother_ancestors(row['mother_code'], gen+1)
    add_mother_ancestors(mother_code, 0)
    overlap = father_ancestors & mother_ancestors
    if not overlap:
        return 0.0
    # 有共同祖先，近亲系数简化为共同祖先数量 × 0.0625（1/16）
    # Wright's coefficient simplified: 每增加一个共同祖先 +6.25%
    return round(len(overlap) * 6.25, 2)


@app.post("/buy")
def buy_sheep(req: BuyRequest, authorization: str = Header(None)):
    """购买一只羊（商店原价购买，系统出售）"""
    current = get_current_player(authorization)
    if req.player_name != current["name"]:
        raise HTTPException(status_code=403, detail="不能为他人购买羊")

    if req.breed not in BREEDS:
        raise HTTPException(status_code=400, detail="品种不存在")
    if req.gender not in ('male', 'female'):
        raise HTTPException(status_code=400, detail="性别错误")

    price = BREEDS[req.breed]['base_price']
    conn = get_conn()

    player = conn.execute("SELECT * FROM players WHERE name = ?", (req.player_name,)).fetchone()
    if not player:
        conn.close()
        raise HTTPException(status_code=404, detail="玩家不存在")
    if player["coins"] < price:
        conn.close()
        raise HTTPException(status_code=400, detail="金币不足")

    sheep_count = conn.execute(
        "SELECT COUNT(*) as c FROM sheep WHERE player_id = ?", (player["id"],)
    ).fetchone()["c"]
    if sheep_count >= MAX_SHEEP:
        conn.close()
        raise HTTPException(status_code=400, detail="牧场已满，无法购买更多羊")

    # 检查该羊是否已在市场上架
    listed = conn.execute(
        "SELECT id FROM market_listings WHERE sheep_id IN (SELECT id FROM sheep WHERE code = ?)",
        (req.sheep_code,) if 'sheep_code' in req.__dict__ else ("",)
    ).fetchone()

    grade = random_grade()
    code = generate_code(req.gender, req.breed, grade)
    sheep_name = "公羊" if req.gender == "male" else "母羊"
    sprite_idx = random.randint(0, SPRITE_TOTAL - 1)

    conn.execute("UPDATE players SET coins = coins - ? WHERE name = ?", (price, req.player_name))
    conn.execute(
        '''INSERT INTO sheep
           (code, player_id, breed, gender, grade, name, age, born_at, sprite_idx, mood, mood_updated_at)
           VALUES (?, ?, ?, ?, ?, ?, 'adult', ?, ?, 'happy', ?)''',
        (code, player["id"], req.breed, req.gender, grade,
         sheep_name, datetime.now().isoformat(), sprite_idx, datetime.now().isoformat())
    )
    conn.commit()
    remaining = conn.execute("SELECT coins FROM players WHERE name = ?", (req.player_name,)).fetchone()["coins"]
    conn.close()

    return {
        "ok": True, "code": code, "grade": grade, "sprite_idx": sprite_idx,
        "message": f"购入 {BREEDS[req.breed]['name']}！羊码: {code}",
        "coins_left": remaining
    }


@app.post("/breed")
def start_breed(req: BreedRequest, authorization: str = Header(None)):
    """开始繁殖，30秒后可领取小羊"""
    current = get_current_player(authorization)
    if req.player_name != current["name"]:
        raise HTTPException(status_code=403, detail="不能为他人繁殖")

    conn = get_conn()
    player = conn.execute("SELECT * FROM players WHERE name = ?", (req.player_name,)).fetchone()
    if not player:
        raise HTTPException(status_code=404, detail="玩家不存在")

    father = conn.execute(
        "SELECT * FROM sheep WHERE code = ? AND player_id = ?", (req.father_code, player["id"])
    ).fetchone()
    mother = conn.execute(
        "SELECT * FROM sheep WHERE code = ? AND player_id = ?", (req.mother_code, player["id"])
    ).fetchone()

    if not father or not mother:
        raise HTTPException(status_code=404, detail="找不到羊")
    if father["gender"] != "male":
        raise HTTPException(status_code=400, detail="父方必须是公羊")
    if mother["gender"] != "female":
        raise HTTPException(status_code=400, detail="母方必须是母羊")
    if mother["is_pregnant"]:
        raise HTTPException(status_code=400, detail="母羊已经怀孕中")

    # 检查母羊是否在市场上架
    on_market = conn.execute(
        "SELECT id FROM market_listings WHERE sheep_id = ? AND status = 'active'",
        (mother["id"],)
    ).fetchone()
    if on_market:
        conn.close()
        raise HTTPException(status_code=400, detail="母羊正在市场上架中，不能繁殖")

    finish_at = (datetime.now() + timedelta(seconds=30)).isoformat()
    conn.execute("UPDATE sheep SET is_pregnant = 1 WHERE code = ?", (req.mother_code,))
    conn.execute(
        "INSERT INTO breed_tasks (player_id, father_id, mother_id, finish_at) VALUES (?, ?, ?, ?)",
        (player["id"], father["id"], mother["id"], finish_at)
    )
    conn.commit()
    conn.close()
    return {"ok": True, "finish_at": finish_at, "message": "繁殖开始！30秒后领取小羊"}


@app.post("/breed/collect/{player_name}")
def collect_lamb(player_name: str, authorization: str = Header(None)):
    """领取已完成繁殖的小羊"""
    current = get_current_player(authorization)
    if player_name != current["name"]:
        raise HTTPException(status_code=403, detail="不能代领他人小羊")

    conn = get_conn()
    player = conn.execute("SELECT * FROM players WHERE name = ?", (player_name,)).fetchone()
    if not player:
        conn.close()
        raise HTTPException(status_code=404, detail="玩家不存在")

    now = datetime.now().isoformat()
    task = conn.execute(
        "SELECT * FROM breed_tasks WHERE player_id = ? AND done = 0 AND finish_at <= ?",
        (player["id"], now)
    ).fetchone()
    if not task:
        return {"ok": False, "message": "还没有完成的繁殖任务"}

    father = conn.execute("SELECT * FROM sheep WHERE id = ?", (task["father_id"],)).fetchone()
    mother = conn.execute("SELECT * FROM sheep WHERE id = ?", (task["mother_id"],)).fetchone()
    if not father or not mother:
        conn.execute("UPDATE breed_tasks SET done=1 WHERE id=?", (task["id"],))
        conn.execute("UPDATE sheep SET is_pregnant=0 WHERE id=?", (task["mother_id"],))
        conn.commit()
        conn.close()
        return {"ok": False, "message": "父母羊数据丢失"}

    grade = inherit_grade(father["grade"], mother["grade"])
    gender = random.choice(["male", "female"])
    breed = random.choice([father["breed"], mother["breed"]])
    code = generate_code(gender, breed, grade)
    lamb_name = "小公羔" if gender == "male" else "小母羔"
    sprite_idx = random.randint(0, SPRITE_TOTAL - 1)
    born_at = datetime.now().isoformat()
    grown_at = (datetime.now() + timedelta(seconds=GROW_TIME_SECONDS)).isoformat()

    conn.execute(
        '''INSERT INTO sheep
           (code, player_id, breed, gender, grade, name, age, father_code, mother_code, born_at, grown_at, sprite_idx, mood, mood_updated_at)
           VALUES (?, ?, ?, ?, ?, ?, 'lamb', ?, ?, ?, ?, ?, 'happy', ?)''',
        (code, player["id"], breed, gender, grade, lamb_name,
         father["code"], mother["code"], born_at, grown_at, sprite_idx, datetime.now().isoformat())
    )
    conn.execute("UPDATE sheep SET is_pregnant = 0 WHERE id = ?", (mother["id"],))
    conn.execute("UPDATE breed_tasks SET done = 1 WHERE id = ?", (task["id"],))
    conn.commit()
    conn.close()
    return {"ok": True, "lamb_code": code, "grade": grade, "gender": gender, "sprite_idx": sprite_idx,
            "message": f"小羔羊诞生！羊码: {code}，等级: {grade}"}


@app.post("/sell")
def sell_sheep(req: SellRequest, authorization: str = Header(None)):
    """出售一只成年羊给系统（按市场价的 80% 回收）"""
    current = get_current_player(authorization)
    if req.player_name != current["name"]:
        raise HTTPException(status_code=403, detail="不能代售他人羊")

    conn = get_conn()
    player = conn.execute("SELECT * FROM players WHERE name = ?", (req.player_name,)).fetchone()
    if not player:
        conn.close()
        raise HTTPException(status_code=404, detail="玩家不存在")

    sheep = conn.execute(
        "SELECT * FROM sheep WHERE code = ? AND player_id = ?", (req.sheep_code, player["id"])
    ).fetchone()
    if not sheep:
        conn.close()
        raise HTTPException(status_code=404, detail="找不到该羊")
    if sheep["age"] == "lamb":
        conn.close()
        raise HTTPException(status_code=400, detail="羔羊还没长大，不能出售")
    if sheep["is_pregnant"]:
        conn.close()
        raise HTTPException(status_code=400, detail="母羊怀孕中，不能出售")

    on_market = conn.execute(
        "SELECT id FROM market_listings WHERE sheep_id = ? AND status = 'active'",
        (sheep["id"],)
    ).fetchone()
    if on_market:
        conn.close()
        raise HTTPException(status_code=400, detail="该羊正在市场上架中，请先取消挂牌")

    price = int(calc_sell_price(sheep["breed"], sheep["grade"]) * 0.8)
    conn.execute("DELETE FROM sheep WHERE code = ?", (req.sheep_code,))
    conn.execute("UPDATE players SET coins = coins + ? WHERE name = ?", (price, req.player_name))
    conn.commit()
    remaining = conn.execute("SELECT coins FROM players WHERE name = ?", (req.player_name,)).fetchone()["coins"]
    conn.close()
    return {"ok": True, "price": price, "coins_left": remaining, "message": f"出售成功！获得 {price} 金币"}


# ──────────────────────────────────────────
#  市场
# ──────────────────────────────────────────

@app.post("/market/list")
def list_sheep(req: ListSheepRequest, authorization: str = Header(None)):
    """将自己的一只羊上架市场"""
    current = get_current_player(authorization)
    if req.price < 1:
        raise HTTPException(status_code=400, detail="价格必须大于 0")

    conn = get_conn()
    player = conn.execute("SELECT * FROM players WHERE name = ?", (current["name"],)).fetchone()
    sheep = conn.execute(
        "SELECT * FROM sheep WHERE code = ? AND player_id = ?",
        (req.sheep_code, player["id"])
    ).fetchone()
    if not sheep:
        conn.close()
        raise HTTPException(status_code=404, detail="找不到该羊或不属于你")
    if sheep["age"] == "lamb":
        conn.close()
        raise HTTPException(status_code=400, detail="羔羊不能上架")
    if sheep["is_pregnant"]:
        conn.close()
        raise HTTPException(status_code=400, detail="怀孕中的羊不能上架")

    already = conn.execute(
        "SELECT id FROM market_listings WHERE sheep_id = ? AND status = 'active'",
        (sheep["id"],)
    ).fetchone()
    if already:
        conn.close()
        raise HTTPException(status_code=400, detail="该羊已经在市场上架")

    listing_id = conn.execute(
        "INSERT INTO market_listings (sheep_id, seller_id, price, status) VALUES (?, ?, ?, 'active')",
        (sheep["id"], player["id"], req.price)
    ).lastrowid
    conn.commit()
    conn.close()
    return {"ok": True, "listing_id": listing_id, "message": f"挂牌成功，定价 {req.price} 金币"}


@app.get("/market")
def get_market(authorization: str = Header(None)):
    """获取所有活跃挂牌（排除自己的）"""
    current = None
    if authorization and authorization.startswith("Bearer "):
        try:
            current = get_current_player(authorization)
        except HTTPException:
            pass

    conn = get_conn()
    if current:
        listings = conn.execute(
            """SELECT m.id, m.price, m.listed_at,
                      s.code, s.breed, s.gender, s.grade, s.name, s.age,
                      s.sprite_idx, s.mood, s.father_code, s.mother_code,
                      p.name as seller_name
               FROM market_listings m
               JOIN sheep s ON m.sheep_id = s.id
               JOIN players p ON m.seller_id = p.id
               WHERE m.status = 'active' AND m.seller_id != ?
               ORDER BY m.listed_at DESC""",
            (current["id"],)
        ).fetchall()
    else:
        listings = conn.execute(
            """SELECT m.id, m.price, m.listed_at,
                      s.code, s.breed, s.gender, s.grade, s.name, s.age,
                      s.sprite_idx, s.mood, s.father_code, s.mother_code,
                      p.name as seller_name
               FROM market_listings m
               JOIN sheep s ON m.sheep_id = s.id
               JOIN players p ON m.seller_id = p.id
               WHERE m.status = 'active'
               ORDER BY m.listed_at DESC"""
        ).fetchall()
    conn.close()
    return [dict(r) for r in listings]


@app.post("/market/buy")
def buy_from_market(req: BuyFromMarketRequest, authorization: str = Header(None)):
    """从市场购买一只羊（原子事务：扣款+转羊+下架）"""
    current = get_current_player(authorization)
    conn = get_conn()

    # 检查挂牌是否有效
    listing = conn.execute(
        "SELECT m.*, s.code, s.breed, s.gender, s.grade, s.name, s.age, s.player_id as owner_id "
        "FROM market_listings m JOIN sheep s ON m.sheep_id = s.id "
        "WHERE m.id = ? AND m.status = 'active'",
        (req.listing_id,)
    ).fetchone()
    if not listing:
        conn.close()
        raise HTTPException(status_code=404, detail="挂牌不存在或已下架")
    if listing["owner_id"] == current["id"]:
        conn.close()
        raise HTTPException(status_code=400, detail="不能购买自己的羊")

    buyer = conn.execute("SELECT * FROM players WHERE name = ?", (current["name"],)).fetchone()
    price = listing["price"]

    if buyer["coins"] < price:
        conn.close()
        raise HTTPException(status_code=400, detail="金币不足")

    # 检查买家牧场容量
    sheep_count = conn.execute(
        "SELECT COUNT(*) as c FROM sheep WHERE player_id = ?", (buyer["id"],)
    ).fetchone()["c"]
    if sheep_count >= MAX_SHEEP:
        conn.close()
        raise HTTPException(status_code=400, detail="牧场已满，无法购买")

    # 原子执行：扣款+转羊+下架+付税
    tax = int(price * TAX_RATE)
    seller_proceeds = price - tax

    conn.execute("UPDATE players SET coins = coins - ? WHERE id = ?", (price, buyer["id"]))
    conn.execute("UPDATE players SET coins = coins + ? WHERE id = ?", (seller_proceeds, listing["seller_id"]))
    conn.execute("UPDATE sheep SET player_id = ? WHERE id = ?", (buyer["id"], listing["sheep_id"]))
    conn.execute("UPDATE market_listings SET status = 'sold' WHERE id = ?", (req.listing_id,))
    conn.commit()

    remaining = conn.execute("SELECT coins FROM players WHERE name = ?", (current["name"],)).fetchone()["coins"]
    conn.close()

    return {
        "ok": True,
        "sheep_code": listing["code"],
        "price": price,
        "tax": tax,
        "coins_left": remaining,
        "message": f"购入成功！羊码: {listing['code']}，付款 {price} 金币（含税 {tax}）"
    }


@app.post("/market/cancel")
def cancel_listing(req: CancelListingRequest, authorization: str = Header(None)):
    """取消自己的一条挂牌"""
    current = get_current_player(authorization)
    conn = get_conn()
    listing = conn.execute(
        "SELECT m.* FROM market_listings m WHERE m.id = ? AND m.status = 'active'",
        (req.listing_id,)
    ).fetchone()
    if not listing:
        conn.close()
        raise HTTPException(status_code=404, detail="挂牌不存在")
    player = conn.execute("SELECT id FROM players WHERE name = ?", (current["name"],)).fetchone()
    if listing["seller_id"] != player["id"]:
        conn.close()
        raise HTTPException(status_code=403, detail="不能取消他人的挂牌")
    conn.execute("UPDATE market_listings SET status = 'cancelled' WHERE id = ?", (req.listing_id,))
    conn.commit()
    conn.close()
    return {"ok": True, "message": "挂牌已取消"}


@app.get("/market/my")
def get_my_listings(authorization: str = Header(None)):
    """获取自己的所有挂牌"""
    current = get_current_player(authorization)
    conn = get_conn()
    player = conn.execute("SELECT id FROM players WHERE name = ?", (current["name"],)).fetchone()
    listings = conn.execute(
        """SELECT m.id, m.price, m.listed_at, m.status,
                  s.code, s.breed, s.gender, s.grade, s.name, s.age, s.sprite_idx
           FROM market_listings m
           JOIN sheep s ON m.sheep_id = s.id
           WHERE m.seller_id = ? AND m.status = 'active'
           ORDER BY m.listed_at DESC""",
        (player["id"],)
    ).fetchall()
    conn.close()
    return [dict(r) for r in listings]


# ──────────────────────────────────────────
#  种公服务
# ──────────────────────────────────────────

@app.post("/stud/register")
def register_stud(req: RegisterStudRequest, authorization: str = Header(None)):
    """将一只公羊注册为种公（开放配种服务）"""
    current = get_current_player(authorization)
    if req.fee < 1:
        raise HTTPException(status_code=400, detail="配种费必须大于 0")

    conn = get_conn()
    player = conn.execute("SELECT id FROM players WHERE name = ?", (current["name"],)).fetchone()
    sheep = conn.execute(
        "SELECT * FROM sheep WHERE code = ? AND player_id = ?",
        (req.sheep_code, player["id"])
    ).fetchone()
    if not sheep:
        conn.close()
        raise HTTPException(status_code=404, detail="找不到该羊或不属于你")
    if sheep["gender"] != "male":
        conn.close()
        raise HTTPException(status_code=400, detail="只有公羊才能注册为种公")
    if sheep["age"] == "lamb":
        conn.close()
        raise HTTPException(status_code=400, detail="羔羊不能作为种公")

    already = conn.execute(
        "SELECT id FROM breeding_services WHERE stud_id = ? AND is_active = 1",
        (sheep["id"],)
    ).fetchone()
    if already:
        conn.close()
        raise HTTPException(status_code=400, detail="该羊已经在提供配种服务")

    conn.execute(
        "INSERT INTO breeding_services (stud_id, stud_code, owner_id, fee, is_active) VALUES (?, ?, ?, ?, 1)",
        (sheep["id"], req.sheep_code, player["id"], req.fee)
    )
    conn.commit()
    conn.close()
    return {"ok": True, "message": f"种公服务注册成功，配种费 {req.fee} 金币/次"}


@app.get("/stud")
def get_studs(authorization: str = Header(None)):
    """获取所有活跃种公列表"""
    conn = get_conn()
    studs = conn.execute(
        """SELECT bs.id, bs.fee, bs.created_at,
                  s.code, s.breed, s.grade, s.sprite_idx,
                  p.name as owner_name
           FROM breeding_services bs
           JOIN sheep s ON bs.stud_id = s.id
           JOIN players p ON bs.owner_id = p.id
           WHERE bs.is_active = 1
           ORDER BY bs.created_at DESC"""
    ).fetchall()
    conn.close()
    return [dict(r) for r in studs]


@app.post("/stud/breed")
def use_stud(req: UseStudRequest, authorization: str = Header(None)):
    """付费使用某只种公，为自己的母羊配种"""
    current = get_current_player(authorization)
    conn = get_conn()

    stud = conn.execute(
        "SELECT bs.*, s.code as stud_code FROM breeding_services bs "
        "JOIN sheep s ON bs.stud_id = s.id "
        "WHERE bs.id = ? AND bs.is_active = 1",
        (req.stud_listing_id,)
    ).fetchone()
    if not stud:
        conn.close()
        raise HTTPException(status_code=404, detail="种公服务不存在")

    if stud["owner_id"] == current["id"]:
        conn.close()
        raise HTTPException(status_code=400, detail="不能使用自己的种公")

    player = conn.execute("SELECT * FROM players WHERE name = ?", (current["name"],)).fetchone()
    if player["coins"] < stud["fee"]:
        conn.close()
        raise HTTPException(status_code=400, detail="金币不足")

    mother = conn.execute(
        "SELECT * FROM sheep WHERE code = ? AND player_id = ?",
        (req.mother_code, player["id"])
    ).fetchone()
    if not mother:
        conn.close()
        raise HTTPException(status_code=404, detail="找不到自己的母羊")
    if mother["gender"] != "female":
        conn.close()
        raise HTTPException(status_code=400, detail="配种对象必须是母羊")
    if mother["is_pregnant"]:
        conn.close()
        raise HTTPException(status_code=400, detail="母羊已经怀孕中")

    # 扣配种费给种公主人
    conn.execute("UPDATE players SET coins = coins - ? WHERE id = ?", (stud["fee"], player["id"]))
    conn.execute("UPDATE players SET coins = coins + ? WHERE id = ?", (stud["fee"], stud["owner_id"]))

    # 创建繁殖任务（以种公为父亲）
    finish_at = (datetime.now() + timedelta(seconds=30)).isoformat()
    conn.execute("UPDATE sheep SET is_pregnant = 1 WHERE code = ?", (mother["code"],))
    conn.execute(
        "INSERT INTO breed_tasks (player_id, father_id, mother_id, finish_at) VALUES (?, ?, ?, ?)",
        (player["id"], stud["stud_id"], mother["id"], finish_at)
    )
    conn.commit()
    conn.close()

    return {
        "ok": True,
        "finish_at": finish_at,
        "fee": stud["fee"],
        "stud_code": stud["stud_code"],
        "message": f"配种成功！费用 {stud['fee']} 金币，30秒后领取小羊"
    }


@app.post("/stud/unregister")
def unregister_stud(stud_id: int, authorization: str = Header(None)):
    """取消种公服务"""
    current = get_current_player(authorization)
    conn = get_conn()
    player = conn.execute("SELECT id FROM players WHERE name = ?", (current["name"],)).fetchone()
    stud = conn.execute(
        "SELECT * FROM breeding_services WHERE id = ? AND is_active = 1",
        (stud_id,)
    ).fetchone()
    if not stud or stud["owner_id"] != player["id"]:
        conn.close()
        raise HTTPException(status_code=404, detail="找不到该种公服务")
    conn.execute("UPDATE breeding_services SET is_active = 0 WHERE id = ?", (stud_id,))
    conn.commit()
    conn.close()
    return {"ok": True, "message": "种公服务已取消"}


# ──────────────────────────────────────────
#  心情系统（不变）
# ──────────────────────────────────────────

MOODS = ['happy', 'thirsty', 'hungry', 'tired']
MOOD_WEIGHTS = [0.60, 0.25, 0.10, 0.05]
MOOD_ICONS = {
    'happy': '❤️', 'thirsty': '💧', 'hungry': '🌿',
    'tired': '💤', 'sleeping': '💤',
}


@app.post("/mood/update")
def update_moods(req: MoodUpdateRequest, authorization: str = Header(None)):
    current = get_current_player(authorization)
    if req.player_name != current["name"]:
        raise HTTPException(status_code=403, detail="不能更新他人羊的心情")
    conn = get_conn()
    player = conn.execute("SELECT id FROM players WHERE name = ?", (req.player_name,)).fetchone()
    if not player:
        conn.close()
        raise HTTPException(status_code=404, detail="玩家不存在")
    now = datetime.now().isoformat()
    for code, mood in req.moods.items():
        if mood in MOOD_ICONS:
            conn.execute(
                "UPDATE sheep SET mood = ?, mood_updated_at = ? WHERE code = ? AND player_id = ?",
                (mood, now, code, player["id"])
            )
    conn.commit()
    conn.close()
    return {"ok": True}


@app.get("/mood/{player_name}")
def get_moods(player_name: str, authorization: str = Header(None)):
    conn = get_conn()
    player = conn.execute("SELECT id FROM players WHERE name = ?", (player_name,)).fetchone()
    if not player:
        conn.close()
        raise HTTPException(status_code=404, detail="玩家不存在")
    rows = conn.execute(
        "SELECT code, mood, mood_updated_at FROM sheep WHERE player_id = ?",
        (player["id"],)
    ).fetchall()
    conn.close()
    return {r["code"]: {"mood": r["mood"], "updated_at": r["mood_updated_at"]} for r in rows}


# ──────────────────────────────────────────
#  装饰 / 设施（不变）
# ──────────────────────────────────────────

DECOR_PRICES = {'water_trough': 60}
DECOR_ICONS = {'water_trough': '🚿'}


@app.get("/leaderboard")
def get_leaderboard(authorization: str = Header(None)):
    """羊只数量排行榜"""
    conn = get_conn()
    rankings = conn.execute("""
        SELECT p.name, COUNT(s.id) as sheep_count, p.coins
        FROM players p
        LEFT JOIN sheep s ON s.player_id = p.id
        GROUP BY p.id
        ORDER BY sheep_count DESC, p.coins DESC
        LIMIT 20
    """).fetchall()
    conn.close()
    return [{"rank": i+1, "name": r["name"], "sheep_count": r["sheep_count"], "coins": r["coins"]} for i, r in enumerate(rankings)]


@app.post("/decorations/buy")
def buy_decoration(req: BuyDecorRequest, authorization: str = Header(None)):
    current = get_current_player(authorization)
    if req.player_name != current["name"]:
        raise HTTPException(status_code=403, detail="不能为他人购买装饰")
    if req.decor_type not in DECOR_PRICES:
        raise HTTPException(status_code=400, detail="不存在的装饰类型")
    price = DECOR_PRICES[req.decor_type]
    conn = get_conn()
    player = conn.execute("SELECT * FROM players WHERE name = ?", (req.player_name,)).fetchone()
    if not player:
        conn.close()
        raise HTTPException(status_code=404, detail="玩家不存在")
    if player["coins"] < price:
        conn.close()
        raise HTTPException(status_code=400, detail="金币不足")
    conn.execute("UPDATE players SET coins = coins - ? WHERE name = ?", (price, req.player_name))
    conn.execute(
        "INSERT INTO decorations (player_id, type, pos_x, pos_y, placed_at) VALUES (?, ?, ?, ?, ?)",
        (player["id"], req.decor_type, req.pos_x, req.pos_y, datetime.now().isoformat())
    )
    conn.commit()
    remaining = conn.execute("SELECT coins FROM players WHERE name = ?", (req.player_name,)).fetchone()["coins"]
    conn.close()
    return {"ok": True, "type": req.decor_type, "price": price, "coins_left": remaining,
            "message": f"放置了 {DECOR_ICONS.get(req.decor_type, '✨')} ！"}


@app.get("/decorations/{player_name}")
def get_decorations(player_name: str, authorization: str = Header(None)):
    conn = get_conn()
    player = conn.execute("SELECT id FROM players WHERE name = ?", (player_name,)).fetchone()
    if not player:
        conn.close()
        raise HTTPException(status_code=404, detail="玩家不存在")
    rows = conn.execute("SELECT * FROM decorations WHERE player_id = ?", (player["id"],)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ──────────────────────────────────────────
#  健康检查 / 前端入口
# ──────────────────────────────────────────
@app.get("/")
def root():
    index_path = os.path.join(frontend_dir, 'index.html')
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "草原牧场服务器运行中 🐑"}
