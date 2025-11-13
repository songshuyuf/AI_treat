#!/usr/bin/env python3
"""
基础使用示例
演示系统的基本功能：会话创建、数据采集、存储和分析
"""

import sys
import os
import time
from datetime import datetime

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# 使用绝对导入
from ..utils.config_manager import ConfigManager
from ..core.session_manager import SessionManager
from ..data.storage_manager import StorageManager
from ..data.analysis_tools import DataAnalysisTools


def main():
    """基础示例主函数"""
    print("=== Brain Data Collection System - 基础使用示例 ===\n")

    try:
        # 1. 初始化系统组件
        print("1. 初始化系统组件...")
        config_manager = ConfigManager()
        session_manager = SessionManager()
        storage_manager = StorageManager()

        print("   ✓ 配置管理器初始化完成")
        print("   ✓ 会话管理器初始化完成")
        print("   ✓ 存储管理器初始化完成\n")

        # 2. 创建测试会话
        print("2. 创建测试会话...")
        session_id = session_manager.create_session(
            participant_id=f"demo_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            experiment_name="基础功能演示"
        )
        print(f"   ✓ 会话创建成功，ID: {session_id}\n")

        # 3. 模拟数据采集
        print("3. 模拟数据采集...")
        session_manager.start_session(session_id)

        # 模拟5秒钟的数据采集
        for i in range(5):
            # 这里应该是真实的设备数据采集
            # 现在使用模拟数据
            print(f"   采集第 {i + 1} 秒数据...")
            time.sleep(1)

        print("   ✓ 数据采集完成\n")

        # 4. 结束会话
        print("4. 结束会话...")
        session_data = session_manager.end_session(session_id)
        print(f"   ✓ 会话已结束，数据量: {len(getattr(session_data, 'eeg_data', []))} 个EEG数据点\n")

        # 5. 保存数据
        print("5. 保存数据...")
        if session_data:
            saved_id = storage_manager.save_session_data(session_data)
            print(f"   ✓ 数据保存成功，保存ID: {saved_id}\n")

        # 6. 数据分析（如果有数据）
        if hasattr(session_data, 'eeg_data') and session_data.eeg_data:
            print("6. 基础数据分析...")
            analyzer = DataAnalysisTools()

            # 生成统计报告
            stats = analyzer.calculate_session_statistics(session_data)
            print(f"   会话持续时间: {stats.get('duration_seconds', 0):.1f} 秒")
            print(f"   数据类型: {stats.get('data_types', [])}")
            print("   ✓ 分析完成\n")

        print("=== 示例运行完成 ===")
        print("数据已保存到 data/ 目录")
        print("您可以使用GUI界面查看保存的数据")

    except Exception as e:
        print(f"示例运行失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
