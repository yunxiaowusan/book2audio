"""共享锁模块 - 避免循环导入"""
import threading

# voice_map.json 文件锁
voice_map_lock = threading.Lock()
