# ==========================================
# OpenClaw Memory System - Config Loader
# ==========================================
import os

def _get_workspace():
    """获取工作目录: 环境变量 > 配置文件 > 默认"""
    env = os.environ.get("OPENCLAW_WORKSPACE")
    if env: return env
    for cp in [
        os.path.join(os.path.dirname(__file__), "..", "config", "memory_config.yaml"),
        os.path.join(os.path.dirname(__file__), "..", "..", "config", "memory_config.yaml"),
        os.path.expanduser("~/.openclaw/workspace/config/memory_config.yaml"),
    ]:
        if os.path.exists(cp):
            try:
                import yaml
                with open(cp) as f:
                    cfg = yaml.safe_load(f)
                    if cfg and "workspace" in cfg:
                        return cfg["workspace"]
            except: pass
    return os.environ.get("HOME", "/home/user") + "/.openclaw/workspace"

WORKSPACE = _get_workspace()

"""
两层上下文压缩系统

实现基于规则和 AI 的两层上下文压缩策略：
- Layer 1: Rule-based Snip（规则裁剪）
- Layer 2: AI Summarization（AI 摘要）

支持 token 估算、阈值触发、preserve_last_n 保留等功能。
"""

import re
from typing import List, Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class CompressionConfig:
    """
    压缩配置数据类

    Attributes:
        max_tokens: 最大 token 数阈值
        threshold: 触发压缩的阈值 (0.0-1.0)
        preserve_last_n: 保留最近 N 轮对话
        max_output_length: 输出最大长度（字节）
        ai_summary_max_tokens: AI 摘要最大 token 数
    """
    max_tokens: int = 100000
    threshold: float = 0.7
    preserve_last_n: int = 10
    max_output_length: int = 32 * 1024  # 32KB
    ai_summary_max_tokens: int = 200


class ContextCompactor:
    """
    两层上下文压缩器

    实现基于规则和 AI 的两层压缩策略，用于管理长上下文场景。

    Layer 1: Rule-based Snip（规则裁剪）
        - 保留最近 N 轮对话
        - 截断超过 32KB 的输出
        - 移除空白行和注释

    Layer 2: AI Summarization（AI 摘要）
        - 当上下文 > 70% 阈值时触发
        - 调用 LLM 生成 200 字摘要
        - 替换旧对话为系统消息

    Token 估算方法：len(text) / 3.5

    Attributes:
        config: 压缩配置
        _token_estimate_cache: token 估算缓存

    Example:
        >>> compactor = ContextCompactor(max_tokens=100000, threshold=0.7)
        >>> context = [{"role": "user", "content": "Hello"}]
        >>> if compactor.should_compact(context):
        ...     compressed = compactor.compact(context, llm_client)
    """

    # Token 估算常量：每个 token 约 3.5 个字符
    TOKENS_PER_CHAR = 3.5

    def __init__(
        self,
        max_tokens: int = 100000,
        threshold: float = 0.7,
        preserve_last_n: int = 10
    ):
        """
        初始化上下文压缩器

        Args:
            max_tokens: 最大 token 数阈值，超过此值需要压缩
            threshold: 触发压缩的阈值 (0.0-1.0)，默认 0.7 表示 70%
            preserve_last_n: 保留最近 N 轮对话不被压缩

        Raises:
            ValueError: 当参数不合法时
        """
        if max_tokens <= 0:
            raise ValueError(f"max_tokens must be positive, got {max_tokens}")
        if not 0 < threshold <= 1:
            raise ValueError(f"threshold must be in (0, 1], got {threshold}")
        if preserve_last_n < 0:
            raise ValueError(f"preserve_last_n must be non-negative, got {preserve_last_n}")

        self.config = CompressionConfig(
            max_tokens=max_tokens,
            threshold=threshold,
            preserve_last_n=preserve_last_n
        )
        self._token_estimate_cache: Dict[int, int] = {}

    def _estimate_tokens(self, text: str) -> int:
        """
        估算文本的 token 数量

        使用简单的字符数 / 3.5 的估算方法。
        对于英文文本，这近似于 wordpieces/tokens 的数量。
        对于中文文本，每个汉字约等于 1-2 个 token。

        Args:
            text: 要估算的文本

        Returns:
            估算的 token 数量
        """
        if not text:
            return 0

        # 使用缓存加速重复计算
        text_hash = hash(text)
        if text_hash in self._token_estimate_cache:
            return self._token_estimate_cache[text_hash]

        # 基础估算：字符数 / 3.5
        estimated = int(len(text) / self.TOKENS_PER_CHAR)

        # 缓存结果
        self._token_estimate_cache[text_hash] = estimated

        # 限制缓存大小，防止内存泄漏
        if len(self._token_estimate_cache) > 1000:
            # 移除一半缓存
            keys_to_remove = list(self._token_estimate_cache.keys())[:500]
            for key in keys_to_remove:
                del self._token_estimate_cache[key]

        return estimated

    def _context_to_text(self, context: List[Dict[str, Any]]) -> str:
        """
        将上下文转换为文本表示

        将消息列表格式化为可读的文本格式，用于 token 估算和 AI 摘要。

        Args:
            context: 上下文消息列表，每项包含 role 和 content

        Returns:
            格式化后的文本字符串

        Example:
            >>> context = [
            ...     {"role": "user", "content": "Hello"},
            ...     {"role": "assistant", "content": "Hi there!"}
            ... ]
            >>> text = compactor._context_to_text(context)
            >>> print(text)
            user: Hello
            assistant: Hi there!
        """
        if not context:
            return ""

        lines = []
        for message in context:
            role = message.get("role", "unknown")
            content = message.get("content", "")
            if content:
                lines.append(f"{role}: {content}")

        return "\n".join(lines)

    def _count_context_tokens(self, context: List[Dict[str, Any]]) -> int:
        """
        计算上下文的总 token 数

        Args:
            context: 上下文消息列表

        Returns:
            总 token 数量
        """
        total_tokens = 0
        for message in context:
            content = message.get("content", "")
            if content:
                total_tokens += self._estimate_tokens(content)
        return total_tokens

    def should_compact(self, context_text: str) -> bool:
        """
        判断是否需要压缩上下文

        当上下文 token 数超过阈值的 70% 时返回 True。

        Args:
            context_text: 上下文文本（可以是单个消息或整个对话历史）

        Returns:
            True 表示需要压缩，False 表示不需要

        Example:
            >>> long_text = "A" * 70000  # 约 20000 tokens
            >>> compactor.should_compact(long_text)
            True
        """
        if not context_text:
            return False

        current_tokens = self._estimate_tokens(context_text)
        threshold_tokens = int(self.config.max_tokens * self.config.threshold)

        return current_tokens > threshold_tokens

    def _rule_based_snip(self, context: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Layer 1: 基于规则的裁剪

        执行以下裁剪规则：
        1. 保留最近 N 轮对话（preserve_last_n）
        2. 截断超过 32KB 的输出消息
        3. 移除空白行和纯注释内容

        Args:
            context: 原始上下文消息列表

        Returns:
            裁剪后的上下文消息列表

        Note:
            - 一轮对话 = user + assistant 各一条消息
            - system 消息始终保留
            - 裁剪后的消息保持原有顺序
        """
        if not context:
            return []

        result = []

        # 分离 system 消息和其他消息
        system_messages = []
        conversation_messages = []

        for message in context:
            role = message.get("role", "")
            if role == "system":
                system_messages.append(message.copy())
            else:
                conversation_messages.append(message.copy())

        # 保留最近 N 轮对话
        # 从后往前找，每轮包含 1 个 user + 1 个 assistant
        preserve_count = self.config.preserve_last_n * 2  # 每轮 2 条消息
        recent_messages = conversation_messages[-preserve_count:] if preserve_count > 0 else []

        # 处理每条消息
        for message in recent_messages:
            content = message.get("content", "")

            # 规则 2: 截断超过 32KB 的输出
            if len(content) > self.config.max_output_length:
                content = content[:self.config.max_output_length]
                # 尝试在完整句子处截断
                last_period = content.rfind(".", 0, self.config.max_output_length)
                if last_period > self.config.max_output_length * 0.9:
                    content = content[:last_period + 1] + " [truncated]"
                else:
                    content += " [truncated]"

            # 规则 3: 移除空白行
            lines = content.split("\n")
            non_empty_lines = [
                line for line in lines
                if line.strip() and not self._is_comment_line(line)
            ]

            if non_empty_lines:
                message["content"] = "\n".join(non_empty_lines)
                result.append(message)

        # system 消息放在最前面
        return system_messages + result

    def _is_comment_line(self, line: str) -> bool:
        """
        判断是否为注释行

        Args:
            line: 单行文本

        Returns:
            True 表示是注释行，False 表示不是
        """
        stripped = line.strip()
        if not stripped:
            return True

        # 常见注释模式
        comment_patterns = [
            r"^#",           # Python/Shell 注释
            r"^//",          # C/JS 单行注释
            r"^/\*",         # C/JS 块注释开始
            r"^\*",          # 块注释 continuation
            r"^--",          # SQL/Lua 注释
            r"^<!--",        # HTML 注释
            r"^;\\s",        # Lisp 注释
        ]

        return any(re.match(pattern, stripped) for pattern in comment_patterns)

    def _ai_summarize(
        self,
        context: List[Dict[str, Any]],
        llm_client: Optional[Any] = None
    ) -> List[Dict[str, Any]]:
        """
        Layer 2: AI 摘要压缩

        调用 LLM 生成上下文摘要，替换旧对话为系统消息。

        压缩策略：
        1. 保留最近 N 轮对话
        2. 将旧对话转换为文本
        3. 调用 LLM 生成 200 字摘要
        4. 将摘要作为 system 消息插入

        Args:
            context: 原始上下文消息列表
            llm_client: LLM 客户端实例，必须实现 chat/completions 接口

        Returns:
            压缩后的上下文消息列表

        Raises:
            ValueError: 当 llm_client 为 None 时
            RuntimeError: 当 LLM 调用失败时

        Example:
            >>> compressed = compactor._ai_summarize(context, llm_client)
            >>> # 第一条消息为摘要 system 消息
            >>> assert compressed[0]["role"] == "system"
        """
        if llm_client is None:
            raise ValueError("llm_client is required for AI summarization")

        if not context:
            return []

        # 保留最近 N 轮对话
        preserved = self._rule_based_snip(context)

        # 找出需要摘要的旧对话
        messages_to_summarize = []
        preserve_threshold = self.config.preserve_last_n * 2

        # 从原始上下文中找出要被摘要的部分（排除最近保留的）
        non_system_messages = [m for m in context if m.get("role") != "system"]
        if len(non_system_messages) > preserve_threshold:
            messages_to_summarize = non_system_messages[:-preserve_threshold]

        if not messages_to_summarize:
            return preserved

        # 转换为文本
        old_conversation_text = self._context_to_text(messages_to_summarize)

        if not old_conversation_text.strip():
            return preserved

        # 构建摘要请求
        summary_prompt = (
            f"Please summarize the following conversation history in about {self.config.ai_summary_max_tokens} Chinese characters. "
            f"Focus on key information, decisions, and context that should be preserved. "
            f"Output ONLY the summary, no additional text.\n\n"
            f"Conversation:\n{old_conversation_text}"
        )

        try:
            # 调用 LLM 生成摘要
            summary = self._call_llm(llm_client, summary_prompt)

            # 创建摘要 system 消息
            summary_message = {
                "role": "system",
                "content": f"[Conversation Summary] {summary}"
            }

            # 组合：摘要 + 保留的最近对话
            return [summary_message] + preserved

        except Exception as e:
            # LLM 调用失败时降级到规则裁剪
            print(f"Warning: AI summarization failed: {e}. Falling back to rule-based snip.")
            return preserved

    def _call_llm(self, llm_client: Any, prompt: str, max_tokens: int = 300) -> str:
        """
        调用 LLM 生成文本

        支持两种客户端接口：
        1. OpenAI 风格：client.chat.completions.create(...)
        2. 简化风格：client.chat(prompt, ...)

        Args:
            llm_client: LLM 客户端实例
            prompt: 提示文本
            max_tokens: 最大生成 token 数

        Returns:
            LLM 生成的文本

        Raises:
            RuntimeError: 当客户端接口不支持时
        """
        # 尝试 OpenAI 风格接口
        if hasattr(llm_client, "chat") and hasattr(llm_client.chat, "completions"):
            response = llm_client.chat.completions.create(
                model=getattr(llm_client, "model", "gpt-3.5-turbo"),
                messages=[{"role": "user", "content": prompt}],
                max_tokens=max_tokens,
                temperature=0.3,
            )
            return response.choices[0].message.content.strip()

        # 尝试简化接口
        elif hasattr(llm_client, "chat"):
            result = llm_client.chat(prompt, max_tokens=max_tokens)
            if isinstance(result, dict):
                return result.get("content", "").strip()
            return str(result).strip()

        # 尝试 completions 接口
        elif hasattr(llm_client, "completions"):
            response = llm_client.completions.create(
                model=getattr(llm_client, "model", "gpt-3.5-turbo"),
                prompt=prompt,
                max_tokens=max_tokens,
            )
            return response.choices[0].text.strip()

        else:
            raise RuntimeError(
                "Unsupported LLM client interface. "
                "Expected OpenAI-style (chat.completions.create) or simplified (chat) interface."
            )

    def compact(
        self,
        context: List[Dict[str, Any]],
        llm_client: Optional[Any] = None
    ) -> List[Dict[str, Any]]:
        """
        执行两层压缩

        压缩流程：
        1. 检查是否需要压缩（基于 token 阈值）
        2. Layer 1: 应用规则裁剪
        3. 如果仍然超过阈值且提供 llm_client，执行 Layer 2: AI 摘要

        Args:
            context: 原始上下文消息列表
            llm_client: LLM 客户端实例（可选，用于 AI 摘要）

        Returns:
            压缩后的上下文消息列表

        Raises:
            ValueError: 当上下文为空时

        Example:
            >>> context = [{"role": "user", "content": "..."}, ...]
            >>> compressed = compactor.compact(context, llm_client)
            >>> len(compressed) < len(context)  # 压缩后更短
            True
        """
        if not context:
            raise ValueError("Cannot compact empty context")

        # 检查是否需要压缩
        context_text = self._context_to_text(context)
        if not self.should_compact(context_text):
            # 不需要压缩，但应用基础规则裁剪
            return self._rule_based_snip(context)

        # Layer 1: 规则裁剪
        layer1_result = self._rule_based_snip(context)

        # 检查 Layer 1 后是否仍需要压缩
        layer1_text = self._context_to_text(layer1_result)
        if not self.should_compact(layer1_text):
            return layer1_result

        # Layer 2: AI 摘要（需要 llm_client）
        if llm_client is not None:
            return self._ai_summarize(context, llm_client)
        else:
            # 没有 llm_client 时返回 Layer 1 结果
            return layer1_result

    def get_compression_stats(self, original: List[Dict], compressed: List[Dict]) -> Dict[str, Any]:
        """
        获取压缩统计信息

        Args:
            original: 原始上下文
            compressed: 压缩后的上下文

        Returns:
            包含压缩统计的字典
        """
        original_tokens = self._count_context_tokens(original)
        compressed_tokens = self._count_context_tokens(compressed)

        reduction = original_tokens - compressed_tokens
        reduction_rate = (reduction / original_tokens * 100) if original_tokens > 0 else 0

        return {
            "original_messages": len(original),
            "compressed_messages": len(compressed),
            "original_tokens": original_tokens,
            "compressed_tokens": compressed_tokens,
            "tokens_saved": reduction,
            "reduction_rate": f"{reduction_rate:.1f}%",
        }


# 便捷函数
def quick_compress(
    context: List[Dict[str, Any]],
    max_tokens: int = 100000,
    threshold: float = 0.7,
    preserve_last_n: int = 10,
    llm_client: Optional[Any] = None
) -> List[Dict[str, Any]]:
    """
    快速压缩上下文

    便捷函数，无需显式创建 ContextCompactor 实例。

    Args:
        context: 上下文消息列表
        max_tokens: 最大 token 数
        threshold: 触发阈值
        preserve_last_n: 保留轮数
        llm_client: LLM 客户端

    Returns:
        压缩后的上下文

    Example:
        >>> compressed = quick_compress(context, llm_client=client)
    """
    compactor = ContextCompactor(
        max_tokens=max_tokens,
        threshold=threshold,
        preserve_last_n=preserve_last_n
    )
    return compactor.compact(context, llm_client)
