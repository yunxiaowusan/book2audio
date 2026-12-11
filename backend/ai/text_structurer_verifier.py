"""结构化审查器 - 审查章节结构化结果"""
import json
from typing import List, Dict

from ..minimax_client import client
from ..config import config
from .utils import extract_json


def _extract_json(content: str):
    """从LLM响应中稳健提取JSON对象（委托给 utils.extract_json）"""
    result = extract_json(content)
    return result if result else None


def verify_structure(
    chapter_text: str,
    segments: List[Dict],
    characters: List[Dict]
) -> Dict:
    """审查章节结构化结果

    Args:
        chapter_text: 原章节文本
        segments: 结构化段落列表
        characters: 人物信息列表

    Returns:
        审查结果，包含修正后的段落列表
    """
    # 构建人物信息
    char_info = ""
    for char in characters:
        names = [char.get("main_name", "")] + char.get("other_names", [])
        names_str = "、".join([n for n in names if n])
        voice_id = char.get("voice_id", "")
        alias_part = f"（别名：{names_str}）" if names_str else ""
        char_info += f"- {char.get('main_name', '')}{alias_part} voice_id: {voice_id}\n"

    # 构建结构化段落摘要（按字数控制，50000 字以内）
    segments_summary = ""
    summary_chars = 0
    MAX_SUMMARY_CHARS = 50000
    for i, seg in enumerate(segments):
        seg_type = seg.get("type", "")
        text = seg.get("text", "")[:80]
        speaker = seg.get("speaker", "")
        emotion = seg.get("emotion", "")

        line = ""
        if seg_type == "dialogue":
            line = f"[{i}] 对话 - {speaker}: {text}... 情感:{emotion}\n"
        elif seg_type == "narration":
            line = f"[{i}] 旁白: {text}...\n"
        elif seg_type == "pause":
            line = f"[{i}] 停顿: {seg.get('duration', 0)}ms\n"

        if summary_chars + len(line) > MAX_SUMMARY_CHARS:
            segments_summary += f"[{i}] ...（后续段落因字数限制省略）\n"
            break
        segments_summary += line
        summary_chars += len(line)

    system_prompt = """你是一个专业的中文小说结构化审查助手。你的任务是审查章节结构化结果是否正确。

## 审查要求

1. **对话与人物匹配**：
   - 对话的说话人(speaker)是否正确
   - 优先匹配到人物信息中的main_name，但如果说话人不在角色列表中（如路人、配角），使用文本中出现的称呼也可以
   - speaker 不应为空（null），除非确实无法从上下文推断
   - 是否有遗漏的对话

2. **与正文无关内容**：
   - 是否包含作者的话、文字广告等无关内容
   - 这些内容应该被标记为skip或删除

3. **情感识别**：
   - 对话的情感(emotion)是否与内容匹配
   - 是否过于夸张或不准确
   - **谨慎使用情感标签，不是每句话都必须有这个标签，只有当文本内容明显表达了某种情绪时才添加！**
   - 可以根据上下文用自然语言表述情感，旁白的emotion谨慎使用，对话的emotion需要尽量准确地反映说话人的情绪状态
   - 三要素组合：身份 + 音色 + 场景/情绪，组合越丰富效果越细腻
   - 方言只需写方言名：比如粤语直接写 Cantonese，不用加太多额外描述，太多反而可能" spoil the broth "
   - 非语言标签（谨慎使用）：可以在文本里插入 [laughing]、[sigh]、[Uhm] 等标签增加表现力（用英文方括号）
   - 指令保持简洁：官方建议不要在控制指令里堆太多复杂描述，简洁清晰效果更稳定
   - 可以使用语调相关词汇控制说话的口气，如：急速、喊叫、尖叫、耳语、柔和、命令式、疑问式、讽刺、轻蔑等。
   - 可以使用副语言/语音事件模拟人类自然的声音，如：笑声、哭泣、叹息、喘气、咳嗽、打哈欠、吞咽、犹豫(“嗯”、“啊”)等。
   - 可以控制情感的程度，如“轻微不满”到“勃然大怒”，或情感间的过渡

4. **段落划分**：
   - 旁白和对话是否正确分离
   - **关键检查**：如果原文中有引号内容（「""」、「''」、「」」等）是对话/心声/想法的却被标记为 narration，应标记为 wrong_segmentation 错误
   - "text"是否过长，建议控制在100字以内
   - 停顿时间是否合理

5. **朗读注意事项**
    - **谨慎使用情感标签，不是每句话都必须有这个标签，只有当文本内容明显表达了某种情绪时才添加！**
    - 对于多音字，是否根据上下文选择了正确的读音
    - 是否在多音字后面添加括号注明读音（如：重(zhong4)）以帮助语音合成正确发音，声调用数字1、2、3、4、5指代，5是去声
    - 阿拉伯数字是否根据上下文转换为中文数字（如：123转换为一百二十三或一二三，视上下文来定）
## 输出格式

请严格按照以下JSON格式输出，只输出纯JSON，不要包裹在```代码块中：

{
  "review_status": "pass/optimize",
  "issues": [
    {
      "type": "wrong_speaker/wrong_emotion/irrelevant_content/missing_dialogue/wrong_segmentation",
      "segment_index": 0,
      "description": "问题描述",
      "suggestion": "建议修改"
    }
  ],
  "corrected_segments": [
    {
      "type": "narration/dialogue/pause",
      "text": "修正后的文本",
      "speaker": "说话人姓名（仅dialogue类型）",
      "emotion": "情感描述",
      "pause_after": 300
    }
  ]
}

注意：
- review_status: "pass"表示无问题，"optimize"表示需要优化
- 若review_status为"optimize"，则必须给出相应的issues列表和corrected_segments
- issues 必须是数组格式，即使只有一个问题也用 [...] 包裹
- corrected_segments 必须包含所有修正后的段落（包括原有正确的），不能省略
- 只输出纯JSON，不要添加任何解释文字"""

    user_content = f"""请审查以下章节结构化结果：

## 人物信息
{char_info}

## 原章节文本（前50000字符）
{chapter_text[:50000]}

## 结构化段落摘要
{segments_summary}

## 完整结构化JSON
```json
{{"segments": {json.dumps(segments, ensure_ascii=False)}}}
```

请检查对话与人物是否匹配，是否有无关内容，情感是否正确。"""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content}
    ]

    try:
        # 调用LLM
        response = client.chat_completion(
            messages=messages,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            thinking_budget_tokens=config.thinking_budget_tokens,
            reasoning_effort=config.reasoning_effort
        )

        # 解析响应
        content = response.get("choices", [{}])[0].get("message", {}).get("content", "")
        result = _parse_response(content)

        return result

    except Exception as e:
        print(f"审查失败: {str(e)}")
        return {"review_status": "retry", "issues": [{"type": "api_error", "description": f"API调用失败: {str(e)}"}], "corrected_segments": []}


def _parse_response(content: str) -> Dict:
    """解析LLM响应"""
    data = _extract_json(content)
    if data is None:
        print(f"JSON提取失败，原始响应前200字符: {content[:200]}")
        return {"review_status": "retry", "issues": [{"type": "parse_error", "description": "JSON解析失败，响应格式异常，需要重新生成"}], "corrected_segments": []}

    result = {
        "review_status": data.get("review_status", "optimize"),
        "issues": data.get("issues", []),
        "corrected_segments": data.get("corrected_segments", [])
    }
    if result["review_status"] == "optimize" and not result["corrected_segments"]:
        result["review_status"] = "retry"
        result["issues"] = [{"type": "parse_error", "description": "审查标记为optimize但未提供corrected_segments，需要重新生成"}]
    return result
