# workers/video_worker.py
import time
import threading
import cv2
import numpy as np
from typing import Dict, Any, Optional
from queue import Queue

from .base_worker import BaseWorker, WorkerState
from ..config import DataSettings


class VideoWorker(BaseWorker):
    """视频采集工作器"""

    def __init__(self):
        super().__init__("Video")

        # 视频参数
        self.fps = DataSettings.VIDEO_FPS
        self.width = 1920
        self.height = 1080

        # 视频捕获
        self.cap: Optional[cv2.VideoCapture] = None
        self.frame_queue = Queue(maxsize=30)  # 缓存30帧

        # 设备信息
        self.device_id = 0
        self.codec = cv2.VideoWriter_fourcc(*'XVID')

        # 统计信息
        self.frames_captured = 0
        self.dropped_frames = 0

    def initialize_device(self) -> bool:
        """初始化视频设备"""
        try:
            self._change_state(WorkerState.INITIALIZING)

            # 打开摄像头
            self.cap = cv2.VideoCapture(self.device_id)

            if not self.cap.isOpened():
                self._emit_error("无法打开摄像头")
                return False

            # 设置视频参数
            self.cap.set(cv2.CAP_PROP_FPS, self.fps)
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)

            # 获取实际参数
            actual_fps = self.cap.get(cv2.CAP_PROP_FPS)
            actual_width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            actual_height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

            self._emit_status(
                fps=actual_fps,
                width=actual_width,
                height=actual_height,
                device_id=self.device_id,
                message="视频设备已连接"
            )

            self.device_connected.emit(self.device_name)
            self._change_state(WorkerState.READY)

            return True

        except Exception as e:
            self._emit_error(f"视频设备初始化失败: {str(e)}")
            return False

    def start_recording(self) -> bool:
        """开始视频记录"""
        if self.state != WorkerState.READY:
            self._emit_error("视频设备未就绪")
            return False

        try:
            self.is_recording = True
            self.frames_captured = 0
            self.dropped_frames = 0
            self.start_time = time.time()
            self.stop_event.clear()

            # 启动捕获线程
            self.recording_thread = threading.Thread(target=self._capture_loop)
            self.recording_thread.daemon = True
            self.recording_thread.start()

            self._change_state(WorkerState.RECORDING)
            self._emit_status(message="视频记录已开始")

            return True

        except Exception as e:
            self._emit_error(f"视频记录启动失败: {str(e)}")
            return False

    def stop_recording(self) -> bool:
        """停止视频记录"""
        if not self.is_recording:
            return True

        try:
            self._change_state(WorkerState.STOPPING)
            self.is_recording = False
            self.stop_event.set()

            # 等待捕获线程结束
            if self.recording_thread and self.recording_thread.is_alive():
                self.recording_thread.join(timeout=2)

            # 清空帧队列
            while not self.frame_queue.empty():
                try:
                    self.frame_queue.get_nowait()
                except:
                    break

            self._change_state(WorkerState.READY)
            self._emit_status(message="视频记录已停止")

            return True

        except Exception as e:
            self._emit_error(f"视频记录停止失败: {str(e)}")
            return False

    def _capture_loop(self):
        """视频捕获循环"""
        frame_interval = 1.0 / self.fps
        next_frame_time = time.time()

        while self.is_recording and not self.stop_event.is_set():
            try:
                current_time = time.time()

                # 控制帧率
                if current_time < next_frame_time:
                    time.sleep(next_frame_time - current_time)
                    continue

                # 捕获帧
                ret, frame = self.cap.read()

                if not ret:
                    self._emit_error("视频帧读取失败")
                    break

                # 添加时间戳
                timestamp = time.time()

                # 尝试将帧加入队列
                if self.frame_queue.full():
                    # 队列满了，丢弃最老的帧
                    try:
                        self.frame_queue.get_nowait()
                        self.dropped_frames += 1
                    except:
                        pass

                try:
                    self.frame_queue.put({
                        'frame': frame,
                        'timestamp': timestamp,
                        'frame_number': self.frames_captured
                    }, block=False)
                except:
                    self.dropped_frames += 1

                # 发射数据
                self.data_ready.emit('video', {
                    'frame': frame,
                    'timestamp': timestamp,
                    'frame_number': self.frames_captured,
                    'width': frame.shape[1],
                    'height': frame.shape[0]
                })

                self.frames_captured += 1
                next_frame_time += frame_interval

                # 定期更新状态
                if self.frames_captured % (self.fps * 5) == 0:  # 每5秒
                    actual_fps = self.frames_captured / (time.time() - self.start_time)
                    self._emit_status(
                        message=f"已捕获{self.frames_captured}帧",
                        actual_fps=actual_fps,
                        dropped_frames=self.dropped_frames
                    )

            except Exception as e:
                if self.is_recording:
                    self._emit_error(f"视频捕获错误: {str(e)}")
                break

    def get_latest_frame(self) -> Optional[np.ndarray]:
        """获取最新的帧"""
        if self.frame_queue.empty():
            return None

        try:
            latest_frame_data = self.frame_queue.get_nowait()
            return latest_frame_data['frame']
        except:
            return None

    def get_capture_statistics(self) -> Dict[str, Any]:
        """获取捕获统计信息"""
        if not self.is_recording or self.frames_captured == 0:
            return {}

        duration = time.time() - self.start_time
        actual_fps = self.frames_captured / duration if duration > 0 else 0
        drop_rate = self.dropped_frames / self.frames_captured if self.frames_captured > 0 else 0

        return {
            'frames_captured': self.frames_captured,
            'dropped_frames': self.dropped_frames,
            'drop_rate_percent': drop_rate * 100,
            'actual_fps': actual_fps,
            'target_fps': self.fps,
            'duration_seconds': duration
        }

    def get_device_info(self) -> Dict[str, Any]:
        """获取视频设备信息"""
        info = {
            'device_type': 'Video',
            'device_name': self.device_name,
            'device_id': self.device_id,
            'fps': self.fps,
            'width': self.width,
            'height': self.height
        }

        if self.cap and self.cap.isOpened():
            info.update({
                'actual_fps': self.cap.get(cv2.CAP_PROP_FPS),
                'actual_width': int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                'actual_height': int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                'backend': self.cap.getBackendName()
            })

        # 添加统计信息
        stats = self.get_capture_statistics()
        if stats:
            info['statistics'] = stats

        return info

    def cleanup(self):
        """清理视频资源"""
        if self.is_recording:
            self.stop_recording()

        if self.cap:
            self.cap.release()
            self.cap = None

        # 清空队列
        while not self.frame_queue.empty():
            try:
                self.frame_queue.get_nowait()
            except:
                break

        self.device_disconnected.emit(self.device_name)
        self._change_state(WorkerState.IDLE)
