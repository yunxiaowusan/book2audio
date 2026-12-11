"""音频合并器：合并段落 WAV → 章节 WAV

设计要点：
- 统一使用 48000Hz / Mono（voxcpm 固定输出）
- 用 ffmpeg concat demuxer + list 文件（性能优于逐段 read/write）
- 静音文件预生成、按需缓存
- 段落间停顿用独立静音文件（避免采样率转换）
"""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import List, Optional

from ..config import ROOT_DIR


FFMPEG_PATH = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE_PATH = shutil.which("ffprobe") or "ffprobe"

# 章节段落间停顿常量（毫秒）
PAUSE_DEFAULT_MS = 300
SAMPLE_RATE = 48000


# ── 静音文件预生成与缓存 ──

_silence_dir: Optional[Path] = None


def _silence_dir_path() -> Path:
    global _silence_dir
    if _silence_dir is None:
        _silence_dir = ROOT_DIR / "zhongzi" / "silence"
        _silence_dir.mkdir(parents=True, exist_ok=True)
    return _silence_dir


def get_silence_path(duration_ms: int) -> str:
    """获取预生成静音文件路径（按 100ms 步长缓存）

    Args:
        duration_ms: 静音时长（毫秒），100-3000 范围

    Returns:
        静音文件绝对路径
    """
    rounded = max(100, min(3000, round(duration_ms / 100) * 100))
    path = _silence_dir_path() / f"silence_{rounded}.wav"
    if path.exists():
        return str(path)

    # 生成
    duration_sec = rounded / 1000.0
    cmd = [
        FFMPEG_PATH, "-y",
        "-f", "lavfi",
        "-i", f"anullsrc=r={SAMPLE_RATE}:cl=mono",
        "-t", str(duration_sec),
        "-c:a", "pcm_s16le",
        str(path),
    ]
    try:
        subprocess.run(cmd, capture_output=True, check=True)
    except subprocess.CalledProcessError as e:
        print(f"[ERROR] 生成静音文件失败: {e.stderr.decode('utf-8', errors='replace')[:300]}")
        return ""
    return str(path)


# ── 音频合并 ──

def merge_chapter(
    segments_with_pauses: List[str],
    output_path: str,
) -> bool:
    """合并段落音频（含停顿）为一个章节 WAV

    Args:
        segments_with_pauses: 已含停顿的音频文件路径列表
            （调用方负责按"段落 + pause_after"组装好）
        output_path: 合并后的输出路径

    Returns:
        是否成功
    """
    if not segments_with_pauses:
        print("[ERROR] 没有音频文件可合并")
        return False

    # 过滤不存在的文件
    valid = [p for p in segments_with_pauses if p and os.path.exists(p)]
    if not valid:
        print("[ERROR] 没有有效的音频文件")
        return False

    # 合并前删旧文件
    if os.path.exists(output_path):
        try:
            os.unlink(output_path)
        except OSError:
            pass

    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    # 写 list 文件
    fd, list_file = tempfile.mkstemp(suffix=".txt", prefix="concat_")
    os.close(fd)
    try:
        with open(list_file, "w", encoding="utf-8") as f:
            for p in valid:
                # 路径里的单引号要转义（ffmpeg concat 协议）
                escaped = p.replace("'", "'\\''")
                f.write(f"file '{escaped}'\n")

        cmd = [
            FFMPEG_PATH, "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", list_file,
            "-c:a", "pcm_s16le",
            output_path,
        ]
        result = subprocess.run(cmd, capture_output=True)
        if result.returncode != 0:
            print(f"[ERROR] ffmpeg 合并失败: {result.stderr.decode('utf-8', errors='replace')[:500]}")
            return False
        return True
    finally:
        try:
            os.unlink(list_file)
        except OSError:
            pass


def merge_chapters(
    chapter_paths: List[str],
    output_path: str,
    chapter_pause_ms: int = 2000,
) -> str:
    """合并多个章节音频（含章节间停顿）为一个完整音频

    兼容原 audio_merger.AudioMerger.merge_chapters 接口。
    """
    valid = [p for p in chapter_paths if p and os.path.exists(p)]
    if not valid:
        raise ValueError("没有有效的章节音频文件")

    # 章节间停顿（用 2000ms 预生成静音）
    chapter_silence = get_silence_path(chapter_pause_ms) if chapter_pause_ms > 0 else None

    paths = []
    for i, p in enumerate(valid):
        if i > 0 and chapter_silence:
            paths.append(chapter_silence)
        paths.append(p)

    if not merge_chapter(paths, output_path):
        raise RuntimeError("章节合并失败")
    return output_path

    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    # 写 list 文件
    fd, list_file = tempfile.mkstemp(suffix=".txt", prefix="concat_")
    os.close(fd)
    try:
        with open(list_file, "w", encoding="utf-8") as f:
            for p in valid:
                # 路径里的单引号要转义（ffmpeg concat 协议）
                escaped = p.replace("'", "'\\''")
                f.write(f"file '{escaped}'\n")

        cmd = [
            FFMPEG_PATH, "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", list_file,
            "-c:a", "pcm_s16le",
            output_path,
        ]
        result = subprocess.run(cmd, capture_output=True)
        if result.returncode != 0:
            print(f"[ERROR] ffmpeg 合并失败: {result.stderr.decode('utf-8', errors='replace')[:500]}")
            return False
        return True
    finally:
        try:
            os.unlink(list_file)
        except OSError:
            pass


def assemble_segments_with_pauses(
    audio_dir: Path,
    segments: List[dict],
) -> List[str]:
    """根据 segments 列表组装"音频 + 停顿"的路径列表

    Args:
        audio_dir: 段落音频目录（含 segment_NNNN.wav）
        segments: 段落 dict 列表（含 type, pause_after）

    Returns:
        路径列表（段落 + 停顿）
    """
    paths = []
    for i, seg in enumerate(segments):
        if seg.get("type") == "pause":
            # 单独的 pause 段落（极少用，正常用 pause_after）
            duration_ms = seg.get("duration", 2000)
            silence = get_silence_path(duration_ms)
            if silence:
                paths.append(silence)
            continue

        seg_file = audio_dir / f"segment_{i:04d}.wav"
        if seg_file.exists():
            paths.append(str(seg_file))
        else:
            # 段落文件缺失时，插入一个短停顿（避免硬切）
            silence = get_silence_path(500)
            if silence:
                paths.append(silence)

        # 段间停顿
        if i < len(segments) - 1:
            pause_ms = seg.get("pause_after", 300)
            if pause_ms > 0:
                silence = get_silence_path(pause_ms)
                if silence:
                    paths.append(silence)
    return paths


# ── 工具函数 ──

def get_audio_duration(audio_path: str) -> float:
    """获取音频时长（秒）"""
    if not os.path.exists(audio_path):
        return 0.0
    try:
        result = subprocess.run(
            [FFPROBE_PATH, "-v", "error",
             "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1",
             audio_path],
            capture_output=True, text=True, timeout=10,
        )
        return float(result.stdout.strip())
    except Exception:
        return 0.0


# ── 兼容旧 API（让 routers/tts.py 还能跑） ──

def merge_audio_files(audio_files: List[str], output_path: str) -> bool:
    """兼容旧 API：直接合并一组音频文件"""
    return merge_chapter(audio_files, output_path)
