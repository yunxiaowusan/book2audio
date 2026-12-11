"""用 VoxCPM2 本地模型将缺失音色的 sample 音频克隆为统一文本的参考音频"""
import os, sys, json, time, requests, tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
RAW_DIR = PROJECT_ROOT / "zhongzi" / "raw"
CLONE_DIR = PROJECT_ROOT / "zhongzi" / "clone"
TARGET_TEXT = "清晨的阳光穿过古老的窗棂，洒在青石板上，微风轻拂过庭院里的桂花树，带来淡淡的花香。"


def main():
    # 加载 voice_map 中缺失的音色
    with open(CLONE_DIR / "voice_map.json", "r", encoding="utf-8") as f:
        vm = json.load(f)
    targets = {vid: info for vid, info in vm.items()
               if vid.startswith("moss_audio_") or vid.startswith("ttv-voice-")}

    # 加载 raw voice list 获取 sample URL
    with open(CLONE_DIR / "voice_list_raw.json", "r", encoding="utf-8") as f:
        raw = json.load(f)
    raw_list = raw["data"]["voice_list"]
    name_url_map = {}
    for v in raw_list:
        name_url_map[v["voice_name"]] = v.get("sample_audio", "")

    # 匹配 target -> url
    jobs = []
    for vid, info in targets.items():
        url = name_url_map.get(info["name"], "")
        if url:
            jobs.append((vid, url))

    print(f"需要克隆: {len(jobs)} 个音色")
    if not jobs:
        print("无缺失音色")
        return

    # 加载 VoxCPM2 模型
    print("正在加载 VoxCPM2 模型...")
    sys.path.insert(0, str(PROJECT_ROOT))
    from backend.tts.voxcpm_synthesizer import get_synthesizer
    synth = get_synthesizer()
    if synth is None:
        print("[ERROR] VoxCPM2 模型加载失败")
        sys.exit(1)
    print("[OK] 模型已加载")

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    success = 0
    failed = []

    for i, (vid, url) in enumerate(jobs, 1):
        output_path = CLONE_DIR / f"{vid}.wav"
        if output_path.exists() and output_path.stat().st_size > 1000:
            print(f"[{i}/{len(jobs)}] {vid} - 已存在，跳过")
            success += 1
            continue

        # 下载 sample 音频
        sample_path = RAW_DIR / f"{vid}_sample.wav"
        if not sample_path.exists():
            try:
                print(f"[{i}/{len(jobs)}] {vid} - 下载样本...", end="", flush=True)
                resp = requests.get(url, timeout=30)
                resp.raise_for_status()
                sample_path.write_bytes(resp.content)
                print(f" OK ({len(resp.content) / 1024:.0f}KB)")
            except Exception as e:
                print(f" FAILED: {e}")
                failed.append(vid)
                continue
        else:
            print(f"[{i}/{len(jobs)}] {vid} - 样本已下载")

        # 用 VoxCPM2 克隆
        try:
            print(f"        克隆中...", end="", flush=True)
            t0 = time.time()
            import soundfile as sf
            audio = synth.model.generate(
                text=TARGET_TEXT,
                reference_wav_path=str(sample_path),
                cfg_value=3.0,
                normalize=True,
                retry_badcase_ratio_threshold=1.5,
                inference_timesteps=10
            )
            sf.write(str(output_path), audio, 48000)
            t1 = time.time()
            print(f" OK ({t1 - t0:.1f}s, {len(audio) / 48000:.1f}s)")
            success += 1
        except Exception as e:
            print(f" FAILED: {e}")
            failed.append(vid)

    print(f"\n完成: {success}/{len(jobs)}, 失败: {len(failed)}")
    if failed:
        print("失败列表:")
        for v in failed:
            print(f"  {v}")


if __name__ == "__main__":
    main()
