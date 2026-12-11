from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from datetime import datetime, timedelta, timezone
from langchain.messages import HumanMessage, SystemMessage, AIMessage, ToolMessage
from fastapi.responses import StreamingResponse
from agent import build_default_agent, clear_agent_cache, get_or_create_agent
from langchain_core.runnables import RunnableConfig
from langgraph.types import Command
from contextlib import asynccontextmanager
from postgresql_db import init_db, get_db
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.engine import make_url
from models import User, Agent_Config
from dependence import get_current_user
from utils import (
    encode_access_token,
    generate_refresh_token,
    hash_refresh_token,
    block_ac_token,
    REFRESH_TOKEN_EXPIRE_DAYS,
    encrypt_api_key,
    decrypt_api_key,
    pwd_context,
)
from redis_db import get_redis, init_redis, redis_pool
from redis.asyncio import Redis
from schemas import (
    UserRegister,
    UserLogin,
    ChatRequest,
    ResumeChatRequest,
    UserModelConfig,
    AgentStatusResponse,
    RefreshTokenRequest,
)
from SSE import sse_generator
from sqlalchemy import select, text
from langchain_core.runnables import Runnable
import os
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.store.postgres.aio import AsyncPostgresStore
from system_prompt import base_sys_prompt
from config import config

# from fastapi.security import OAuth2PasswordBearer

# 全局变量，初始为 None
checkpointer = None
store = None
DB_URI = config.MOMERY_DATABASE_URL
memory_engine = create_async_engine(
    make_url(DB_URI).set(drivername="postgresql+asyncpg"),
    pool_pre_ping=True,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await init_redis()
    global checkpointer, store
    print("⏳ 正在初始化 Checkpointer 与 Store...")
    async with AsyncPostgresStore.from_conn_string(DB_URI) as _store:
        await _store.setup()
        store = _store
        app.state.store = store
        # 2. 初始化 Checkpointer
        async with AsyncPostgresSaver.from_conn_string(DB_URI) as _checkpointer:
            await _checkpointer.setup()
            checkpointer = _checkpointer
            app.state.checkpointer = checkpointer

            # 👇 重点：yield 必须放在两个 async with 内部，保证应用运行期间连接一直打开
            print("✅ 存储与检查点初始化完成，应用启动！")
            yield
    print("🛑 存储与检查点连接已关闭")
    await memory_engine.dispose()
    await redis_pool.disconnect()
    print("🛑 Redis 连接池已关闭")


app = FastAPI(lifespan=lifespan)

# 跨域配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==========================================
# 注册接口（用持久化数据库 + 密码哈希）
# ==========================================
@app.post("/api/register")
async def register(user: UserRegister, db_session: AsyncSession = Depends(get_db)):
    # 验证用户名是否被注册
    stmt = select(User).where(User.username == user.username)
    result = await db_session.execute(stmt)
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="该用户名已被注册，请更换")
    # 加密密码，新建用户记录
    hash_pwd = pwd_context.hash(user.password)
    user_dict = user.model_dump()
    del user_dict["password"]
    user_dict["hash_password"] = hash_pwd
    user_orm = User(**user_dict)
    db_session.add(user_orm)  # 把对象加入会话（此时还没真正写入数据库）
    await db_session.commit()  # 提交事务，把 INSERT 真正写入数据库
    return {"msg": "注册成功，请登录"}


# ==========================================
# 登录接口（数据库验证）
# ==========================================
@app.post("/api/login")
async def login(
    user: UserLogin,
    db_session: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
):
    # 1. 查数据用户表，验证用户名与密码
    stmt = select(User).where(User.username == user.username)  # 列对象放在前面
    result = await db_session.execute(stmt)
    user_orm = result.scalar_one_or_none()
    if user_orm == None or not pwd_context.verify(
        user.password, user_orm.hash_password
    ):
        raise HTTPException(404, "用户或密码错误")
    # 2. 分发接入token与刷新token
    access_token = encode_access_token(user_orm.id, user_orm.username)
    refresh_token = generate_refresh_token()
    refresh_hash = hash_refresh_token(refresh_token)
    refresh_ttl = REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600
    refresh_key = f"refresh:{refresh_hash}"
    refresh_user_key = f"refresh_user:{user_orm.id}"
    await redis.set(refresh_key, str(user_orm.id), ex=refresh_ttl)
    await redis.sadd(refresh_user_key, refresh_key)
    await redis.expire(refresh_user_key, refresh_ttl)
    return {
        "msg": "登录成功",
        "access_token": access_token,
        "refresh_token": refresh_token,
        "refresh_token_expires_days": REFRESH_TOKEN_EXPIRE_DAYS,
    }


async def _revoke_user_tokens(request: Request, user_id: int, redis: Redis) -> None:
    """拉黑当前接入令牌，并删除该用户全部刷新令牌。"""
    auth_header = request.headers.get("Authorization", "")
    scheme, _, access_token = auth_header.partition(" ")
    if scheme.lower() == "bearer" and access_token.strip():
        await block_ac_token(access_token.strip(), redis)

    refresh_user_key = f"refresh_user:{user_id}"
    refresh_keys = await redis.smembers(refresh_user_key)
    if refresh_keys:
        await redis.delete(*refresh_keys)
    await redis.delete(refresh_user_key)


async def _delete_user_agent_data(request: Request, username: str, user_id: int) -> None:
    """删除用户的全部 LangGraph 会话与 store 长期记忆。"""
    thread_prefix = f"{username}_"
    identifiers = {
        username,
        str(user_id),
        f"user:{user_id}",
        f"user_{user_id}",
        f"user-{user_id}",
    }

    async with memory_engine.begin() as conn:
        result = await conn.execute(
            text(
                """
                SELECT thread_id FROM checkpoints
                WHERE left(thread_id, :prefix_length) = :thread_prefix
                  AND substr(thread_id, :suffix_start) ~ '^-?[0-9]+$'
                UNION
                SELECT thread_id FROM checkpoint_writes
                WHERE left(thread_id, :prefix_length) = :thread_prefix
                  AND substr(thread_id, :suffix_start) ~ '^-?[0-9]+$'
                UNION
                SELECT thread_id FROM checkpoint_blobs
                WHERE left(thread_id, :prefix_length) = :thread_prefix
                  AND substr(thread_id, :suffix_start) ~ '^-?[0-9]+$'
                """
            ),
            {
                "prefix_length": len(thread_prefix),
                "thread_prefix": thread_prefix,
                "suffix_start": len(thread_prefix) + 1,
            },
        )
        thread_ids = sorted({row[0] for row in result if row[0]})

        store_rows = (await conn.execute(text("SELECT prefix, key FROM store"))).all()
        deleted_memory_count = 0
        for prefix, key in store_rows:
            if identifiers.intersection(prefix.split(".")):
                await conn.execute(
                    text("DELETE FROM store WHERE prefix = :prefix AND key = :key"),
                    {"prefix": prefix, "key": key},
                )
                deleted_memory_count += 1

    checkpointer = request.app.state.checkpointer
    for thread_id in thread_ids:
        await checkpointer.adelete_thread(thread_id)

    print(
        f"🗑️ 已删除用户 {user_id} 的 {len(thread_ids)} 个会话"
        f"和 {deleted_memory_count} 条长期记忆"
    )


# ==========================================
# 登出接口
# ==========================================
@app.post("/api/logout")
async def logout(
    request: Request,
    user_orm: User = Depends(get_current_user),
    redis: Redis = Depends(get_redis),
):
    await _revoke_user_tokens(request, user_orm.id, redis)
    return {"msg": "退出登录成功"}


# ==========================================
# 账号注销接口
# ==========================================
@app.delete("/api/account")
async def delete_account(
    request: Request,
    user_orm: User = Depends(get_current_user),
    db_session: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
):
    user_id = user_orm.id
    result = await db_session.execute(
        select(Agent_Config).where(Agent_Config.id == user_id)
    )
    config_orm = result.scalar_one_or_none()
    if config_orm is not None:
        await db_session.delete(config_orm)

    await db_session.delete(user_orm)
    await _delete_user_agent_data(request, user_orm.username, user_id)
    await _revoke_user_tokens(request, user_id, redis)
    await db_session.commit()
    clear_agent_cache(user_id)
    return {"msg": "账号注销成功"}


# ==========================================
# 刷新令牌接口
# ==========================================
@app.post("/api/refresh_token")
async def refresh_token(
    payload: RefreshTokenRequest,
    db_session: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
):
    provided_token = payload.refresh_token.strip()
    if not provided_token:
        raise HTTPException(status_code=401, detail="刷新令牌不能为空")

    old_hash = hash_refresh_token(provided_token)
    old_key = f"refresh:{old_hash}"
    user_id_raw = await redis.getdel(old_key)
    if user_id_raw is None:
        raise HTTPException(status_code=401, detail="刷新令牌无效或已过期")

    try:
        user_id = int(user_id_raw)
    except (TypeError, ValueError):
        raise HTTPException(status_code=401, detail="刷新令牌无效")

    user_orm = await db_session.get(User, user_id)
    if user_orm is None:
        raise HTTPException(status_code=401, detail="用户不存在或已被删除")

    await redis.srem(f"refresh_user:{user_id}", old_key)

    access_token = encode_access_token(user_orm.id, user_orm.username)
    new_refresh_token = generate_refresh_token()
    new_refresh_hash = hash_refresh_token(new_refresh_token)
    refresh_ttl = REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600
    refresh_key = f"refresh:{new_refresh_hash}"
    refresh_user_key = f"refresh_user:{user_orm.id}"
    await redis.set(refresh_key, str(user_orm.id), ex=refresh_ttl)
    await redis.sadd(refresh_user_key, refresh_key)
    await redis.expire(refresh_user_key, refresh_ttl)

    return {
        "msg": "刷新成功",
        "access_token": access_token,
        "refresh_token": new_refresh_token,
        "refresh_token_expires_days": REFRESH_TOKEN_EXPIRE_DAYS,
    }


# ==========================================
# Agent 配置接口：api_key列表，模型配置，用户偏好，提示词，skills等（必须通过 Token 鉴权才能访问）
# ==========================================


@app.post("/api/agent_config")
async def set_agent_config(
    config: UserModelConfig,
    user_orm: User = Depends(get_current_user),
    db_session: AsyncSession = Depends(get_db),
):
    stmt = select(Agent_Config).where(Agent_Config.id == user_orm.id)
    result = await db_session.execute(stmt)
    config_orm = result.scalar_one_or_none()
    api_key_list = []
    for api_key in config.api_key_list:
        plain_key = api_key.get_secret_value()
        secret_key = encrypt_api_key(plain_key)
        api_key_list.append(secret_key)
    if not config_orm:
        # 构造配置字典
        new_config = Agent_Config(
            provider=config.provider,
            model=config.model,
            base_url=config.base_url,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            timeout=config.timeout,
            max_retries=config.max_retries,
            api_key_list=api_key_list,
            id=user_orm.id,  # 👈 关联当前用户（外键）
        )
        db_session.add(new_config)
        msg = "模型配置创建成功"
    else:
        # 构造配置字典
        config_orm.provider = config.provider
        config_orm.model = config.model
        config_orm.base_url = config.base_url
        config_orm.temperature = config.temperature
        config_orm.max_tokens = config.max_tokens
        config_orm.timeout = config.timeout
        config_orm.max_retries = config.max_retries
        config_orm.api_key_list = api_key_list  # 替换旧的 Key 列表
        db_session.add(config_orm)  # 标记为已修改
        msg = "模型配置已更新"
    await db_session.commit()
    return {"msg": msg}


# ==========================================
# AI 对话接口（必须通过 Token 鉴权才能访问）
# ==========================================

SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "X-Accel-Buffering": "no",
}


async def _resolve_agent(request: Request, user_orm: User, db_session: AsyncSession):
    """按当前用户的模型配置构建 Agent；没有配置时使用默认 Agent。"""
    result = await db_session.execute(
        select(Agent_Config).where(Agent_Config.id == user_orm.id)
    )
    user_config = result.scalar_one_or_none()
    if not user_config:
        return await build_default_agent(request)
    return get_or_create_agent(request, user_orm.id, user_config)


@app.post("/api/chat")
async def chat_with_agent(
    req: ChatRequest,
    request: Request,
    user_orm: User = Depends(get_current_user),
    db_session: AsyncSession = Depends(get_db),
):
    # 用户与会话隔离
    thread_id = req.thread_id
    config: RunnableConfig = {
        "configurable": {"thread_id": f"{user_orm.username}_{thread_id}"},
        "recursion_limit": 200,
    }

    agent = await _resolve_agent(request, user_orm, db_session)
    snapshot = await agent.aget_state(config)
    if getattr(snapshot, "interrupts", ()):
        raise HTTPException(
            status_code=409,
            detail="当前会话有待审批的工具执行，请先完成审批",
        )

    return StreamingResponse(
        sse_generator(
            agent,
            {"messages": [HumanMessage(content=req.message.strip())]},
            config,
        ),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
    )


@app.post("/api/chat/resume")
async def resume_chat(
    req: ResumeChatRequest,
    request: Request,
    user_orm: User = Depends(get_current_user),
    db_session: AsyncSession = Depends(get_db),
):
    """提交人工审批结果，并继续被中断的 Agent 运行。"""
    config: RunnableConfig = {
        "configurable": {"thread_id": f"{user_orm.username}_{req.thread_id}"},
        "recursion_limit": 200,
    }
    agent = await _resolve_agent(request, user_orm, db_session)
    # 根据运行时配置取出agent状态
    snapshot = await agent.aget_state(config)
    interrupts = getattr(snapshot, "interrupts", ()) or ()
    if not interrupts:
        raise HTTPException(status_code=409, detail="当前会话没有待审批的工具执行")

    value = interrupts[0].value if isinstance(interrupts[0].value, dict) else {}
    if "action_requests" not in value:
        raise HTTPException(status_code=400, detail="当前审批模式暂不支持")

    action_requests = value.get("action_requests", [])
    review_configs = value.get("review_configs", [])
    if len(req.decisions) != len(action_requests):
        raise HTTPException(
            status_code=400,
            detail=f"决策数量不匹配：需要 {len(action_requests)} 个，收到 {len(req.decisions)} 个",
        )
    for idx, decision in enumerate(req.decisions):
        allowed = (
            review_configs[idx].get("allowed_decisions", [])
            if idx < len(review_configs)
            else []
        )
        if allowed and decision.type not in allowed:
            raise HTTPException(
                status_code=400,
                detail=f"第 {idx + 1} 个操作不允许 {decision.type} 决策",
            )

    decisions = [decision.model_dump(exclude_none=True) for decision in req.decisions]
    return StreamingResponse(
        sse_generator(agent, Command(resume={"decisions": decisions}), config),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
    )


# ===================================================
# Agent 状态查询接口（必须通过 Token 鉴权才能访问）
# ===================================================


@app.get("/api/agent/status", response_model=AgentStatusResponse)
async def get_agent_status(
    thread_id: str, request: Request, user_orm: User = Depends(get_current_user)
):
    # 1. 拼接完整的隔离 ID
    full_thread_id = f"{user_orm.username}_{thread_id}"

    # 2. 使用 LangGraph 的底层接口获取当前线程的最新状态
    # aget_state 会直接从 PostgreSQL 里读取该 thread_id 最新的 checkpoint
    config: RunnableConfig = {"configurable": {"thread_id": full_thread_id}}
    checkpointer = request.app.state.checkpointer
    state_snapshot = await checkpointer.aget_tuple(config)  # 会话id对象检查点状态快照
    if not state_snapshot:
        raise HTTPException(status_code=404, detail="未找到该会话的状态记录")

    # 3. 从快照中提取消息列表 (LangGraph 默认将对话存在 'messages' 字段)
    messages = state_snapshot.checkpoint.get("channel_values", {}).get("messages", [])

    if not messages:
        return AgentStatusResponse(
            thread_id=thread_id,
            message_count=0,
            human_message_count=0,
            tool_message_count=0,
            ai_message_count=0,
            tool_call_count=0,
            estimated_tokens=0,
            context_window_limit=128000,
            usage_percentage=0.0,
        )

    # 4. 遍历消息，统计各项指标
    human_count = 0
    ai_count = 0
    tool_count = 0
    total_chars = 0  # 所有消息内容字符数量，用于粗略估算 Token
    tool_msg = 0
    for msg in messages:
        # 粗略估算 Token：中文大概 1 个字符 ≈ 0.5-1 个 Token，这里用简单的字符数估算
        if hasattr(msg, "content") and isinstance(msg.content, str):
            total_chars += len(msg.content)
        if isinstance(msg, HumanMessage):
            human_count += 1
        elif isinstance(msg, AIMessage):
            ai_count += 1
            # 统计 AI 决定调用工具的次数
            if getattr(msg, "tool_calls", None):
                tool_count += len(msg.tool_calls)
        elif isinstance(msg, ToolMessage):
            tool_msg += 1
    # 5. 估算 Token 与 上下文占用
    # 注意：这里只能粗略估算，因为大模型不仅算 text，还算 system prompt 和 tools schema
    estimated_tokens = int(total_chars * 1.2) + (
        len(messages) * 4
    )  # 加上消息自身的框架开销

    # 默认上下文上限
    context_limit = 1000000  # 主流前沿大模型的上下文已经来到 1M(1000K)

    # 计算百分比并保留两位小数
    usage_percentage = min(round((estimated_tokens / context_limit) * 100, 2), 100.0)

    return AgentStatusResponse(
        thread_id=thread_id,
        message_count=len(messages),
        human_message_count=human_count,
        ai_message_count=ai_count,
        tool_call_count=tool_count,
        estimated_tokens=estimated_tokens,
        context_window_limit=context_limit,
        usage_percentage=usage_percentage,
        tool_message_count=tool_msg,
    )
