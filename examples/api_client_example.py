# examples/api_client_example.py
"""
API客户端使用示例
展示如何通过HTTP API使用Brain Data Collection System
"""
import requests
import json
import time
import asyncio
import aiohttp
from datetime import datetime
from typing import Dict, Any, List


class BrainDataAPIClient:
    """Brain Data API客户端"""

    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url.rstrip('/')
        self.session = requests.Session()

    def health_check(self) -> Dict[str, Any]:
        """健康检查"""
        response = self.session.get(f"{self.base_url}/health")
        return response.json()

    def get_system_info(self) -> Dict[str, Any]:
        """获取系统信息"""
        response = self.session.get(f"{self.base_url}/system/info")
        return response.json()

    def create_session(self, session_data: Dict[str, Any]) -> Dict[str, Any]:
        """创建会话"""
        response = self.session.post(
            f"{self.base_url}/api/v1/sessions/",
            json=session_data
        )
        return response.json()

    def start_collection(self, collection_config: Dict[str, Any]) -> Dict[str, Any]:
        """启动数据收集"""
        response = self.session.post(
            f"{self.base_url}/api/v1/sessions/{collection_config['session_id']}/start",
            json=collection_config
        )
        return response.json()

    def stop_collection(self, session_id: str, data_type: str) -> Dict[str, Any]:
        """停止数据收集"""
        response = self.session.post(
            f"{self.base_url}/api/v1/sessions/{session_id}/stop",
            json={"data_type": data_type}
        )
        return response.json()

    def get_session_data(self, session_id: str, data_type: str = None) -> Dict[str, Any]:
        """获取会话数据"""
        url = f"{self.base_url}/api/v1/sessions/{session_id}/data"
        if data_type:
            url += f"?data_type={data_type}"

        response = self.session.get(url)
        return response.json()

    def request_analysis(self, analysis_request: Dict[str, Any]) -> Dict[str, Any]:
        """请求数据分析"""
        response = self.session.post(
            f"{self.base_url}/api/v1/analysis/",
            json=analysis_request
        )
        return response.json()

    def get_analysis_result(self, analysis_id: str) -> Dict[str, Any]:
        """获取分析结果"""
        response = self.session.get(
            f"{self.base_url}/api/v1/analysis/{analysis_id}"
        )
        return response.json()


def sync_api_example():
    """同步API使用示例"""
    print("=== 同步API使用示例 ===")

    client = BrainDataAPIClient()

    try:
        # 1. 健康检查
        print("1. 健康检查...")
        health = client.health_check()
        print(f"   系统状态: {health.get('status', 'unknown')}")

        # 2. 获取系统信息
        print("2. 获取系统信息...")
        system_info = client.get_system_info()
        print(f"   API版本: {system_info.get('api_version', 'unknown')}")

        # 3. 创建会话
        print("3. 创建会话...")
        session_id = f"api_example_{int(time.time())}"
        session_data = {
            "session_id": session_id,
            "participant_id": "participant_001",
            "experiment_name": "api_test",
            "metadata": {"source": "api_example"}
        }

        session_result = client.create_session(session_data)
        print(f"   会话创建结果: {session_result.get('success', False)}")

        # 4. 启动数据收集
        print("4. 启动数据收集...")
        collection_config = {
            "session_id": session_id,
            "data_types": ["eeg"],
            "duration_seconds": 10,
            "auto_save": True,
            "metadata": {"test": True}
        }

        start_result = client.start_collection(collection_config)
        print(f"   收集启动结果: {start_result.get('success', False)}")

        # 5. 等待收集完成
        print("5. 等待数据收集... (10秒)")
        time.sleep(10)

        # 6. 停止收集
        print("6. 停止数据收集...")
        stop_result = client.stop_collection(session_id, "eeg")
        print(f"   收集停止结果: {stop_result.get('success', False)}")

        # 7. 获取收集的数据
        print("7. 获取收集数据...")
        session_data = client.get_session_data(session_id, "eeg")
        data_count = len(session_data.get('data', []))
        print(f"   收集到 {data_count} 个数据包")

        # 8. 请求分析
        if data_count > 0:
            print("8. 请求数据分析...")
            analysis_request = {
                "session_id": session_id,
                "data_types": ["eeg"],
                "analysis_types": ["statistics", "frequency"],
                "parameters": {"window_size": 1000}
            }

            analysis_result = client.request_analysis(analysis_request)
            if analysis_result.get('success'):
                analysis_id = analysis_result.get('analysis_id')
                print(f"   分析ID: {analysis_id}")

                # 9. 获取分析结果
                print("9. 获取分析结果...")
                time.sleep(2)  # 等待分析完成

                result = client.get_analysis_result(analysis_id)
                if result.get('success'):
                    print(f"   分析完成，结果键: {list(result.get('results', {}).keys())}")
                else:
                    print(f"   分析失败: {result.get('error', 'unknown')}")

        print("同步API示例完成!")

    except requests.exceptions.ConnectionError:
        print("无法连接到API服务器，请确保服务器正在运行")
    except Exception as e:
        print(f"API示例执行出错: {e}")


async def async_api_example():
    """异步API使用示例"""
    print("\n=== 异步API使用示例 ===")

    async with aiohttp.ClientSession() as session:
        try:
            base_url = "http://localhost:8000"

            # 1. 健康检查
            print("1. 异步健康检查...")
            async with session.get(f"{base_url}/health") as response:
                health = await response.json()
                print(f"   系统状态: {health.get('status', 'unknown')}")

            # 2. 创建会话
            session_id = f"async_api_example_{int(time.time())}"
            session_data = {
                "session_id": session_id,
                "participant_id": "participant_002",
                "experiment_name": "async_api_test",
                "metadata": {"source": "async_api_example"}
            }

            print("2. 异步创建会话...")
            async with session.post(
                    f"{base_url}/api/v1/sessions/",
                    json=session_data
            ) as response:
                result = await response.json()
                print(f"   会话创建结果: {result.get('success', False)}")

            # 3. 并发启动多种数据收集
            print("3. 并发启动数据收集...")

            collection_configs = [
                {
                    "session_id": session_id,
                    "data_types": ["eeg"],
                    "duration_seconds": 5,
                    "metadata": {"type": "eeg_test"}
                },
                {
                    "session_id": session_id,
                    "data_types": ["audio"],
                    "duration_seconds": 5,
                    "metadata": {"type": "audio_test"}
                }
            ]

            # 并发启动收集任务
            start_tasks = []
            for config in collection_configs:
                task = session.post(
                    f"{base_url}/api/v1/sessions/{session_id}/start",
                    json=config
                )
                start_tasks.append(task)

            # 等待所有启动任务完成
            start_responses = await asyncio.gather(*start_tasks)
            for i, response in enumerate(start_responses):
                result = await response.json()
                data_type = collection_configs[i]["data_types"][0]
                print(f"   {data_type}收集启动: {result.get('success', False)}")

            # 4. 等待收集完成
            print("4. 等待数据收集完成...")
            await asyncio.sleep(6)

            # 5. 获取所有数据
            print("5. 获取收集数据...")
            async with session.get(
                    f"{base_url}/api/v1/sessions/{session_id}/data"
            ) as response:
                session_data = await response.json()

                if session_data.get('success'):
                    data = session_data.get('data', {})
                    for data_type, data_list in data.items():
                        print(f"   {data_type}: {len(data_list)} 个数据包")

            print("异步API示例完成!")

        except aiohttp.ClientConnectionError:
            print("无法连接到API服务器，请确保服务器正在运行")
        except Exception as e:
            print(f"异步API示例执行出错: {e}")


def websocket_example():
    """WebSocket实时数据示例"""
    print("\n=== WebSocket实时数据示例 ===")

    try:
        import websocket

        def on_message(ws, message):
            data = json.loads(message)
            print(f"收到实时数据: {data.get('data_type', 'unknown')} - "
                  f"{data.get('timestamp', 'no timestamp')}")

        def on_error(ws, error):
            print(f"WebSocket错误: {error}")

        def on_close(ws, close_status_code, close_msg):
            print("WebSocket连接关闭")

        def on_open(ws):
            print("WebSocket连接建立")
            # 订阅实时数据
            subscribe_msg = {
                "action": "subscribe",
                "session_id": "realtime_example",
                "data_types": ["eeg", "audio"]
            }
            ws.send(json.dumps(subscribe_msg))

        # 连接WebSocket
        ws_url = "ws://localhost:8000/ws"
        ws = websocket.WebSocketApp(
            ws_url,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close,
            on_open=on_open
        )

        print("连接WebSocket服务器...")
        ws.run_forever()

    except ImportError:
        print("需要安装websocket-client库: pip install websocket-client")
    except Exception as e:
        print(f"WebSocket示例执行出错: {e}")


if __name__ == "__main__":
    print("Brain Data Collection System - API客户端示例")
    print("=" * 60)

    # 运行同步示例
    sync_api_example()

    # 运行异步示例
    asyncio.run(async_api_example())

    # WebSocket示例（可选）
    # websocket_example()

    print("\n" + "=" * 60)
    print("API客户端示例完成!")
