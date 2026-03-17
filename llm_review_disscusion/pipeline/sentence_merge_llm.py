# -*- coding: utf-8 -*-
"""
精修前的「碎片合并」可选方案：用 LLM 把按时间块切碎的转写合并成语义完整的句子，并可轻度改写。

使用方式：由 pipeline.runner._merge_for_refine 调用；若本模块未配置 LLM 或调用失败，
runner 会回退到按句末标点（。？！等）的规则合并 _merge_utterances_to_sentences，保证精修前
始终有一层合并，避免把半句话直接交给精修接口。

提示词由 LangChain ChatPromptTemplate 管理，便于修改与版本化；输出要求「一句一义、句与句无交集」。
"""
import json
import logging
from django.conf import settings

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_openai import ChatOpenAI

logger = logging.getLogger(__name__)

# ---------- LangChain 提示词模板 ----------
# 系统角色：定义任务与规则，统一由 LangChain 管理便于后续修改与版本化
SYSTEM_PROMPT = """你是一个转写后处理助手。任务是把「按时间块切分」的转写碎片合并成语义完整、自然的句子。
规则：
1. 向前看、向后看：结合上下文判断哪里是一句的结束、哪里是下一句的开始。
2. 及时合并：把明显属于同一句的碎片合并成一条；若某条已完整则保留为一条。
3. 可做合适猜测与改写：补全明显被截断的词语、顺滑语序、修正口语重复，但不要改变原意或添加新信息。
4. 每条必须保留说话人 speaker（原样使用传入的 speaker 标识）。
5. 句子独立、无交集：输出的每条句子语义独立，句与句之间不重复、不交叉，一句一义。
输出：严格为 JSON 数组，每项仅包含 {"speaker": "xxx", "text": "完整的一句"}，不要 markdown、不要解释。"""

# 用户消息模板：占位符 {blocks} 由调用时填入按块顺序的转写片段
USER_PROMPT_TEMPLATE = """下面是一段按时间块切分的转写，可能从语义中间截断。请按规则合并并输出 JSON 数组。

【按块顺序的片段】
{blocks}

【要求】输出仅一个 JSON 数组，每项 {"speaker": "...", "text": "..."}，不要其他内容。"""

# 使用 LangChain ChatPromptTemplate 管理 system + user 两条消息
SENTENCE_MERGE_PROMPT = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PROMPT),
    ("human", USER_PROMPT_TEMPLATE),
])


def _is_llm_configured():
    """是否已配置 LLM（API Key 与开关）。"""
    api_key = getattr(settings, "OPENAI_API_KEY", None) or getattr(settings, "SENTENCE_MERGE_LLM_API_KEY", None)
    if not api_key or not str(api_key).strip():
        return False
    enabled = getattr(settings, "SENTENCE_MERGE_LLM_ENABLED", None)
    if enabled is not None and not enabled:
        return False
    return True


def _build_blocks_text(utterances: list) -> str:
    """把 utterances 转成给 LLM 看的「按块顺序的片段」文本。"""
    lines = []
    for i, u in enumerate(utterances):
        if not isinstance(u, dict):
            continue
        speaker = str(u.get("speaker") or "").strip() or "未知"
        text = (u.get("text") or "").strip()
        if not text:
            continue
        lines.append(f"[{i + 1}] [{speaker}] {text}")
    return "\n".join(lines) if lines else ""


def _parse_llm_json(content: str):
    """
    从模型返回的 content 中解析 JSON 数组。
    允许被 markdown 代码块包裹，尝试去掉后再解析。
    """
    raw = (content or "").strip()
    # 常见：```json ... ``` 或 ``` ... ```
    if "```" in raw:
        start = raw.find("```")
        if start >= 0:
            rest = raw[start + 3:].strip()
            if rest.lower().startswith("json"):
                rest = rest[4:].strip()
            end = rest.find("```")
            if end >= 0:
                raw = rest[:end].strip()
            else:
                raw = rest
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def _get_llm():
    """根据 settings 构建 LangChain ChatOpenAI 实例（仅在有配置时使用）。"""
    api_key = (getattr(settings, "OPENAI_API_KEY", None) or getattr(settings, "SENTENCE_MERGE_LLM_API_KEY", None) or "").strip()
    base_url = (getattr(settings, "OPENAI_BASE_URL", None) or getattr(settings, "SENTENCE_MERGE_LLM_BASE_URL", None) or "https://api.openai.com/v1").rstrip("/")
    model = getattr(settings, "SENTENCE_MERGE_LLM_MODEL", None) or "gpt-4o-mini"
    timeout = int(getattr(settings, "SENTENCE_MERGE_LLM_TIMEOUT", None) or 30)
    return ChatOpenAI(
        model=model,
        openai_api_key=api_key,
        openai_api_base=base_url,
        temperature=0.2,
        max_tokens=2048,
        request_timeout=timeout,
    )


def merge_fragments_with_llm(utterances: list) -> list | None:
    """
    用 LLM 将按时间块切碎的 utterances 合并成语义完整的句子，并可做适当顺滑改写。

    输入：list[dict]，每项含 speaker、text、start、end（转写碎片）。
    输出：成功时 list[dict]，每项含 speaker、text、start、end（合并后的句子）；失败或未配置返回 None。
    时间处理：LLM 只返回 speaker/text，这里在原文时间范围 [first_start, last_end] 内按句数均分，
    精修阶段会再次按比例分配，此处仅保证每条有合法 start/end 即可。
    """
    if not utterances or not _is_llm_configured():
        return None
    blocks_text = _build_blocks_text(utterances)
    if not blocks_text:
        return None

    try:
        llm = _get_llm()
        # LCEL：提示词模板 -> LLM -> 字符串输出
        chain = SENTENCE_MERGE_PROMPT | llm | StrOutputParser()
        content = chain.invoke({"blocks": blocks_text})
        if not content or not isinstance(content, str):
            logger.warning("LLM 合并句子：返回为空或非字符串")
            return None
        parsed = _parse_llm_json(content)
        if not isinstance(parsed, list) or len(parsed) == 0:
            logger.warning("LLM 合并句子：解析结果非非空数组 content=%s", content[:200])
            return None
        # 规范为 list[dict]，补全 speaker/text，并在原文时间范围内均分 start/end
        result = []
        first_start = utterances[0].get("start") if utterances and isinstance(utterances[0], dict) else 0
        last_end = utterances[-1].get("end") if utterances and isinstance(utterances[-1], dict) else 0
        n = len(parsed)
        for i, item in enumerate(parsed):
            if not isinstance(item, dict):
                continue
            speaker = str(item.get("speaker") or "").strip() or (utterances[0].get("speaker") if utterances else "")
            text = str(item.get("text") or "").strip()
            if not text:
                continue
            # 在 [first_start, last_end] 内均分，供精修阶段使用；精修后会再次按比例重算
            if n > 1 and last_end is not None and first_start is not None:
                seg = (last_end - first_start) / n
                start = first_start + i * seg
                end = first_start + (i + 1) * seg
            else:
                start, end = first_start, last_end
            result.append({
                "speaker": speaker,
                "text": text,
                "start": start,
                "end": end,
            })
        return result if result else None
    except Exception as e:
        logger.warning("LLM 合并句子失败: %s", e)
        return None
