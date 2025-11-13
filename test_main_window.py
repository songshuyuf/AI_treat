#!/usr/bin/env python3
import sys
import os

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

print(f"项目根目录: {project_root}")
print(f"Python路径: {sys.path[:3]}")

try:
    # 直接测试导入
    sys.path.insert(0, os.path.join(project_root, 'gui'))
    import gui.main_window

    print("✅ main_window 导入成功")

    from PyQt5.QtWidgets import QApplication

    app = QApplication(sys.argv)

    window = gui.main_window.MainWindow()
    print("✅ MainWindow 创建成功")
    window.show()
    print("✅ 窗口显示成功")

    sys.exit(app.exec_())

except Exception as e:
    print(f"❌ 错误: {e}")
    import traceback

    traceback.print_exc()
