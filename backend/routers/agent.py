from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from langchain.messages import HumanMessage, SystemMessage, AIMessage, ToolMessage
from fastapi.responses import StreamingResponse
from backend.agent import (
    build_default_agent,
    clear_agent_cache,
    _delete_user_agent_data,
    get_current_agent,
)
from langchain_core.runnables import RunnableConfig, Runnable
from langgraph.types import Command
from models import Model_Config, Project_Table
from schemas import (
    ChatRequest,
    ResumeChatRequest,
    UserModelConfig,
    AgentStatusResponse,
    Session,
    Project,
    ModelConfig,
)
from backend.SSE import sse_generator
from pathlib import Path

router = APIRouter(prefix="/agent", tags=["agent会话配置管理"])
# 全局缓存字典：{ "Project_Title_thread_id": Agent实例 } }
AGENT_CACHE: Dict[str, Any] = {}

SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "X-Accel-Buffering": "no",
}


def check_session(project_name: str, session_name: str):
    # 判断项目是否存在
    stmt = select(exists().where(Project_Table.Project_Name == project_name))
    is_exist = db.execute(stmt).scalar()
    if not is_exist:
        return False
    # 判断项目会话是否存在
    stmt = select(exists().where(Session_Table.Session_Name == session_name))
    is_exist = db.execute(stmt).scalar()
    if not is_exist:
        return False
    return True


# 会话接口，若是新会话，则新建一个对应agent实例，实例被缓存，直到应用退出才清空
@router.post("/chat")
async def chat_with_agent(
    req: ChatRequest,
    request: Request,
    db_session: AsyncSession = Depends(get_db),
):

    project_name = req.session.Project_Name
    session_name = req.session.Session_Name
    if not check_session(project_name, session_name):
        raise HTTPException(status_code=409, detail="项目或会话已被删除！")
    else:
        result = await db_session.execute(
            select(Project_Table).where(Model_Config.Project_Name == project_name)
        )
        project_orm = result.scalar_one_or_none()
        work_path = project_orm.Workspace_Path
        # 获取该项目会话对应agent实例
        agent = await get_current_agent(
            req.session,
            work_path,
            db_session,
            request,
        )
        # 运行时配置
        thread_id = f"{project_name}_{session_name}"
        config: RunnableConfig = {
            "configurable": {"thread_id": thread_id},
            "recursion_limit": 200,
        }
        # 取出agent实例最新状态快照：
        snapshot = await agent.aget_state(config)
        # 如果最新快照处于中断：
        if getattr(snapshot, "interrupts", ()):
            raise HTTPException(
                status_code=409,
                detail="当前会话有待审批的工具执行，请先完成审批",
            )
        # 快照正常，SSE返回流式事件：
        return StreamingResponse(
            sse_generator(
                agent,
                {"messages": [HumanMessage(content=req.message.strip())]},
                config,
            ),
            media_type="text/event-stream",
            headers=SSE_HEADERS,
        )


@router.post("chat/resume")
async def resume_chat(
    req: ResumeChatRequest,
    request: Request,
    db_session: AsyncSession = Depends(get_db),
):
    """提交人工审批结果，并继续被中断的 Agent 运行。"""
    project_name = req.session.Project_Name
    session_name = req.session.Session_Name
    if not check_session(project_name, session_name):
        raise HTTPException(status_code=409, detail="项目或会话已被删除！")
    else:
        session = req.Session
        # 获取该会话对应agent实例
        agent = await get_current_agent(session, db_session, request)
        # 设置运行时配置，取出agent状态
        config: RunnableConfig = {
            "configurable": {
                "thread_id": f"{req.session.Project_Name}_{req.session.Session_Name}"
            },
            "recursion_limit": 200,
        }
        snapshot = await agent.agent_state(config)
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

        decisions = [
            decision.model_dump(exclude_none=True) for decision in req.decisions
        ]
        return StreamingResponse(
            sse_generator(agent, Command(resume={"decisions": decisions}), config),
            media_type="text/event-stream",
            headers=SSE_HEADERS,
        )


# ===================================================
# Agent 状态查询接口（必须通过 Token 鉴权才能访问）
# ===================================================


@router.get("/status", response_model=AgentStatusResponse)
async def get_agent_status(
    session: Session,
    request: Request,
):
    # 1. 使用 LangGraph 的底层接口获取当前线程的最新状态
    # aget_state 会直接从 PostgreSQL 里读取该 thread_id 最新的 checkpoint
    config: RunnableConfig = {
        "configurable": {"thread_id": f"{session.Project_Title}_{session.thread_id}"}
    }
    checkpointer = request.app.state.checkpointer
    snapshot = await checkpointer.aget_tuple(config)  # 会话id对象检查点状态快照
    if not snapshot:
        raise HTTPException(status_code=404, detail="未找到该会话的状态记录")

    # 3. 从快照中提取消息列表 (LangGraph 默认将对话存在 'messages' 字段)
    messages = snapshot.checkpoint.get("channel_values", {}).get("messages", [])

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
