"""
音色音量对齐脚本
将所有 zhongzi/5sbanben/ 中的参考音频调整到统一的平均 RMS 水平
"""
import soundfile as sf
import numpy as np
from pathlib import Path

VOICE_DIR = Path(__file__).parent / "zhongzi" / "5sbanben"
TARGET_RMS = 0.0895  # 当前 78 个参考音频的平均 RMS


def normalize_file(path: Path, target_rms: float = TARGET_RMS):
    audio, sr = sf.read(str(path))
    if len(audio) == 0:
        return
    rms = float(np.sqrt(np.mean(audio.astype(np.float64) ** 2)))
    if rms < 1e-8:
        print(f"  {path.name}: RMS≈0，跳过")
        return
    gain = target_rms / rms
    # 限制极端调整
    gain = max(0.3, min(3.0, gain))
    adjusted = audio * gain
    sf.write(str(path), adjusted, sr)
    print(f"  {path.name}: RMS {rms:.4f} → {target_rms:.4f} (gain={gain:.2f}x)")


def main():
    wavs = sorted(VOICE_DIR.glob("*.wav"))
    if not wavs:
        print("未找到音频文件")
        return
    print(f"对齐 {len(wavs)} 个音色文件到目标 RMS={TARGET_RMS:.4f}...")
    for w in wavs:
        normalize_file(w)
    print(f"完成！")


if __name__ == "__main__":
    main()
