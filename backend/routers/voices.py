"""音色管理路由"""
import os
import json
import tempfile
from fastapi import APIRouter, HTTPException, Body, Depends, Header, Query
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
from typing import Optional
from pydantic import BaseModel

from ..config import ROOT_DIR
from ..storage.db_store import store
from ..auth.dependencies import get_current_user, UserInfo

router = APIRouter(tags=["voices"])


class VoicePreviewRequest(BaseModel):
    text: Optional[str] = None


async def get_current_user_or_internal_key(
    x_internal_key: Optional[str] = Header(None),
    authorization: Optional[str] = Header(None),
) -> Optional[UserInfo]:
    """允许通过内部 API key 或用户 JWT 认证"""
    if x_internal_key:
        return None
    if authorization and authorization.startswith('Bearer '):
        token = authorization[7:]
        from ..auth.jwt import verify_access_token
        user_id = verify_access_token(token)
        if user_id:
            from ..auth import django_client
            # 实时回源 Django（不缓存）；profile 接口不过滤 is_active，需显式校验
            user_data = await run_in_threadpool(django_client.get_user_profile, user_id)
            if user_data and user_data.get("is_active", True):
                from ..auth.dependencies import _user_from_dict
                return _user_from_dict(user_data)
    raise HTTPException(status_code=401, detail="需要认证")


@router.get("/voices")
async def get_voices(
    category: Optional[str] = Query(None, description="筛选 category（narration/dialogue/general）"),
    user: UserInfo = Depends(get_current_user),
):
    """获取音色列表（按 category + 标签筛选）

    只返回系统预设音色和当前用户创建的自定义音色。
    """
    voice_map_file = ROOT_DIR / "zhongzi" / "clone" / "voice_map.json"
    user_voices = store.list_voices(owner_id=user.id)
    user_voice_ids = {v["voice_id"] for v in user_voices}

    if not voice_map_file.exists():
        voices = []
        for v in user_voices:
            v_cat = "narration" if v.get("voice_type") == "narration" else "general"
            if category and v_cat != category:
                continue
            voices.append({
                "id": v["voice_id"],
                "name": v["name"],
                "description": v.get("description", ""),
                "tags": v.get("tags", []),
                "gender": "female" if v.get("gender") == 0 else "male" if v.get("gender") == 1 else "unknown",
                "age": "unknown",
                "language": "",
                "style": "",
                "category": v_cat,
            })
        return {"voices": voices, "languages": [], "genders": [], "styles": [], "total": len(voices)}

    with open(voice_map_file, "r", encoding="utf-8") as f:
        voice_map = json.load(f)

    voices = []
    langs = set()
    genders = set()
    styles = set()

    for voice_id, info in voice_map.items():
        if not isinstance(info, dict):
            continue

        # 只显示系统音色和当前用户的自定义音色
        if voice_id.startswith("custom_") and voice_id not in user_voice_ids:
            continue

        # category 筛选
        v_category = info.get("category", "general")
        if category and v_category != category:
            continue

        tags = info.get("tags", [])
        name = info.get("name", voice_id)
        desc = info.get("description", "")

        gender = "female" if "女" in tags else "male" if "男" in tags else "unknown"
        age = next((a for a in ["青年", "中年", "老年", "儿童", "幼儿", "少年"] if a in tags), "unknown")
        language = next((l for l in tags if any(k in l for k in ["中文", "英语", "日语", "韩语", "粤语", "法语", "俄语", "德语", "西班牙", "葡萄牙", "意大利", "泰语", "印尼", "越南", "阿拉伯", "印地", "马来", "波兰", "希腊", "罗马尼亚"])), "")
        style = next((s for s in tags if any(c in s for c in ["有声书", "广播剧", "游戏", "广告", "旁白", "ASMR", "教育", "纪录片", "动漫", "角色配音", "播客", "企业宣传"])), "")

        if gender: genders.add(gender)
        if language: langs.add(language)
        if style: styles.add(style)

        voices.append({
            "id": voice_id,
            "name": name,
            "description": desc,
            "tags": tags,
            "gender": gender,
            "age": age,
            "language": language,
            "style": style,
            "category": v_category,
        })

    return {
        "voices": voices,
        "languages": sorted(langs),
        "genders": sorted(genders),
        "styles": sorted(styles),
        "total": len(voices),
    }


@router.get("/voice-map")
async def get_voice_map(
    user: UserInfo = Depends(get_current_user),
):
    """获取音色映射表

    只返回系统音色和当前用户的自定义音色。
    """
    voice_map_file = ROOT_DIR / "zhongzi" / "clone" / "voice_map.json"

    user_voices = store.list_voices(owner_id=user.id)
    user_voice_ids = {v["voice_id"] for v in user_voices}

    if not voice_map_file.exists():
        result = {}
        for v in user_voices:
            result[v["voice_id"]] = {
                "name": v["name"],
                "description": v.get("description", ""),
                "tags": v.get("tags", []),
                "gender": "female" if v.get("gender") == 0 else "male" if v.get("gender") == 1 else "unknown",
                "age_group": "unknown",
            }
        return result

    with open(voice_map_file, "r", encoding="utf-8") as f:
        voice_map = json.load(f)

    filtered_map = {}
    for voice_id, info in voice_map.items():
        if not isinstance(info, dict):
            continue
        if not voice_id.startswith("custom_") or voice_id in user_voice_ids:
            filtered_map[voice_id] = info

    return filtered_map


@router.post("/voices/{voice_id}/preview")
async def preview_voice(
    voice_id: str,
    text: str = None,
    body: VoicePreviewRequest = Body(None),
    user: Optional[UserInfo] = Depends(get_current_user_or_internal_key),
):
    """预览音色：有文本时用 VoxCPM2 合成，无文本时返回参考音频"""
    if text is None and body is not None:
        text = body.text

    if text and text.strip():
        try:
            from ..tts.voxcpm_synthesizer import get_synthesizer, _generate_lock
            from ..tts.constants import CLONE_PROMPT_TEXT, VOXCPM_CFG_VALUE, VOXCPM_INFERENCE_TIMESTEPS, VOXCPM_SAMPLE_RATE
            import soundfile as sf

            synth = get_synthesizer()
            if synth is None:
                raise RuntimeError("VoxCPM2 模型未加载")

            ref_path = ROOT_DIR / "zhongzi" / "clone" / f"{voice_id}.wav"
            with _generate_lock:
                if ref_path.exists():
                    audio = synth.model.generate(
                        text=text,
                        prompt_wav_path=str(ref_path),
                        prompt_text=CLONE_PROMPT_TEXT,
                        reference_wav_path=str(ref_path),
                        cfg_value=VOXCPM_CFG_VALUE,
                        normalize=True,
                        inference_timesteps=VOXCPM_INFERENCE_TIMESTEPS,
                    )
                else:
                    audio = synth.model.generate(
                        text=text,
                        cfg_value=VOXCPM_CFG_VALUE,
                        normalize=True,
                        inference_timesteps=VOXCPM_INFERENCE_TIMESTEPS,
                    )

            fd, tmp_path = tempfile.mkstemp(suffix=".wav")
            os.close(fd)
            try:
                sf.write(tmp_path, audio, VOXCPM_SAMPLE_RATE)
                return FileResponse(tmp_path, media_type="audio/wav",
                                  background=BackgroundTask(os.unlink, tmp_path))
            except Exception as write_err:
                try:
                    os.unlink(tmp_path)
                except:
                    pass
                raise write_err
        except Exception as e:
            print(f"音色合成预览失败: {e}")

    ref_path = ROOT_DIR / "zhongzi" / "clone" / f"{voice_id}.wav"
    if ref_path.exists():
        return FileResponse(str(ref_path), media_type="audio/wav")

    raise HTTPException(status_code=404, detail=f"音色 {voice_id} 的预览音频不存在")


@router.post("/voices/create")
async def create_voice(
    data: dict,
    user: UserInfo = Depends(get_current_user),
):
    """创建自定义音色

    将音色信息保存到数据库，关联当前用户。
    """
    voice_id = data.get("voice_id")
    if not voice_id:
        raise HTTPException(status_code=400, detail="缺少voice_id")

    existing = store.get_voice(voice_id)
    if existing:
        raise HTTPException(status_code=400, detail="音色ID已存在")

    voice_data = {
        "voice_id": voice_id,
        "name": data.get("name", "自定义音色"),
        "voice_type": data.get("voice_type", "custom"),
        "gender": data.get("gender", 2),
        "description": data.get("description", ""),
        "audio_path": data.get("audio_path"),
        "tags": data.get("tags", []),
    }

    store.save_voice(voice_data, owner_id=user.id)

    return {"message": "音色创建成功", "voice_id": voice_id}
