"""MiniMax API客户端封装 - Anthropic兼容格式"""
import requests
import time
import json
from typing import Optional, Generator

from .config import config


class MiniMaxClient:
    """MiniMax API客户端（Anthropic兼容接口）"""

    def __init__(self, api_key: str = None):
        self.api_key = api_key or config.api_key
        self.headers = {
            "X-Api-Key": self.api_key,
            "Content-Type": "application/json"
        }

    @property
    def base_url(self) -> str:
        """从 config 读取 API 基础 URL"""
        return config.base_url

    def chat_completion(
        self,
        messages: list,
        model: str = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        thinking_budget_tokens: int = None,
        reasoning_effort: str = None,
        stream: bool = False,
        max_retries: int = 3,
        tools: list = None
    ) -> dict:
        """调用Anthropic兼容语言模型API

        Args:
            messages: 消息列表 [{"role": "system/user/assistant", "content": "..."}]
            model: 模型名称
            temperature: 采样温度
            max_tokens: 最大输出token数
            thinking_budget_tokens: 思考token预算上限
            reasoning_effort: 思考等级 (low/medium/high)
            stream: 是否启用流式输出
            max_retries: 最大重试次数
            tools: 工具定义列表

        Returns:
            API响应（兼容旧版choices格式，含 tool_use）
        """
        url = f"{self.base_url}/v1/messages"

        # 分离system消息（Anthropic格式要求system与messages分开）
        system = None
        anthropic_messages = []
        for msg in messages:
            if msg.get("role") == "system":
                system = msg.get("content", "")
            else:
                anthropic_messages.append({
                    "role": msg.get("role", "user"),
                    "content": msg.get("content", "")
                })

        # 构建请求体
        payload = {
            "model": model or config.llm_model,
            "max_tokens": max_tokens,
            "messages": anthropic_messages,
            "temperature": temperature,
            "stream": stream
        }

        if system:
            payload["system"] = system

        # 思考参数
        if thinking_budget_tokens:
            payload["thinking"] = {
                "type": "enabled",
                "budget_tokens": thinking_budget_tokens
            }
        if tools:
            payload["tools"] = tools

        if reasoning_effort:
            payload["reasoning_effort"] = reasoning_effort

        # 记录请求大小
        payload_json = json.dumps(payload, ensure_ascii=False)
        payload_size = len(payload_json.encode('utf-8'))
        print(f"API请求: model={payload.get('model')}, max_tokens={payload.get('max_tokens')}, payload_size={payload_size}字节({payload_size/1024:.1f}KB)")

        for attempt in range(max_retries):
            try:
                response = requests.post(
                    url,
                    headers=self.headers,
                    json=payload,
                    stream=stream,
                    timeout=config.llm_timeout
                )

                if response.status_code == 429:
                    wait_time = 2 ** attempt
                    print(f"请求频率超限，等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)
                    continue

                if response.status_code != 200:
                    print(f"API返回错误状态码: {response.status_code}")
                    print(f"响应内容: {response.text[:500]}")
                    response.raise_for_status()

                if stream:
                    return self._handle_stream_response(response)

                result = response.json()

                # 提取内容（Anthropic响应：content为block数组）
                content_blocks = result.get("content", [])
                full_content = ""
                thinking_content = ""
                tool_use = {}
                for block in content_blocks:
                    if block.get("type") == "text":
                        full_content += block.get("text", "")
                    elif block.get("type") == "thinking":
                        thinking_content += block.get("thinking", "")
                    elif block.get("type") == "tool_use":
                        tool_use = block.get("input", {})
                        tool_use["name"] = block.get("name", "")
                        tool_use["tool_use_id"] = block.get("id", "")

                print(f"API响应: content长度={len(full_content)}, thinking长度={len(thinking_content) if thinking_content else 0}")

                # 检查业务错误
                base_resp = result.get("base_resp", {})
                if base_resp and base_resp.get("status_code", 0) != 0:
                    print(f"API业务错误: status_code={base_resp.get('status_code')}, msg={base_resp.get('status_msg', '')}")
                    raise Exception(f"API错误: {base_resp.get('status_msg', '未知错误')}")

                return {
                    "choices": [{
                        "message": {
                            "content": full_content,
                            "thinking": thinking_content,
                            "tool_use": tool_use
                        }
                    }],
                    "stop_reason": result.get("stop_reason", "end_turn")
                }

            except requests.exceptions.Timeout:
                print(f"请求超时 (attempt {attempt+1}/{max_retries})")
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)
                    continue
                raise Exception(f"API调用超时（{config.llm_timeout}秒）")
            except requests.exceptions.RequestException as e:
                print(f"请求异常 (attempt {attempt+1}/{max_retries}): {str(e)}")
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)
                    continue
                raise Exception(f"API调用失败: {str(e)}")

        raise Exception("达到最大重试次数")

    def chat_completion_stream(
        self,
        messages: list,
        model: str = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        max_retries: int = 3
    ) -> Generator[str, None, None]:
        """流式调用语言模型API（带重试）"""
        url = f"{self.base_url}/v1/messages"

        system = None
        anthropic_messages = []
        for msg in messages:
            if msg.get("role") == "system":
                system = msg.get("content", "")
            else:
                anthropic_messages.append({
                    "role": msg.get("role", "user"),
                    "content": msg.get("content", "")
                })

        payload = {
            "model": model or config.llm_model,
            "max_tokens": max_tokens,
            "messages": anthropic_messages,
            "temperature": temperature,
            "stream": True
        }

        if system:
            payload["system"] = system

        for attempt in range(max_retries):
            try:
                response = requests.post(
                    url,
                    headers=self.headers,
                    json=payload,
                    stream=True,
                    timeout=config.llm_timeout
                )

                if response.status_code == 429:
                    wait_time = 2 ** attempt
                    print(f"流式请求频率超限，等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)
                    continue

                response.raise_for_status()

                for line in response.iter_lines():
                    if line:
                        line_str = line.decode("utf-8")
                        if line_str.startswith("data: "):
                            data_str = line_str[6:]
                            if data_str == "[DONE]":
                                break
                            try:
                                chunk = json.loads(data_str)
                                if chunk.get("type") == "content_block_delta":
                                    delta = chunk.get("delta", {})
                                    text = delta.get("text", "")
                                    if text:
                                        yield text
                            except (json.JSONDecodeError, KeyError):
                                continue
                return  # 成功完成

            except requests.exceptions.Timeout:
                print(f"流式请求超时，尝试 {attempt + 1}/{max_retries}")
                if attempt == max_retries - 1:
                    raise Exception("流式API调用超时，达到最大重试次数")
                time.sleep(2 ** attempt)

            except requests.exceptions.RequestException as e:
                print(f"流式请求错误: {str(e)}，尝试 {attempt + 1}/{max_retries}")
                if attempt == max_retries - 1:
                    raise Exception(f"流式API调用失败: {str(e)}")
                time.sleep(2 ** attempt)

        raise Exception("流式API调用达到最大重试次数")

    def _handle_stream_response(self, response) -> dict:
        """处理流式响应，返回完整结果"""
        full_content = ""
        thinking_content = ""
        tool_use = {}
        current_block_type = None

        for line in response.iter_lines():
            if line:
                line_str = line.decode("utf-8")
                if line_str.startswith("data: "):
                    data_str = line_str[6:]
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)

                        # 跟踪当前块类型
                        if chunk.get("type") == "content_block_start":
                            current_block_type = chunk.get("content_block", {}).get("type")
                            if current_block_type == "tool_use":
                                tool_use["name"] = chunk.get("content_block", {}).get("name", "")
                                tool_use["tool_use_id"] = chunk.get("content_block", {}).get("id", "")
                            continue

                        if chunk.get("type") == "content_block_delta":
                            delta = chunk.get("delta", {})

                            # 根据块类型分发内容
                            if current_block_type == "thinking":
                                thinking_text = delta.get("thinking", "")
                                if thinking_text:
                                    thinking_content += thinking_text
                            elif current_block_type == "tool_use":
                                partial_json = delta.get("partial_json", "")
                                if partial_json:
                                    # 累积 tool_use 的 input JSON
                                    if "input_json" not in tool_use:
                                        tool_use["input_json"] = ""
                                    tool_use["input_json"] += partial_json
                            else:
                                text = delta.get("text", "")
                                if text:
                                    full_content += text

                    except (json.JSONDecodeError, KeyError):
                        continue

        # 解析 tool_use 的 input JSON
        if tool_use and "input_json" in tool_use:
            try:
                tool_use["input"] = json.loads(tool_use["input_json"])
                del tool_use["input_json"]
            except json.JSONDecodeError:
                tool_use["input"] = {}

        return {
            "choices": [{
                "message": {
                    "content": full_content,
                    "thinking": thinking_content,
                    "tool_use": tool_use
                }
            }]
        }


# 全局客户端实例
client = MiniMaxClient()
