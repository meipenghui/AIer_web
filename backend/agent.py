from langchain.agents import create_agent
from langchain.agents.middleware import (
    HumanInTheLoopMiddleware,
    ModelCallLimitMiddleware,
    ToolCallLimitMiddleware,
    ToolErrorMiddleware,
    ContextEditingMiddleware,
    ClearToolUsesEdit,
    TodoListMiddleware,
    SummarizationMiddleware,
)
from Middleware import DynamicMemoryMiddleware, CleanDanglingToolCallsMiddleware
from langchain_openai import ChatOpenAI
from langchain.chat_models import init_chat_model
from config import config
from coding_tools import execute_terminal, send_mail, web_search, fetch
from models import Model_Config
from fastapi import Request
from system_prompt import base_sys_prompt
from langchain.agents.middleware.types import ToolCallRequest
from deepagents.middleware.filesystem import FilesystemMiddleware, FilesystemBackend
from deepagents.middleware.subagents import SubAgentMiddleware
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.runnables import RunnableConfig, Runnable
from fastapi import HTTPException
import hashlib
from pathlib import Path
from typing import Dict, Any
from datetime import datetime
from typing import Optional

# 默认模型
deepmodel = ChatOpenAI(
    model="deepseek-flash",
    api_key=config.DEEPSEEK_API_KEY,
    base_url=config.DEEPSEEK_URL,  # 👈 必须确保是这个地址，不能多写/v1
    extra_body={"thinking": {"type": "disabled"}},  # 👈 关键：关闭思考模式
    # callbacks=[DebugCallback()] ???
    # 不需要代理
)


# 捕获工具错误，返回模型可见并能从中恢复的错误 ToolMessage，而不是终止智能体的运行
def on_error(exc: Exception, request: ToolCallRequest) -> str | None:
    if isinstance(exc, ValueError):
        return f"`{request.tool_call['name']}` failed with {type(exc).__name__}."


async def set_backend(work_path: Optional[Path]):
    # 1. 如果没传路径，或者传了空值
    if work_path is None:
        project_root = Path(__file__).resolve().parent
        final_path = project_root / "workspace"
    else:
        # 2. 如果传了路径，就使用传入的
        final_path = work_path

    # 3. 确保这个目录绝对存在，不存在就自动创建（极其重要，否则后续中间件会报错）
    final_path.mkdir(parents=True, exist_ok=True)

    # 4. 统一实例化（只实例化一次）
    backend = FilesystemBackend(
        root_dir=final_path.resolve(),
        virtual_mode=True,
    )

    fs_middleware = FilesystemMiddleware(backend=backend)
    return fs_middleware


class DebugCallback(BaseCallbackHandler):
    def on_chat_model_start(self, serialized, messages, **kwargs):
        # 只在大模型请求发起前打印
        print("\n" + "=" * 50)
        print("🚀 准备发送给大模型的消息列表：")
        for msg in messages[0]:  # messages 通常是二维列表
            msg_type = msg.type
            content = msg.content[:50] if msg.content else ""
            tc_ids = (
                [tc["id"] for tc in msg.tool_calls]
                if hasattr(msg, "tool_calls") and msg.tool_calls
                else []
            )
            print(
                f"[{msg_type.upper()}] content='{content}...', tool_calls={tc_ids}, tool_call_id={getattr(msg, 'tool_call_id', None)}"
            )
        print("=" * 50 + "\n")


# 配置模型
def create_llm(config: Optional[Model_Config]):
    """根据数据库里的配置，动态构建一个大模型实例"""

    # 1. 取出并解密所有 API Key（取第一个可用的）
    if config == None:
        llm = deepmodel
    else:
        api_key_list = [decrypt_api_key(k) for k in config.api_key_list if k]
        if not api_key_list:
            raise HTTPException(status_code=409, detail="没有可用的 API Key")
        active_api_key = api_key_list[0]

        # 2. 构建模型实例
        native_providers = {"openai", "deepseek", "anthropic", "google_genai"}
        model_provider = (
            config.provider if config.provider in native_providers else "openai"
        )
        llm = init_chat_model(
            model_provider=model_provider,
            model=config.model,
            api_key=active_api_key,
            base_url=config.base_url,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            timeout=config.timeout,
            max_retries=config.max_retries,
        )
        return llm


def Create_Agent(request: Request, work_path: Path, config: Model_Config = None):
    llm = create_llm(config)
    fs_middleware = set_backend(work_path)
    new_agent = create_agent(
        model=llm,
        system_prompt=base_sys_prompt,
        checkpointer=request.app.state.checkpointer,
        store=request.app.state.store,
        tools=[
            send_mail,
            web_search,
            fetch,
            execute_terminal,
        ],
        middleware=[
            CleanDanglingToolCallsMiddleware(),  # 上下文断裂处理中间件
            SubAgentMiddleware(
                backend=backend,
                subagents=[
                    {
                        "name": "general_subagent",
                        "description": "专门用于处理耗费大量时间或需要多步操作的后台任务（如发送邮件,联网搜索,网页内容爬取等）。主 Agent 遇到此类耗时任务时，应调用此工具派发任务。",
                        "system_prompt": "你是一个专门负责后台复杂任务的执行者。请独立、完整地完成主 Agent 派发的任务。任务结束后，请输出一段精炼的总结报告作为返回结果。",
                        "model": deepmodel,
                        "tools": [
                            send_mail,
                            web_search,
                            fetch,
                        ],
                    }
                ],
            ),
            DynamicMemoryMiddleware(),
            fs_middleware,
            ToolErrorMiddleware(on_error),  # 工具异常处理函数
            TodoListMiddleware(),
            HumanInTheLoopMiddleware(
                interrupt_on={
                    # 对 execute 工具，允许人工进行“批准”或“拒绝”
                    "execute_terminal": {"allowed_decisions": ["approve", "reject"]},
                    # 对 fetch 工具，允许“批准”、“编辑”（修改参数）或“拒绝”
                    "fetch": True,  # True 代表允许所有决策类型
                    # search 是安全操作，不需要审批
                    "search": False,
                    "send_mail": False,
                }
            ),
        ],
    )
    return new_agent


# 查缓存取出agent实例，若不存在，则创建agent实例，存缓存
async def get_current_agent(
    session: Session,
    work_path: Path | None,
    db_session: AsyncSession,
    request: Request,
):
    """按当前模型配置构建 Agent；没有配置时使用默认 Agent。"""
    # 若没有给出模型配置
    AGENT_CACHE = request.app.state.AGENT_CACHE  # 浅拷贝
    if session.Model_Cfg_ID == None:
        cache_key = f"defult_agent"
        cache_key_hash = hashlib.md5(cache_key.encode()).hexdigest()
        if cache_key_hash in AGENT_CACHE:
            return AGENT_CACHE[cache_key_hash]
        else:
            agent = await Create_Agent(request, work_path)
            AGENT_CACHE[cache_key_hash] = agent
            return agent
    else:
        result = await db_session.execute(
            select(Model_Config).where(Model_Config.ID == model_cfg_id)
        )
        config_orm = result.scalar_one_or_none()
        if not config_orm:
            raise HTTPException(
                status_code=409, detail="对应模型配置已删除，重选配置或使用默认配置"
            )
        else:
            # 以项目名称，会话名称，模型配置确定一个agent实例，每个项目会话都有一个agent实例，更新配置时重建
            cache_key = f"{config_orm.ID}_{config_orm.updated_at}"
            cache_key_hash = hashlib.md5(cache_key.encode()).hexdigest()

            if cache_key_hash in AGENT_CACHE:
                return AGENT_CACHE[cache_key_hash]
            else:
                agent = await Create_Agent(request, work_path, config_orm)
                AGENT_CACHE[cache_key_hash] = agent
                return agent


# 会话agent缓存删除
def clear_agent_cache(
    model_cfg_id: int,
    db_session: AsyncSession,
    request: Request,
):
    """供保存配置的接口调用，主动清理缓存"""
    result = await db_session.execute(
        select(Model_Config).where(Model_Config.ID == model_cfg_id)
    )
    config_orm = result.scalar_one_or_none()
    cache_key = f"{config_orm.ID}_{config_orm.updated_at}"
    cache_key_hash = hashlib.md5(cache_key.encode()).hexdigest()
    AGENT_CACHE = request.app.state.AGENT_CACHE  # 浅拷贝
    if cache_key_hash in AGENT_CACHE:
        del AGENT_CACHE[cache_key_hash]


# 删除全部 LangGraph 会话与 store 长期记忆。
async def _delete_user_agent_data(
    request: Request, username: str, user_id: int
) -> None:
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
            text("""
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
                """),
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
