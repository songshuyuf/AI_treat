# api/routes/session.py
"""
会话管理路由
"""
from fastapi import APIRouter, HTTPException, Depends
from typing import List, Dict, Any, Optional
from datetime import datetime
import uuid

from ..models import SessionModel, StatusResponse
from .base import create_response, handle_route_error
from ...utils.logger import get_logger
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

logger = get_logger("SessionRoute")

router = APIRouter()

# 临时存储会话数据（生产环境中应该使用数据库）
sessions_storage = {}


@router.post("/", response_model=StatusResponse)
async def create_session(session: SessionModel):
    """创建新会话"""
    try:
        # 检查会话ID是否已存在
        if session.session_id in sessions_storage:
            raise HTTPException(status_code=400, detail=f"会话ID已存在: {session.session_id}")

        # 存储会话
        session_data = session.dict()
        session_data['created_at'] = datetime.now()
        sessions_storage[session.session_id] = session_data

        logger.info(f"创建会话: {session.session_id}")

        return create_response(
            success=True,
            message="会话创建成功",
            data={"session_id": session.session_id}
        )

    except Exception as e:
        handle_route_error(e, "创建会话失败")


@router.get("/", response_model=Dict[str, Any])
async def list_sessions(skip: int = 0, limit: int = 100):
    """获取会话列表"""
    try:
        sessions_list = list(sessions_storage.values())[skip:skip + limit]

        return create_response(
            success=True,
            message=f"获取到 {len(sessions_list)} 个会话",
            data={
                "sessions": sessions_list,
                "total": len(sessions_storage),
                "skip": skip,
                "limit": limit
            }
        )

    except Exception as e:
        handle_route_error(e, "获取会话列表失败")


@router.get("/{session_id}", response_model=Dict[str, Any])
async def get_session(session_id: str):
    """获取特定会话信息"""
    try:
        if session_id not in sessions_storage:
            raise HTTPException(status_code=404, detail=f"会话不存在: {session_id}")

        session_data = sessions_storage[session_id]

        return create_response(
            success=True,
            message="获取会话信息成功",
            data=session_data
        )

    except Exception as e:
        handle_route_error(e, f"获取会话信息失败: {session_id}")


@router.put("/{session_id}/status")
async def update_session_status(session_id: str, status: str):
    """更新会话状态"""
    try:
        if session_id not in sessions_storage:
            raise HTTPException(status_code=404, detail=f"会话不存在: {session_id}")

        valid_statuses = ['active', 'paused', 'completed', 'failed']
        if status not in valid_statuses:
            raise HTTPException(status_code=400, detail=f"无效状态，必须是: {valid_statuses}")

        sessions_storage[session_id]['status'] = status
        sessions_storage[session_id]['updated_at'] = datetime.now()

        logger.info(f"更新会话状态: {session_id} -> {status}")

        return create_response(
            success=True,
            message=f"会话状态已更新为: {status}",
            data={"session_id": session_id, "status": status}
        )

    except Exception as e:
        handle_route_error(e, f"更新会话状态失败: {session_id}")


@router.delete("/{session_id}")
async def delete_session(session_id: str):
    """删除会话"""
    try:
        if session_id not in sessions_storage:
            raise HTTPException(status_code=404, detail=f"会话不存在: {session_id}")

        del sessions_storage[session_id]

        logger.info(f"删除会话: {session_id}")

        return create_response(
            success=True,
            message="会话删除成功",
            data={"session_id": session_id}
        )

    except Exception as e:
        handle_route_error(e, f"删除会话失败: {session_id}")


# 创建路由实例
session_router = router
