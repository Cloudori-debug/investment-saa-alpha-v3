"""매매신호 옆 작은 신호등 + SoT 수량 — 시인성만 · 점수·target 불변.

수량 SoT (`BUY_SELL_MAP`): 사기≤33% · 줄이기25% · 환금50% · 전량100% · 유지0%.
st.dataframe용 유니코드 · HTML 보드용 점(dot).
"""

from __future__ import annotations

import re
from typing import Literal

Tone = Literal["buy", "sell", "trim", "cash", "hold", "wait", "clear", "neutral"]

# dataframe / TSV · 이모지 신호등
LIGHT: dict[Tone, str] = {
    "buy": "🟢",
    "sell": "🔴",
    "trim": "🟠",
    "cash": "🟠",
    "hold": "🟡",
    "wait": "⚪",
    "clear": "🟣",
    "neutral": "⚫",
}

# 종목자리=100 · 합산 아님
# clear(정리)=수량0·제안밖 장부행 · HTS 매도% 아님 (trade_desk ACTION_CLEAR)
SIZE: dict[Tone, str] = {
    "buy": "≤33%",
    "sell": "100%",
    "trim": "25%",
    "cash": "50%",
    "hold": "0%",
    "wait": "매수금지",
    "clear": "매도아님·장부",
    "neutral": "",
}

_HTML_COLOR: dict[Tone, str] = {
    "buy": "#16a34a",
    "sell": "#dc2626",
    "trim": "#ea580c",
    "cash": "#ea580c",
    "hold": "#ca8a04",
    "wait": "#94a3b8",
    "clear": "#7c3aed",
    "neutral": "#64748b",
}

_LIGHT_CHARS = set(LIGHT.values())
_SIZE_RE = re.compile(r"(≤\s*)?\d+(\.\d+)?\s*%|매수금지|매도아님")


def _strip_lights(text: str) -> str:
    s = text
    for ch in _LIGHT_CHARS:
        s = s.replace(ch, "")
    return s.strip()


def classify_signal(text: object) -> Tone:
    """할 일·배지·stance 문구 → 신호등 톤 (환금=cash · 줄이기=trim 분리)."""
    raw = _strip_lights(str(text or ""))
    if not raw:
        return "neutral"
    s = raw.strip()
    low = s.lower()

    # 환금을 줄이기보다 먼저 (둘 다 주황) · 트레일* = 단기 전용 접두
    if (
        s.startswith(("환금", "절반", "Cash", "트레일환금"))
        or "cash_half" in low
        or "환금" in s
    ):
        return "cash"
    if (
        s.startswith(("팔기", "전량", "트레일전량"))
        or "exit" in low
        or s == "매도"
    ):
        return "sell"
    if (
        s.startswith(("줄이기", "축소", "Trim", "상한줄이기", "트레일줄이기"))
        or "trim" in low
    ):
        return "trim"
    if s.startswith(("사기", "매수", "조건부사기", "추가")) or s in {
        "buy",
        "add_ready",
    }:
        return "buy"
    if s.startswith(("슬롯 재검토", "Soft 교체")):
        return "hold"
    if s.startswith(("보류", "패스", "미정", "슬롯 밖", "관찰", "대기")):
        return "wait"
    if s.startswith(("정리", "부적격", "Ineligible", "차단")):
        return "clear"
    if s.startswith(("유지", "보유", "Hold", "손대지", "보유참조")):
        return "hold"
    if "전량" in s or "Exit" in s:
        return "sell"
    if "줄이" in s:
        return "trim"
    if "사기" in s or "매수" in s:
        return "buy"
    if "보류" in s or "패스" in s:
        return "wait"
    if "유지" in s:
        return "hold"
    return "neutral"


def size_for_signal(text: object) -> str:
    """SoT 수량 꼬리표. 이미 %가 있으면 빈 문자열."""
    raw = _strip_lights(str(text or ""))
    if not raw:
        return ""
    if _SIZE_RE.search(raw):
        return ""
    return SIZE.get(classify_signal(raw), "") or ""


def light_glyph(text: object) -> str:
    return LIGHT[classify_signal(text)]


def format_action_label(text: object, *, with_size: bool = True) -> str:
    """등 + 할 일 + (수량). 등이 이미 있으면 유지·수량만 보강."""
    s = str(text or "").strip()
    if not s:
        return s
    body = _strip_lights(s)
    tone = classify_signal(body)
    glyph = LIGHT[tone]
    size = size_for_signal(body) if with_size else ""
    if size and size not in body:
        body = f"{body} {size}".strip()
    return f"{glyph} {body}".strip()


def with_light(text: object, *, with_size: bool = True) -> str:
    """앞에 신호등(+SoT 수량)을 붙인다."""
    return format_action_label(text, with_size=with_size)


def light_html(text: object, *, label: str | None = None, with_size: bool = True) -> str:
    """작은 원 + 라벨(+수량) HTML."""
    from html import escape

    raw = label if label is not None else str(text or "").strip()
    shown = format_action_label(raw, with_size=with_size)
    tone = classify_signal(raw)
    color = _HTML_COLOR[tone]
    # glyph는 CSS 점으로 대체 · 텍스트에서 이모지 제거
    shown_txt = _strip_lights(shown)
    return (
        f'<span class="pf-sig-light" title="{escape(tone)}">'
        f'<span class="pf-sig-dot" style="background:{color}"></span>'
        f"{escape(shown_txt or '—')}</span>"
    )


__all__ = [
    "LIGHT",
    "SIZE",
    "Tone",
    "classify_signal",
    "format_action_label",
    "light_glyph",
    "light_html",
    "size_for_signal",
    "with_light",
]
