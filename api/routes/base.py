# api/routes/base.py
"""
基础路由功能
"""
from fastapi import APIRouter, HTTPException, Depends
from typing import Dict, Any, Optional
import logging

from ...utils.logger import get_logger

logger = get_logger("BaseRoute")


def create_response(success: bool = True, message: str = "", data: Any = None, error: str = None) -> Dict[str, Any]:
    """创建标准响应格式"""
    response = {
        "success": success,
        "message": message
    }

    if data is not None:
        response["data"] = data

    if error:
        response["error"] = error

    return response


def handle_route_error(e: Exception, context: str = ""):
    """处理路由错误"""
    error_msg = f"{context}: {str(e)}" if context else str(e)
    logger.error(error_msg, exc_info=True)
    raise HTTPException(status_code=500, detail=error_msg)
