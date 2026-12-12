# 准备数据表结构
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import (
    String,
    Integer,
    select,
    DateTime,
    func,
    ForeignKey,
    Numeric,
    Boolean,
    Float,
)
from decimal import Decimal
from datetime import datetime
from sqlalchemy.sql import expression
from sqlalchemy.dialects.postgresql import ARRAY
from typing import Optional


# 定义基类，数据表都继承它：所有模型都继承自同一个 Base
class Base(DeclarativeBase):
    pass


class Model_Config(Base):
    """模型配置表"""

    __tablename__ = "Model_Config_table"

    ID: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    # 核心身份标识
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    api_key_list: Mapped[list[str]] = mapped_column(ARRAY(String(255)), default=[])
    # 鉴权与连接
    base_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # 生成参数
    temperature: Mapped[float] = mapped_column(Float, default=0.7)
    max_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # 网络容错
    timeout: Mapped[float] = mapped_column(Float, default=60.0)
    max_retries: Mapped[int] = mapped_column(Integer, default=2)

    # 记录时间戳
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),  # 数据库侧默认值
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),  # 更新时自动刷新
    )


class Project_Table(Base):
    """项目配置表"""

    __tablename__ = "Project_table"

    ID: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    # 核心身份标识
    Project_Name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    Workspace_Path: Mapped[str] = mapped_column(
        String(500), nullable=False, unique=True
    )

    # 记录时间戳
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),  # 数据库侧默认值
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),  # 更新时自动刷新
    )


class Session_Table(Base):
    """项目会话表"""

    __tablename__ = "Session_table"

    ID: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    # 核心身份标识
    Session_Name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    Project_Name: Mapped[str] = mapped_column(
        String(50),
        oreignKey("Project_table.Project_Name", ondelete="CASCADE"),
        nullable=False,
    )
    Model_Cfg_ID: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(
            "Model_Config.ID",
        ),
        nullable=False,
    )
    # 记录时间戳
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),  # 数据库侧默认值
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),  # 更新时自动刷新
    )


class Email_Table(Base):
    """邮箱配置表"""

    __tablename__ = "Email_table"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    # 核心身份标识
    # Workspace_Path: Mapped[str] = mapped_column(String(50), nullable=False)
    # Project_Name: Mapped[str] = mapped_column(String(100), nullable=False)

    # 记录时间戳
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),  # 数据库侧默认值
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),  # 更新时自动刷新
    )
