# 请求和响应的数据格式定义
from pydantic import BaseModel
from typing import Optional


# ── 认证 ──────────────────────────────────
class RegisterRequest(BaseModel):
    name: str
    password: str


class LoginRequest(BaseModel):
    name: str
    password: str


class AuthResponse(BaseModel):
    token: str
    player_name: str
    coins: int


# ── 原有模型（保留兼容，逐步迁移） ──────────
class BuyRequest(BaseModel):
    player_name: str
    breed: str
    gender: str


class BreedRequest(BaseModel):
    player_name: str
    father_code: str
    mother_code: str


class SellRequest(BaseModel):
    player_name: str
    sheep_code: str


class CreatePlayerRequest(BaseModel):
    name: str


class MoodUpdateRequest(BaseModel):
    player_name: str
    moods: dict[str, str]


class BuyDecorRequest(BaseModel):
    player_name: str
    decor_type: str
    pos_x: float = 0.5
    pos_y: float = 0.5


# ── 市场 ──────────────────────────────────
class ListSheepRequest(BaseModel):
    sheep_code: str
    price: int


class BuyFromMarketRequest(BaseModel):
    listing_id: int


class CancelListingRequest(BaseModel):
    listing_id: int


# ── 种公服务 ──────────────────────────────
class RegisterStudRequest(BaseModel):
    sheep_code: str
    fee: int


class UseStudRequest(BaseModel):
    stud_listing_id: int
    mother_code: str
