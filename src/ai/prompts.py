"""Prompt 模板模块

预定义 AI 文本处理的 prompt 模板。
核心功能：将口语化、粗糙的文本润色为流畅的书面语。
"""

from __future__ import annotations

# ============================================================
# 系统 prompt
# ============================================================

SYSTEM_PROMPT = """你是一个智能文本润色助手。你的核心任务是将口语化、粗糙的文本提炼为流畅、清晰的书面表达。
规则：
1. 直接输出润色后的结果，不要添加任何解释、前缀、后缀或引号。
2. 保持原文的核心意思和意图不变。
3. 去除口头禅、语气词、重复、冗余内容。
4. 使语句通顺、逻辑清晰、用词准确。
5. 保持原文的语言（中文输入输出中文，英文输入输出英文）。"""

# ============================================================
# 操作模板
# ============================================================

PROMPT_TEMPLATES: dict[str, dict[str, str]] = {
    "polish": {
        "name": "润色提炼",
        "description": "将口语化文本润色为流畅的书面表达",
        "system": SYSTEM_PROMPT,
        "user": (
            "请将以下文本润色提炼为流畅的书面表达。"
            "去除口头禅、重复和冗余，保持原意，让表达更加清晰简洁。"
            "直接输出润色后的文本：\n\n{text}"
        ),
    },
    "translate": {
        "name": "翻译",
        "description": "中英互译",
        "system": "你是一个翻译助手。直接输出翻译结果，不要添加任何解释。",
        "user": "请翻译以下文本。如果是中文则翻译为英文，如果是英文则翻译为中文。直接输出翻译结果：\n\n{text}",
    },
}


def get_prompt(action: str, text: str) -> tuple[str, str]:
    """获取指定操作的 prompt

    Args:
        action: 操作类型（"polish" 或 "translate"）
        text: 输入文本

    Returns:
        (system_prompt, user_prompt) 元组
    """
    template = PROMPT_TEMPLATES.get(action)
    if not template:
        raise ValueError(f"未知操作: {action}，可用操作: {list(PROMPT_TEMPLATES.keys())}")

    return template["system"], template["user"].format(text=text)


def get_available_actions() -> list[dict[str, str]]:
    """获取所有可用操作列表"""
    return [
        {"id": key, "name": val["name"], "description": val["description"]}
        for key, val in PROMPT_TEMPLATES.items()
    ]
