from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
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
from backend.agent import clear_agent_cache

router = APIRouter(prefix="/model", tags=["模型配置管理"])


# 新加模型配置
@router.put("/add_model_cfg")
async def add_model_cfg(
    model_cfg: ModelConfig,
    request: Request,
    db_session: AsyncSession = Depends(get_db),
):
    try:
        # 1. 查询当前记录总数
        total_count = db_session.execute(
            select(func.count()).select_from(Model_Config)
        ).scalar()

        # 2. 校验是否超限
        if total_count >= 25:
            # 返回 400 错误，前端捕获后弹窗提示用户
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="配置数量已达上限（最多允许 25 个模型配置），请删除旧配置后再试。",
            )
        model_cfg_dirt = model_cfg.model_dump()
        # API KEY 加密存储
        api_key_list = []
        for api_key in model_cfg_dirt["api_key_list"]:
            plain_key = api_key.get_secret_value()
            secret_key = encrypt_api_key(plain_key)
            api_key_list.append(secret_key)
        model_cfg_dirt["api_key_list"] = api_key_list
        model_cfg_orm = Model_Config(**model_cfg_dirt)

        db_session.add(model_cfg_orm)
        db_session.commit()

        # 5. 刷新对象（从数据库拿回自动生成的 ID 等）
        db_session.refresh(model_cfg_orm)

        # 6. 返回对象，FastAPI 会自动用 response_model 过滤和序列化
        return model_cfg_orm
    except Exception as e:
        # 如果数据库写入报错（比如唯一键冲突），回滚事务
        db_session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"创建新模型配置失败: {str(e)}",
        )


# 编辑模型配置
@router.post("/api/update_model_cfg")
async def update_model_config(
    config: ModelConfig,
    db_session: AsyncSession = Depends(get_db),
):
    stmt = select(Model_Config).where(Model_Config.ID == config.ID)
    result = await db_session.execute(stmt)
    config_orm = result.scalar_one_or_none()
    if not config_orm:
        # 构造配置字典
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"该配置不存在: {str(e)}",
        )
        db_session.add(new_config)
    else:
        api_key_list = []
        for api_key in config.api_key_list:
            plain_key = api_key.get_secret_value()
            secret_key = encrypt_api_key(plain_key)
            api_key_list.append(secret_key)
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
    # 删除对应agent缓存
    ID = config_orm.ID
    clear_agent_cache(ID, db_session, request)
    return {"msg": msg}


# 根据配置id删除模型配置,随后删除配置对应agent实例
@router.delete("/delete_model_cfg")
async def delete_model_cfg(
    model_cfg_id: int,
    request: Request,
    db_session: AsyncSession = Depends(get_db),
):
    tmt = select(Model_Config).where(Model_Config.ID == model_cfg_id)
    result = await db_session.execute(stmt)
    config_orm = result.scalar_one_or_none()
    if not config_orm:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="该模型配置不存在，无法删除",
        )
    else:
        db_session.delete(config)
        db_session.commit()
        clear_agent_cache(model_cfg_id, db_session, request)
        return {"message": "删除成功"}


# 根据配置id查询模型配置
@router.get("/query_model_cfg")
async def query_model_cfg(
    model_cfg_id: int,
    request: Request,
    db_session: AsyncSession = Depends(get_db),
):
    tmt = select(Model_Config).where(Model_Config.ID == model_cfg_id)
    result = await db_session.execute(stmt)
    config_orm = result.scalar_one_or_none()
    if not config_orm:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="该模型配置不存在",
        )
    else:
        return config_orm
