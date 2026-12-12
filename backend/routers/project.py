from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from models import Model_Config, Project_Table, Session_Table
from schemas import (
    ChatRequest,
    ResumeChatRequest,
    UserModelConfig,
    AgentStatusResponse,
    Session,
    Project,
    ModelConfig,
)

router = APIRouter(prefix="/project_session", tags=["项目会话管理"])


# 添加新项目
@router.put("/add_project")
async def add_project(
    project: Project,
    request: Request,
    db_session: AsyncSession = Depends(get_db),
):
    try:
        project_orm = Project_Table(**project.model_dump())
        db_session.add(project_orm)
        db_session.commit()

        # 5. 刷新对象（从数据库拿回自动生成的 id 等）
        db_session.refresh(project_orm)

        # 6. 返回对象，FastAPI 会自动用 response_model 过滤和序列化
        return project_orm
    except Exception as e:
        # 如果数据库写入报错（比如唯一键冲突），回滚事务
        db_session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"创建新项目失败: {str(e)}",
        )


# 根据项目ID删除项目
@router.delete("/delete_project")
async def delete_project(
    project_id: int,
    request: Request,
    db_session: AsyncSession = Depends(get_db),
):
    project_orm = db_session.get(Project_Table, project_id)
    if project_orm is None:
        raise HTTPException(status_code=404, detail="项目不存在")
    db_session.delete(project_orm)
    db_session.commit()
    return {"message": "项目删除成功"}


# 为项目添加新会话
@router.put("/add_session")
async def add_session(
    session: Session,
    request: Request,
    db_session: AsyncSession = Depends(get_db),
):
    try:
        session_dirt = session.model_dump()
        project_id = session_dirt.project_id
        project_orm = db_session.get(Project_Table, project_id)
        if not project_orm:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="无法为不存在的项目添加新会话",
            )
        else:
            session_orm = Session_Table(**session_dirt)
            db_session.add(project_orm)
            db_session.commit()
            AGENT_CACHE = Request.app.state.AGENT_CACHE  # 浅拷贝

            db_session.refresh(project_orm)

            return session_orm
    except Exception as e:
        # 如果数据库写入报错（比如唯一键冲突），回滚事务
        db_session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"项目创建新会话失败: {str(e)}",
        )


# 根据会话ID删除会话
@router.delete("/delete_session")
async def delete_session(
    session_id: int,
    request: Request,
    db_session: AsyncSession = Depends(get_db),
):
    session_orm = db_session.get(Session_Table, session_id)
    if session_orm is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    db_session.delete(session_orm)
    db_session.commit()
    return {"message": "会话删除成功"}
