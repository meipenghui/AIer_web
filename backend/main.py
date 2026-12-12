from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from postgresql_db import init_db, get_db
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.engine import make_url
from redis_db import get_redis, init_redis, redis_pool
from redis.asyncio import Redis
from sqlalchemy import select, text
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.store.postgres.aio import AsyncPostgresStore
from config import config
from .routers import agent
from .routers import model
from .routers import project

# 全局变量，初始为 None
checkpointer = None
store = None
DB_URI = config.MOMERY_DATABASE_URL
memory_engine = create_async_engine(
    make_url(DB_URI).set(drivername="postgresql+asyncpg"),
    pool_pre_ping=True,
)
# 全局缓存字典：{ hash :  Agent实例1 , hash : Agent实例2 }
# hash又模型由配置决定，模型配置对象删除缓存不立即清除，
AGENT_CACHE: Dict[str, any] = {}


# 应用生命周期与全局变量配置
@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await init_redis()
    global checkpointer, store, AGENT_CACHE
    app.state.AGENT_CACHE = AGENT_CACHE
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


# 应用配置
app = FastAPI(lifespan=lifespan)


# 中间件配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 挂载路由
app.include_router(project.router)
app.include_router(model.router)
app.include_router(agent.router)
