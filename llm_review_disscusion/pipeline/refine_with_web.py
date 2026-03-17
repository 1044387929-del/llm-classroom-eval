# -*- coding: utf-8 -*-
"""
精修后可选步骤：让大模型尝试联网搜索，对语句中过于突兀、疑似错误的表达进行猜测与纠正。
提示词由 LangChain 的 ChatPromptTemplate 管理；深层、浅层精修均可接入。
"""
import json
import logging
from django.conf import settings
import requests
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_openai import ChatOpenAI

logger = logging.getLogger(__name__)

# ---------- LangChain 提示词模板（联网纠错两步） ----------
# 第一步：检测需要核实的表述并生成搜索词。占位符：{blocks} = 发言列表文本
DETECT_SYSTEM = """你是一个转写质检助手。任务是从发言列表中找出「过于突兀、疑似错误、专有名词或需要核实」的表述。
对每处给出一个简短的 search_query（用于联网搜索，例如人名、术语、事件名、可能有误的词语）。
输出严格为 JSON 数组，每项 {"index": 发言序号0起, "phrase": "原文片段", "search_query": "搜索关键词"}。
若无此类表述则输出 []。不要 markdown、不要解释。"""

DETECT_USER_TEMPLATE = """请检查以下发言，找出需要联网核实或纠正的表述，并给出 search_query。

【发言列表】
{blocks}

【要求】输出仅一个 JSON 数组，如 [{"index":0,"phrase":"...","search_query":"..."}] 或 []。"""

# 第二步：结合搜索结果纠正。占位符：{blocks} = 原文发言，{search_results} = 联网搜索摘要
CORRECT_SYSTEM = """你是一个转写纠错助手。根据「原文发言」与「联网搜索摘要」，对过于突兀、错误或不通顺的表述进行猜测与纠正。
规则：保持 speaker 与顺序；只改确有问题的部分，不要过度发挥；可依据搜索摘要补全专有名词、修正明显错误。
输出严格为 JSON 数组，每项 {"speaker": "xxx", "text": "纠正后的一句"}。不要 markdown、不要解释。"""

CORRECT_USER_TEMPLATE = """【原文发言】
{blocks}

【联网搜索摘要】
{search_results}

【要求】输出仅一个 JSON 数组，每项 {"speaker": "...", "text": "..."}，条数与原文一致。"""

# 使用 LangChain ChatPromptTemplate 统一管理，便于修改与版本化
WEB_REFINE_DETECT_PROMPT = ChatPromptTemplate.from_messages([
    ("system", DETECT_SYSTEM),
    ("human", DETECT_USER_TEMPLATE),
])
WEB_REFINE_CORRECT_PROMPT = ChatPromptTemplate.from_messages([
    ("system", CORRECT_SYSTEM),
    ("human", CORRECT_USER_TEMPLATE),
])


def _is_web_refine_configured():
    """是否开启联网纠错且 LLM 已配置。"""
    enabled = getattr(settings, "REFINE_WEB_SEARCH_ENABLED", False)
    if not enabled:
        return False
    api_key = getattr(settings, "OPENAI_API_KEY", None) or getattr(settings, "SENTENCE_MERGE_LLM_API_KEY", None)
    return bool(api_key and str(api_key).strip())


def _search_web(query: str, timeout: int = 5) -> str:
    """
    联网搜索，返回摘要文本（DuckDuckGo Instant Answer，无需 key）。
    失败返回空字符串。
    """
    if not query or not query.strip():
        return ""
    try:
        r = requests.get(
            "https://api.duckduckgo.com/",
            params={"q": query.strip()[:200], "format": "json"},
            timeout=timeout,
        )
        r.raise_for_status()
        data = r.json()
        parts = []
        if data.get("AbstractText"):
            parts.append(data["AbstractText"])
        for t in (data.get("RelatedTopics") or [])[:3]:
            if isinstance(t, dict) and t.get("Text"):
                parts.append(t["Text"])
            elif isinstance(t, str):
                parts.append(t)
        return "\n".join(parts).strip() if parts else ""
    except Exception as e:
        logger.debug("联网搜索失败 query=%s: %s", query[:50], e)
        return ""


def _build_blocks_text(utterances: list) -> str:
    """把 utterances 转成「发言列表」文本。"""
    lines = []
    for i, u in enumerate(utterances):
        if not isinstance(u, dict):
            continue
        speaker = str(u.get("speaker") or "").strip() or "未知"
        text = (u.get("text") or "").strip()
        if text:
            lines.append(f"[{i}] [{speaker}] {text}")
    return "\n".join(lines) if lines else ""


def _parse_llm_json(content: str):
    """从模型返回中解析 JSON，兼容 markdown 代码块。"""
    raw = (content or "").strip()
    if "```" in raw:
        start = raw.find("```")
        if start >= 0:
            rest = raw[start + 3:].strip()
            if rest.lower().startswith("json"):
                rest = rest[4:].strip()
            end = rest.find("```")
            raw = rest[:end].strip() if end >= 0 else rest
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def _get_llm():
    """与 sentence_merge_llm 共用同一套 LLM 配置。"""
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


def correct_abrupt_with_web(utterances: list) -> list:
    """
    对精修后的发言列表做「联网搜索 + 大模型纠错」：找出突兀/疑似错误表述，联网核实，再纠正。
    成功返回纠正后的 list[dict]（保留 speaker/text，尽量保留 start/end）；失败或未配置返回原列表。
    """
    if not utterances or not _is_web_refine_configured():
        return utterances
    blocks_text = _build_blocks_text(utterances)
    if not blocks_text:
        return utterances

    llm = _get_llm()
    max_searches = int(getattr(settings, "REFINE_WEB_SEARCH_MAX_QUERIES", None) or 5)
    search_timeout = int(getattr(settings, "REFINE_WEB_SEARCH_TIMEOUT", None) or 5)

    try:
        # 第一步：让模型列出需要核实的表述与搜索词
        chain_detect = WEB_REFINE_DETECT_PROMPT | llm | StrOutputParser()
        detect_out = chain_detect.invoke({"blocks": blocks_text})
        detect_list = _parse_llm_json(detect_out)
        if not isinstance(detect_list, list):
            detect_list = []
        queries = []
        seen = set()
        for item in detect_list[: max_searches + 5]:
            if not isinstance(item, dict):
                continue
            q = (item.get("search_query") or "").strip()
            if q and q not in seen:
                seen.add(q)
                queries.append(q)
                if len(queries) >= max_searches:
                    break
        # 联网搜索，汇总摘要
        search_parts = []
        for q in queries:
            snippet = _search_web(q, timeout=search_timeout)
            if snippet:
                search_parts.append(f"[{q}]\n{snippet}")
        search_results = "\n\n".join(search_parts).strip() if search_parts else "（无有效搜索结果）"

        # 第二步：结合原文与搜索摘要，输出纠正后的发言列表
        chain_correct = WEB_REFINE_CORRECT_PROMPT | llm | StrOutputParser()
        correct_out = chain_correct.invoke({"blocks": blocks_text, "search_results": search_results})
        corrected_list = _parse_llm_json(correct_out)
        if not isinstance(corrected_list, list) or len(corrected_list) == 0:
            return utterances
        # 保持与原文条数一致，不足用原文补
        result = []
        for i, u in enumerate(utterances):
            base = dict(u) if isinstance(u, dict) else {}
            if i < len(corrected_list) and isinstance(corrected_list[i], dict):
                c = corrected_list[i]
                base["speaker"] = str(c.get("speaker") or base.get("speaker") or "").strip()
                base["text"] = str(c.get("text") or base.get("text") or "").strip()
            result.append(base)
        return result if result else utterances
    except Exception as e:
        logger.warning("联网纠错失败，返回原文: %s", e)
        return utterances
