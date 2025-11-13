#!/usr/bin/env python3
"""
API服务主模块
"""

import sys
import os

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

try:
    from fastapi import FastAPI, HTTPException
    from fastapi.middleware.cors import CORSMiddleware
    import uvicorn
    import logging

    # 使用绝对导入
    from utils.config_manager import ConfigManager

    # 创建FastAPI应用
    app = FastAPI(
        title="Brain Data Collection API",
        description="多模态脑数据采集系统API",
        version="1.0.0"
    )

    # 添加CORS中间件
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


    @app.get("/")
    async def root():
        """根路径"""
        return {
            "message": "Brain Data Collection API",
            "version": "1.0.0",
            "status": "running"
        }


    @app.get("/health")
    async def health_check():
        """健康检查"""
        return {"status": "healthy"}


    def run_server():
        """运行API服务器"""
        try:
            config_manager = ConfigManager()
            api_config = config_manager.get_api_config()

            host = api_config.get('host', 'localhost')
            port = api_config.get('port', 8000)

            print(f"启动API服务器: http://{host}:{port}")
            print("API文档地址: http://{host}:{port}/docs")

            uvicorn.run(
                app,
                host=host,
                port=port,
                log_level="info"
            )

        except Exception as e:
            print(f"API服务器启动失败: {e}")
            import traceback
            traceback.print_exc()

except ImportError as e:
    print(f"导入失败: {e}")


    def run_server():
        print("FastAPI 未安装，请运行: pip install fastapi uvicorn")

if __name__ == "__main__":
    run_server()
