"""VoxCPM2 语音合成器 - 优化版本"""
import os
import sys
import asyncio
import numpy as np
import soundfile as sf
from typing import List, Dict, Optional, Generator
from pathlib import Path

# 设置HuggingFace镜像
os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'
# 减少显存碎片，防止 OOM
os.environ['PYTORCH_CUDA_ALLOC_CONF'] = 'expandable_segments:True'
import torch
if torch.cuda.is_available():
    torch.backends.cudnn.benchmark = True  # 自动选最快算法

# 全局模型实例（避免重复加载）
_model_instance = None
_model_loaded = False
# 生成锁：VoxCPM2 内部 prompt cache 不是线程安全的，必须串行
import threading
_generate_lock = threading.Lock()
# 模型加载锁：防止并发加载
_model_load_lock = threading.Lock()

def is_model_loaded() -> bool:
    return _model_loaded

def get_model_instance():
    return _model_instance

def safe_generate(**kwargs):
    """线程安全的 generate 调用"""
    with _generate_lock:
        return _model_instance.generate(**kwargs)


class VoxCPMSynthesizer:
    """VoxCPM2 语音合成器（线程安全）"""

    def __init__(self, model_path: str = None, device: str = "cuda"):
        """初始化合成器

        Args:
            model_path: 模型路径
            device: 设备（cuda/cpu）
        """
        global _model_instance, _model_loaded

        # 确定模型路径（优先找打包目录，再回退用户目录）
        if model_path:
            self.model_path = model_path
        elif getattr(sys, 'frozen', False):
            self.model_path = os.path.join(sys._MEIPASS, "models", "OpenBMB", "VoxCPM2")
        else:
            self.model_path = os.path.expanduser("~/.cache/modelscope/hub/models/OpenBMB/VoxCPM2")
        self.device = device
        if not os.path.exists(self.model_path):
            raise FileNotFoundError(f"模型路径不存在: {self.model_path}")

        # 使用全局实例（避免重复加载，线程安全）
        with _model_load_lock:
            if not _model_loaded:
                self._load_model()
            else:
                self.model = _model_instance

    def _load_model(self):
        """加载模型（分步加载，避免双倍内存）"""
        global _model_instance, _model_loaded

        safetensors_mod = None
        _orig_load = None

        try:
            from voxcpm import VoxCPM
            import torch

            # ===== 内存优化：加载前释放缓存，降低碎片 =====
            torch.cuda.empty_cache()
            torch.cuda.set_per_process_memory_fraction(0.95)

            # ===== 内存优化：让 safetensors 直接加载到显存，跳过 CPU 中转 =====
            import safetensors.torch as safetensors_mod
            _orig_load = safetensors_mod.load_file
            def _cuda_load(path):
                return _orig_load(path, device='cuda')
            safetensors_mod.load_file = _cuda_load

            print(f"[INFO] 正在加载VoxCPM2模型...")
            print(f"[INFO] 模型路径: {self.model_path}")
            print(f"[INFO] 设备: {self.device}")

            self.model = VoxCPM(
                voxcpm_model_path=self.model_path,
                enable_denoiser=True,
                optimize=False,
                device=self.device
            )

            # 恢复原函数，不影响其他组件
            if safetensors_mod is not None and _orig_load is not None:
                safetensors_mod.load_file = _orig_load

            _model_instance = self.model
            _model_loaded = True

            print(f"[OK] VoxCPM2模型加载完成")

        except RuntimeError as e:
            if safetensors_mod is not None and _orig_load is not None:
                safetensors_mod.load_file = _orig_load
            if "out of memory" in str(e).lower():
                print(f"[ERROR] 显存不足，尝试回退到 CPU 加载（较慢但稳定）...")
                torch.cuda.empty_cache()
                try:
                    self.device = 'cpu'
                    self.model = VoxCPM(
                        voxcpm_model_path=self.model_path,
                        enable_denoiser=True,
                        optimize=False,
                        device='cpu'
                    )
                    _model_instance = self.model
                    _model_loaded = True
                    print(f"[OK] VoxCPM2模型 CPU 模式加载完成（推理会较慢）")
                    return
                except Exception as cpu_e:
                    print(f"[ERROR] CPU 模式也加载失败: {str(cpu_e)}")
                print(f"[HINT] 可尝试关闭其他占用显存的程序后重启")
            raise
        except Exception as e:
            if safetensors_mod is not None and _orig_load is not None:
                safetensors_mod.load_file = _orig_load
            print(f"[ERROR] 加载VoxCPM2模型失败: {str(e)}")
            raise

    def synthesize(
        self,
        text: str,
        output_path: str,
        speed: float = 1.0,
        normalize: bool = False
    ) -> bool:
        """合成语音

        Args:
            text: 要合成的文本
            output_path: 输出文件路径
            normalize: 是否进行文本规范化

        Returns:
            是否成功
        """
        try:
            # 确保输出目录存在
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)

            # 调用VoxCPM生成语音（使用线程安全锁）
            with _generate_lock:
                audio = self.model.generate(
                    text=text,
                    normalize=normalize
                )

            # 保存音频（48kHz采样率）
            if isinstance(audio, np.ndarray):
                sf.write(output_path, audio, 48000)
            else:
                # 如果是torch张量
                import torchaudio
                torchaudio.save(output_path, audio.unsqueeze(0), 48000)

            return os.path.exists(output_path)

        except Exception as e:
            print(f"[ERROR] VoxCPM2 TTS失败: {str(e)}")
            import traceback
            traceback.print_exc()
            return False

    def synthesize_streaming(
        self,
        text: str,
        normalize: bool = False
    ) -> Generator[np.ndarray, None, None]:
        """流式合成语音

        Args:
            text: 要合成的文本
            normalize: 是否进行文本规范化

        Yields:
            音频块（numpy数组）
        """
        try:
            with _generate_lock:
                for audio_chunk in self.model.generate(
                    text=text,
                    normalize=normalize,
                    streaming=True
                ):
                    yield audio_chunk

        except Exception as e:
            print(f"[ERROR] VoxCPM2 流式TTS失败: {str(e)}")
            return

    def clone(
        self,
        text: str,
        reference_audio: str,
        output_path: str,
        normalize: bool = False
    ) -> bool:
        """声音克隆

        Args:
            text: 要合成的文本
            reference_audio: 参考音频文件路径
            output_path: 输出文件路径
            normalize: 是否进行文本规范化

        Returns:
            是否成功
        """
        try:
            # 确保输出目录存在
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)

            # 检查参考音频是否存在
            if not os.path.exists(reference_audio):
                print(f"[ERROR] 参考音频文件不存在: {reference_audio}")
                return False

            # 调用VoxCPM克隆（使用线程安全锁）
            with _generate_lock:
                audio = self.model.generate(
                    text=text,
                    reference_wav_path=reference_audio,
                    normalize=normalize
                )

            # 保存音频（48kHz采样率）
            if isinstance(audio, np.ndarray):
                sf.write(output_path, audio, 48000)
            else:
                import torchaudio
                torchaudio.save(output_path, audio.unsqueeze(0), 48000)

            return os.path.exists(output_path)

        except Exception as e:
            print(f"[ERROR] VoxCPM2 克隆失败: {str(e)}")
            import traceback
            traceback.print_exc()
            return False

    def synthesize_with_prompt(
        self,
        text: str,
        prompt_audio: str,
        prompt_text: str,
        output_path: str,
        normalize: bool = False
    ) -> bool:
        """使用提示音频合成语音（续说模式）

        Args:
            text: 要合成的文本
            prompt_audio: 提示音频文件路径
            prompt_text: 提示音频对应的文本
            output_path: 输出文件路径
            normalize: 是否进行文本规范化

        Returns:
            是否成功
        """
        try:
            # 确保输出目录存在
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)

            # 检查提示音频是否存在
            if not os.path.exists(prompt_audio):
                print(f"[ERROR] 提示音频文件不存在: {prompt_audio}")
                return False

            # 调用VoxCPM（使用线程安全锁）
            with _generate_lock:
                audio = self.model.generate(
                    text=text,
                    prompt_wav_path=prompt_audio,
                    prompt_text=prompt_text,
                    normalize=normalize
                )

            # 保存音频（48kHz采样率）
            if isinstance(audio, np.ndarray):
                sf.write(output_path, audio, 48000)
            else:
                import torchaudio
                torchaudio.save(output_path, audio.unsqueeze(0), 48000)

            return os.path.exists(output_path)

        except Exception as e:
            print(f"[ERROR] VoxCPM2 提示合成失败: {str(e)}")
            import traceback
            traceback.print_exc()
            return False

    async def synthesize_async(
        self,
        text: str,
        output_path: str,
        normalize: bool = False
    ) -> bool:
        """异步合成语音"""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None,
            self.synthesize,
            text,
            output_path,
            1.0,
            normalize
        )

    def is_available(self) -> bool:
        """检查VoxCPM2是否可用"""
        return _model_loaded


# 全局实例
_synthesizer = None
_synthesizer_lock = None


def get_synthesizer() -> Optional[VoxCPMSynthesizer]:
    """获取VoxCPM2合成器实例（线程安全单例模式）"""
    global _synthesizer, _synthesizer_lock

    if _synthesizer_lock is None:
        import threading
        _synthesizer_lock = threading.Lock()

    if _synthesizer is not None:
        return _synthesizer

    with _synthesizer_lock:
        if _synthesizer is not None:
            return _synthesizer
        try:
            from ..config import config
            _synthesizer = VoxCPMSynthesizer(device=config.cuda_device)
        except Exception as e:
            print(f"[ERROR] 初始化VoxCPM2失败: {str(e)}")
            return None

    return _synthesizer
