from pydantic import BaseModel
from typing import List

from pydantic import BaseModel, Field, SecretStr
from typing import Optional, Literal
from pathlib import Path

# 支持的 Provider 列表（可以根据你的项目实际支持情况扩展）
ProviderType = Literal[
    "openai",
    "deepseek",
    "anthropic",
    "ollama",
    "google_genai",
    "volcengine",  # 字节跳动（火山引擎/豆包）
    "tencent",  # 腾讯（混元）
    "qwen",  # 阿里（通义千问）
    "zhipuai",  # 智谱 AI
    "moonshot",  # 月之暗面（Kimi）
]


class ModelConfig(BaseModel):
    """用户提交的私有模型配置"""

    # 1. 核心身份标识
    ID: int = Field(description="模型配置ID，范围为 1~25 ")

    provider: ProviderType = Field(
        ..., description="模型提供商，如 openai, deepseek, ollama"
    )
    model: str = Field(..., description="模型名称，如 gpt-4o, deepseek-chat, qwen2.5")
    api_key_list: List[SecretStr] = Field(
        ..., description="用户的多个 API Key（敏感信息，列表内每个元素都会被自动遮蔽）"
    )
    base_url: Optional[str] = Field(
        None,
    )
    temperature: float = Field(
        0.7, ge=0.0, le=2.0, description="温度，控制随机性，0-2 之间"
    )
    max_tokens: Optional[int] = Field(None, gt=0, description="最大输出 Token 数")
    timeout: Optional[float] = Field(60.0, description="请求超时时间（秒）")
    max_retries: int = Field(2, description="请求失败重试次数")


class Project(BaseModel):
    Project_ID: int
    Workspace_Path: Path
    Project_Name: str


class Session(BaseModel):
    ID: int
    Model_Cfg_ID: int | None  # 指定会话启用的模型配置,为空时启用默认配置
    Session_Name: str
    Project_Name: str


class ChatRequest(BaseModel):
    session: Session  # 指定具体项目与会话
    message: str  # 自然语言任务


class ApprovalDecision(BaseModel):
    type: Literal["approve", "reject"]
    message: Optional[str] = None


class ResumeChatRequest(BaseModel):
    session: Session  # 指定具体会话
    decisions: List[ApprovalDecision]


class AgentStatusResponse(BaseModel):
    thread_id: str  # 项目名+会话名
    message_count: int  # 历史对话总条数
    human_message_count: int  # 用户发了多少条
    ai_message_count: int  # AI 回复了多少条
    tool_message_count: int  # 工具消息数量
    tool_call_count: int  # 历史调用了多少次工具
    estimated_tokens: int  # 当前上下文的 Token 估算占用
    context_window_limit: int  # 模型的上下文上限（用于计算百分比）
    usage_percentage: float  # 占用百分比 (0-100)
