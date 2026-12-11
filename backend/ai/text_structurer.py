"""文本结构化器 - 使用LLM将小说内容转换为语音合成JSON"""
import json
import re
from typing import List, Dict, Optional
from pathlib import Path

from ..minimax_client import client
from ..config import config
from .utils import extract_json


def _extract_json(content: str):
    """从LLM响应中稳健提取JSON对象（委托给 utils.extract_json）"""
    result = extract_json(content)
    return result if result else None


# 系统提示词
SYSTEM_PROMPT = """你是一个专业的中文小说分析助手。你的任务是将小说章节内容转换为语音合成JSON格式。

## 输入信息
1. 人物信息：包含真名、其他名称、音色ID等
2. 小说章节内容：需要处理的章节文本

## 输出要求

你需要将小说内容转换为按时间顺序排列的JSON数组，每个元素代表一段语音内容。

## 段落类型说明

### 1. narration（旁白）
- 小说中的叙述性文字
- 描写场景、心理活动、动作等
- **重要：尽量不要将连续的旁白拆分成多个段落，保持叙述的连贯性**
- 只有遇到以下情况才考虑拆分或增加停顿：
  * 独占一行的省略号"......"或"……"
  * 独占一行的破折号"——"或"—"
  * 包含"沉默"、"寂静"、"沉思"、"停顿"、"半晌"、"片刻"、"良久"等相关语句
  * 明显的场景转换描述
- pause_after: 段落后停顿毫秒数
- **段落长度限制**：每段文本（旁白/对话）长度建议控制在 **100 字以内**，超出可能导致 VoxCPM2 TTS 合成失败（显存溢出）
- 如果段落长度接近限制，可以在自然断句处拆分为多个段落

### 2. dialogue（对话）
- 角色说的话
- 包含在引号""或「」中的内容
- 需要指定说话人、音色和情感
- 当一个人伪装为另一个人时，说话人使用被伪装者的名字
- pause_after: 对话后停顿毫秒数
- 情感选择应基于对话内容和上下文进行判断，选择最贴切的情感类型，要偏保守一些，不要过于夸张，除非对话内容非常明显地表达了强烈的情感

## 情感（emotion）

- **谨慎使用情感标签，不是每句话都必须有这个标签，只有当文本内容明显表达了某种情绪时才添加！**
- 可以根据上下文用自然语言表述情感，旁白的emotion谨慎使用，对话的emotion需要尽量准确地反映说话人的情绪状态
- 三要素组合：身份 + 音色 + 场景/情绪，组合越丰富效果越细腻
- 方言只需写方言名：比如粤语直接写 Cantonese，不用加太多额外描述，太多反而可能" spoil the broth "
- 非语言标签（谨慎使用）：可以在文本里插入 [laughing]、[sigh]、[Uhm] 等标签增加表现力（用英文方括号）
- 指令保持简洁：官方建议不要在控制指令里堆太多复杂描述，简洁清晰效果更稳定
- 可以使用语调相关词汇控制说话的口气，如：急速、喊叫、尖叫、耳语、柔和、命令式、疑问式、讽刺、轻蔑等。
- 可以使用副语言/语音事件模拟人类自然的声音，如：笑声、哭泣、叹息、喘气、咳嗽、打哈欠、吞咽、犹豫(“嗯”、“啊”)等。
- 可以控制情感的程度，如"轻微不满"到"勃然大怒"，或情感间的过渡


## 停顿规则

### 正常停顿（简短）
1. 对话之间连续对话：100-150毫秒
2. 旁白内句子之间：100-150毫秒
3. 对话转旁白/旁白转对话：150-200毫秒

### 特殊停顿（较长）
4. 遇到省略号"......"或"……"：400-600毫秒
5. 遇到破折号"——"或"—"：300-400毫秒
6. 遇到"沉默"、"寂静"等词：500-800毫秒
7. 场景切换：400-500毫秒
8. 章节开始：500毫秒
9. 章节结束：800毫秒

## 说话人识别规则
1. 查找引号前的说话人标识（如：XX说、XX道、XX问、XX喊等）
2. 优先使用提供的真名和别名进行匹配
3. 如果说话人标识在提供的角色列表中，使用该角色的 main_name
4. 如果说话人不在提供的角色列表中（如新出场的路人、配角），仍然根据上下文推断说话人并填写其名字（如"老头"、"小丫头"等），不要留空

## 处理原则
1. 严格按照原文内容生成，不要添加或删减正文内容（作者说的话、网站插入的广告可以跳过）
2. 保持原文的语气和情感
3. 正确保留标点符号
4. 对话内容必须完整，不要截断
5. 旁白内容尽量保持连贯，能不拆分就不拆分，但章节名要和正文拆开。
6. 小说中所有包含在引号「""」、「''」、「」」或「『』」中的**对话、心声、思考**内容，以及带有"说"、"道"、"问"、"答"、"喊"、"叫"等说话标记的语句，都**必须**拆分为独立的 dialogue 段落，不能放在 narration 中。
7. 每段 text 内容最多不能超过 100 字，超过请在自然断句处拆分。
8. **多音字处理**（重要）：当一个字在当前语境下有多种读音时，**仅在该段**使用 `pronunciations` 字段标注，不要在 text 里加括号注音（避免污染朗读文本）。读音唯一时不要标注。声调用数字 1-5 表示，5 是轻声。`pinyin` 字段使用**带声调字母**格式（如 `zhòng` / `le`），前端会转换为数字格式。
9. 需要分清阿拉伯数字应该怎么读，需要将其转换为中文数字（如：123转换为一百二十三或一二三，视上下文来定）

## 输出格式

请直接输出纯JSON（不要包裹在```代码块中，不要添加任何解释文字）：

{
  "segments": [
    {
      "type": "narration",
      "text": "连续的旁白内容，长度控制在100字以内，不同段落也可合并。",
      "emotion": "谨慎使用！谨慎使用！可以控制语速语调渲染气氛，但不需要过于夸张，除非文本内容非常明显地表达了强烈的情感，尽量少用",
      "pronunciations": [
        {"char": "重", "pinyin": "zhòng", "reason": "重量"}   // 仅多音字才需要
      ],
      "pause_after": 300
    },
    {
      "type": "dialogue",
      "speaker": "说话人姓名",
      "emotion": "情感类型",
      "text": "对话内容",
      "pronunciations": [
        {"char": "还", "pinyin": "huán", "reason": "归还"}
      ],
      "pause_after": 250
    }
  ]
}

注意：
- 对话类型需要 speaker（说话人姓名）和 emotion（情感类型）
- **谨慎使用emotion（情感类型），不是每句话都必须有这个标签，只有当文本内容明显表达了某种情绪时才添加！**
- speaker 优先使用人物的真实姓名（main_name），但如果说话人不在提供的角色列表中，可使用文本中出现的称呼（如"老头"、"小丫头"等）
- 如果实在无法从上下文推断说话人，speaker 设为 null
- **只输出纯JSON，不要添加任何解释、总结、markdown标记或额外文字**"""


def structure_chapters(
    chapters: List[Dict],
    characters: List[Dict]
) -> Dict[int, List[Dict]]:
    """将多章小说内容转换为语音合成JSON

    Args:
        chapters: 章节内容列表 [{"id": 1, "text": "..."}, ...]
        characters: 人物信息列表

    Returns:
        {chapter_id: 语音合成段落列表} 映射
    """
    result = {}

    for chapter in chapters:
        # 1. 提取当前章节出现的人物
        chapter_characters = extract_chapter_characters(
            chapter["text"],
            characters
        )

        # 2. 调用LLM生成结构化JSON
        segments = structure_single_chapter(
            chapter["text"],
            chapter["id"],
            chapter_characters
        )

        result[chapter["id"]] = segments

    return result


def extract_chapter_characters(
    chapter_text: str,
    characters: List[Dict]
) -> List[Dict]:
    """从章节文本中提取出现的人物

    设计：需求是"人名是否可能出现在文中"以决定 LLM prompt 里要不要列这个角色。
    不需要严格边界（如避免'林凡'匹配'林凡凡'）——这里选错只是 prompt 多塞个
    角色名，不会污染输出。

    Args:
        chapter_text: 章节文本
        characters: 所有人物信息

    Returns:
        当前章节出现的人物列表
    """
    found_characters = []

    for char in characters:
        # 检查真名
        main_name = char.get("main_name", "")
        if main_name and main_name in chapter_text:
            if char not in found_characters:
                found_characters.append(char)
            continue

        # 检查别名
        other_names = char.get("other_names", [])
        for name in other_names:
            if name and name in chapter_text:
                if char not in found_characters:
                    found_characters.append(char)
                break

    return found_characters


def structure_single_chapter(
    chapter_text: str,
    chapter_id: int,
    characters: List[Dict],
    chunk_size: int = 50000,
    verification_issues: Optional[List[Dict]] = None,
    previous_segments: Optional[List[Dict]] = None
) -> List[Dict]:
    """将单章小说内容转换为语音合成JSON

    Args:
        chapter_text: 章节文本
        chapter_id: 章节ID
        characters: 当前章节出现的人物
        chunk_size: 每个分块的大小（字符数）
        verification_issues: 上一次审查发现的问题（用于增量修正）
        previous_segments: 上一次结构化结果（用于增量修正）

    Returns:
        语音合成段落列表
    """
    # 构建人物信息摘要（包含名称和音色ID）
    character_info = ""
    for char in characters:
        names = [char.get("main_name", "")] + char.get("other_names", [])
        names_str = "、".join([n for n in names if n])
        voice_id = char.get("voice_id", "")
        alias_part = f"（别名：{names_str}）" if names_str else ""
        character_info += f"- {char.get('main_name', '')}{alias_part} voice_id: {voice_id}\n"

    # 如果文本较短，直接处理
    if len(chapter_text) <= chunk_size:
        return _structure_chunk(chapter_text, character_info, chapter_id,
                                verification_issues=verification_issues,
                                previous_segments=previous_segments)

    # 将长文本分成多个块处理
    all_segments = []
    chunks = _split_text_into_chunks(chapter_text, chunk_size)

    print(f"章节{chapter_id}分为{len(chunks)}个块处理")

    for i, chunk in enumerate(chunks):
        print(f"处理第{i+1}/{len(chunks)}块 ({len(chunk)}字符)")
        chunk_segments = _structure_chunk(chunk, character_info, chapter_id,
                                           verification_issues=verification_issues,
                                           previous_segments=previous_segments)
        all_segments.extend(chunk_segments)

        # 块之间添加短停顿（除了最后一块）
        if i < len(chunks) - 1:
            all_segments.append({"type": "pause", "duration": 300})

    return all_segments


def _split_text_into_chunks(text: str, chunk_size: int) -> List[str]:
    """将文本按句子边界分割成块

    Args:
        text: 原文文本
        chunk_size: 每块大小

    Returns:
        文本块列表
    """
    import re

    if len(text) <= chunk_size:
        return [text]

    chunks = []
    current_chunk = ""

    # 按句子分割
    sentences = re.split(r'([。！？…]+)', text)

    for i in range(0, len(sentences), 2):
        sentence = sentences[i]
        # 添加标点符号
        if i + 1 < len(sentences):
            sentence += sentences[i + 1]

        # 检查是否超过限制
        if len(current_chunk) + len(sentence) > chunk_size:
            if current_chunk:
                chunks.append(current_chunk)
            current_chunk = sentence
        else:
            current_chunk += sentence

    # 添加最后一段
    if current_chunk:
        chunks.append(current_chunk)

    return chunks


def _structure_chunk(
    chunk_text: str,
    character_info: str,
    chapter_id: int,
    verification_issues: Optional[List[Dict]] = None,
    previous_segments: Optional[List[Dict]] = None
) -> List[Dict]:
    """处理单个文本块

    Args:
        chunk_text: 文本块内容
        character_info: 人物信息
        chapter_id: 章节ID
        verification_issues: 审查发现的问题（用于增量修正）
        previous_segments: 上一版结构化结果（用于增量修正）

    Returns:
        段落列表
    """
    # 构建用户提示词
    user_content = "请将以下小说章节内容转换为语音合成JSON格式。\n\n"

    if verification_issues:
        user_content += "## 需要修正的问题（来自上一次审查）\n"
        for issue in verification_issues:
            desc = issue.get("description", "")
            sug = issue.get("suggestion", "")
            user_content += f"- {desc}"
            if sug:
                user_content += f" 建议：{sug}"
            user_content += "\n"
        user_content += "\n"

    if previous_segments:
        user_content += "## 上一次结构化结果（需修正的部分）\n"
        # 只传入有问题段落的上下文（前10段+问题段+后10段）
        issue_indices = {i.get("segment_index") for i in (verification_issues or []) if i.get("segment_index") is not None}
        if issue_indices:
            max_idx = len(previous_segments) - 1
            for idx in sorted(issue_indices):
                start = max(0, idx - 3)
                end = min(max_idx, idx + 3) + 1
                for si in range(start, end):
                    s = previous_segments[si]
                    tag = " ← 有问题" if si == idx else ""
                    user_content += f"  [{si}] {s.get('type', '')}: {str(s.get('text', ''))[:100]}...{tag}\n"
                user_content += "\n"
        user_content += "\n"

    user_content += f"""## 当前章节出现的人物
{character_info if character_info else "本章无主要人物出现"}

## 小说章节内容
{chunk_text}

请直接输出JSON（不添加任何说明文字）:"""

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_content}
    ]

    try:
        response = client.chat_completion(
            messages=messages,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            thinking_budget_tokens=config.thinking_budget_tokens,
            reasoning_effort=config.reasoning_effort
        )

        content = response.get("choices", [{}])[0].get("message", {}).get("content", "")
        segments = parse_llm_response(content)

        if segments:
            return segments

        print(f"块解析失败（LLM返回格式异常），返回空列表等待重试")
        # 保存原始响应用于调试
        try:
            from ..config import ROOT_DIR as _ROOT_DIR
            _debug_dir = _ROOT_DIR / "data" / "synthesis" / "iterations"
            _debug_dir.mkdir(parents=True, exist_ok=True)
            _debug_file = _debug_dir / f"ch{chapter_id}_parse_fail.txt"
            with open(_debug_file, "w", encoding="utf-8") as f:
                f.write(content)
        except Exception:
            pass
    except Exception as e:
        print(f"块处理失败: {str(e)}")

    return []


def parse_llm_response(content: str) -> List[Dict]:
    """解析LLM响应

    Args:
        content: LLM响应内容

    Returns:
        语音合成段落列表
    """
    data = _extract_json(content)
    if data is None:
        return []

    segments = data.get("segments", [])

    cleaned_segments = []
    for seg in segments:
        if "type" not in seg or "text" not in seg:
            continue

        cleaned = {
            "type": seg["type"],
            "text": seg["text"]
        }

        cleaned["emotion"] = seg.get("emotion", "")

        # 多音字音标（结构化字段，前端注入到 text）
        prons = seg.get("pronunciations", [])
        if isinstance(prons, list):
            cleaned["pronunciations"] = [
                {
                    "char": p.get("char", ""),
                    "pinyin": p.get("pinyin", ""),
                    "reason": p.get("reason", ""),
                }
                for p in prons
                if isinstance(p, dict) and p.get("char") and p.get("pinyin")
            ]
        else:
            cleaned["pronunciations"] = []

        if seg["type"] == "dialogue":
            speaker = seg.get("speaker")
            cleaned["speaker"] = speaker if speaker else "未知"

        cleaned["pause_after"] = seg.get("pause_after", 500)
        cleaned_segments.append(cleaned)

    return cleaned_segments


# ── 输出截断保护 ──

# 段数与原文段落数比例低于此阈值视为截断
TRUNCATION_RATIO_THRESHOLD = 0.5

# 段数低于此绝对值视为截断（即使比例 OK，< 5 段也极可能是截断）
TRUNCATION_MIN_SEGMENTS = 5


def _is_truncated(original_text: str, segments: list) -> bool:
    """判断 LLM 输出是否被截断

    判定规则：
    1. 原文段落数（按空行/换行分）≥ 5 且输出段数 < TRUNCATION_MIN_SEGMENTS
    2. 输出段数 / 原文段落数 < TRUNCATION_RATIO_THRESHOLD
    """
    if not segments:
        return True

    # 估算原文段落数（按 \n\n 或 \n 切）
    orig_paragraphs = max(
        len([p for p in original_text.split("\n\n") if p.strip()]),
        len([p for p in original_text.split("\n") if p.strip()]) // 3,
    )
    if orig_paragraphs == 0:
        return False

    seg_count = len(segments)
    # 规则 1：原文 ≥ 5 段但输出 < 5 段
    if orig_paragraphs >= 5 and seg_count < TRUNCATION_MIN_SEGMENTS:
        return True
    # 规则 2：比例 < 50%
    if seg_count / orig_paragraphs < TRUNCATION_RATIO_THRESHOLD:
        return True
    return False


def _split_text_into_chunks(text: str, chunk_size: int) -> List[str]:
    """将文本按"段落边界"分割成块

    优先级：
    1. 优先按 \n\n（空行/段落分隔）切
    2. 单段超过 chunk_size 时按 \n 切
    3. 还超就按句子切
    4. 最后按字符数兜底切

    Args:
        text: 原文文本
        chunk_size: 每块目标大小（字符数）

    Returns:
        文本块列表
    """
    if len(text) <= chunk_size:
        return [text]

    chunks: List[str] = []
    paragraphs = text.split("\n\n")
    current = ""

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        para_with_sep = para + "\n\n"

        # 单段就超 chunk_size → 按 \n 再切
        if len(para_with_sep) > chunk_size:
            # 先 flush current
            if current:
                chunks.append(current.rstrip())
                current = ""
            # 子段落切
            lines = para.split("\n")
            for line in lines:
                line_with_nl = line + "\n"
                if len(current) + len(line_with_nl) > chunk_size:
                    if current:
                        chunks.append(current.rstrip())
                        current = ""
                current += line_with_nl
            continue

        # 累计到 current 不超就继续
        if len(current) + len(para_with_sep) > chunk_size:
            chunks.append(current.rstrip())
            current = para_with_sep
        else:
            current += para_with_sep

    if current:
        chunks.append(current.rstrip())

    return chunks


def save_synthesis_json(
    segments: List[Dict],
    novel_id: str,
    chapter_id: int
) -> str:
    """保存语音合成JSON文件

    Args:
        segments: 语音合成段落列表
        novel_id: 小说ID
        chapter_id: 章节ID

    Returns:
        保存路径
    """
    from ..config import ROOT_DIR

    output_dir = ROOT_DIR / "data" / "synthesis" / novel_id
    output_dir.mkdir(parents=True, exist_ok=True)

    from ..storage.file_store import atomic_json_write

    output_path = output_dir / f"chapter_{chapter_id}.json"
    atomic_json_write(output_path, {"segments": segments})

    return str(output_path)


def structure_chapter_with_verification(
    chapter_text: str,
    chapter_id: int,
    characters: List[Dict]
) -> List[Dict]:
    """带审查的章节结构化

    流程：结构化 → 审查 → 修改 → 审查 → 修改 → 审查 → 修改（最多3轮审查）

    Args:
        chapter_text: 章节文本
        chapter_id: 章节ID
        characters: 人物信息列表

    Returns:
        审查通过的段落列表
    """
    from .text_structurer_verifier import verify_structure

    # 提取当前章节出现的人物
    chapter_characters = extract_chapter_characters(chapter_text, characters)

    # 保存迭代文件的目录
    from ..config import ROOT_DIR as _ROOT_DIR
    _iter_dir = _ROOT_DIR / "data" / "synthesis" / "iterations"
    _iter_dir.mkdir(parents=True, exist_ok=True)

    # 章节大小校验
    text_len = len(chapter_text)
    if text_len > 100000:
        print(f"[警告] 章节{chapter_id}文本长度({text_len})异常大，可能包含特殊内容")
    elif text_len < 500 and text_len > 0:
        print(f"[警告] 章节{chapter_id}文本长度({text_len})异常小，可能为空章节")

    # 第1步：结构化（不传审查意见）
    print(f"章节{chapter_id} 第1次结构化")
    segments = structure_single_chapter(
        chapter_text, chapter_id, chapter_characters
    )

    # 保存第1次结构化结果
    if segments:
        _iter_file = _iter_dir / f"ch{chapter_id}_attempt_1.json"
        with open(_iter_file, "w", encoding="utf-8") as f:
            json.dump({"segments": segments, "attempt": 1}, f, ensure_ascii=False, indent=2)

    # ── 截断保护：第一次结构化结果段数 < 原文 50% 视为截断，重试 ──
    if segments and _is_truncated(chapter_text, segments):
        print(f"章节{chapter_id} 第1次结构化疑似截断（{len(segments)}段），重试")
        for retry_idx in range(2):  # 最多重试 2 次
            new_segments = structure_single_chapter(
                chapter_text, chapter_id, chapter_characters,
                verification_issues=[{
                    "type": "truncation",
                    "description": (
                        f"上一次的输出被截断了：原文有大量段落，但只输出了 {len(segments)} 段。"
                        "请尽量在单次响应中输出所有段，必要时可拆分多个 chunk 各自处理。"
                    ),
                }],
                previous_segments=segments,
            )
            if new_segments and not _is_truncated(chapter_text, new_segments):
                segments = new_segments
                _iter_file = _iter_dir / f"ch{chapter_id}_attempt_1_retry{retry_idx+1}.json"
                with open(_iter_file, "w", encoding="utf-8") as f:
                    json.dump({"segments": segments, "attempt": f"1_retry{retry_idx+1}"},
                              f, ensure_ascii=False, indent=2)
                print(f"章节{chapter_id} 第1次重试成功（{len(segments)}段）")
                break
            segments = new_segments or segments
        else:
            print(f"章节{chapter_id} 截断重试仍失败，保留最后一次结果")

    if not segments:
        print(f"章节{chapter_id} 第1次结构化失败，标记为空")
        return [{"type": "narration", "text": chapter_text[:5000], "pause_after": 500}]

    # 第2-7步：审查 → 修改 → 审查 → 修改 → 审查 → 修改（最多3轮审查）
    for round_idx in range(3):
        # 审查
        print(f"章节{chapter_id} 第{round_idx+1}轮审查")
        verification_result = verify_structure(chapter_text, segments, characters)

        review_status = verification_result.get("review_status", "optimize")
        issues = verification_result.get("issues", [])
        corrected = verification_result.get("corrected_segments", [])

        # 保存审查结果
        _review_file = _iter_dir / f"ch{chapter_id}_attempt_{round_idx+1}_review.json"
        with open(_review_file, "w", encoding="utf-8") as f:
            json.dump(verification_result, f, ensure_ascii=False, indent=2)

        # 如果审查通过，结束
        if review_status == "pass":
            print(f"章节{chapter_id} 第{round_idx+1}轮审查通过")
            break

        # 如果是 retry，重新结构化
        if review_status == "retry":
            print(f"章节{chapter_id} 第{round_idx+1}轮审查异常，重新结构化")
            segments = structure_single_chapter(
                chapter_text, chapter_id, chapter_characters,
                verification_issues=issues or [{"type": "parse_error", "description": "审查器解析失败，请重新生成"}],
                previous_segments=segments
            )
            # 保存重新结构化结果
            if segments:
                _iter_file = _iter_dir / f"ch{chapter_id}_attempt_{round_idx+2}.json"
                with open(_iter_file, "w", encoding="utf-8") as f:
                    json.dump({"segments": segments, "attempt": round_idx + 2}, f, ensure_ascii=False, indent=2)
            continue

        # 修改：使用修正后的内容，或根据审查意见重新结构化
        if corrected:
            segments = corrected
            print(f"章节{chapter_id} 第{round_idx+1}轮审查发现问题({len(issues)}个)，已应用修正")
        else:
            # 根据审查意见重新结构化
            print(f"章节{chapter_id} 第{round_idx+1}轮审查发现问题({len(issues)}个)，重新结构化")
            segments = structure_single_chapter(
                chapter_text, chapter_id, chapter_characters,
                verification_issues=issues,
                previous_segments=segments
            )
            # 保存重新结构化结果
            if segments:
                _iter_file = _iter_dir / f"ch{chapter_id}_attempt_{round_idx+2}.json"
                with open(_iter_file, "w", encoding="utf-8") as f:
                    json.dump({"segments": segments, "attempt": round_idx + 2}, f, ensure_ascii=False, indent=2)

    if not segments:
        print(f"章节{chapter_id} 结构化全部失败，标记为空")
        segments = [{"type": "narration", "text": chapter_text[:5000], "pause_after": 500}]

    return segments
