#!/usr/bin/env python3
import sys
import os

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

try:
    from PyQt5.QtWidgets import QApplication, QMainWindow, QLabel, QVBoxLayout, QWidget


    class SimpleMainWindow(QMainWindow):
        def __init__(self):
            super().__init__()
            self.setWindowTitle("Brain Data Collection System - 测试")
            self.setGeometry(300, 300, 800, 600)

            central_widget = QWidget()
            self.setCentralWidget(central_widget)

            layout = QVBoxLayout(central_widget)
            layout.addWidget(QLabel("Brain Data Collection System"))
            layout.addWidget(QLabel("GUI 测试成功！"))
            layout.addWidget(QLabel("项目路径: " + project_root))


    if __name__ == "__main__":
        app = QApplication(sys.argv)
        window = SimpleMainWindow()
        window.show()
        sys.exit(app.exec_())

except ImportError as e:
    print(f"PyQt5 导入失败: {e}")
