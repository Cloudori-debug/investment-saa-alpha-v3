"""오늘 매매 · 무엇을/얼마나 (Review-only · target 불변).

착각 제거(전량·사기 오표시) 뒤에도 Soft 매집 목표·오늘 한도가 보이게 한다.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

from alpha_system.proposal_chart import norm_ticker
from alpha_system.ui.services.trade_signal_light import size_for_signal


def soft_held_flat_sets(
    soft_tickers: Sequence[object] | set[str] | None,
    *,
    holdings: Sequence[tuple[str, str, float]] | None = None,
    qty_by_ticker: dict[str, float] | None = None,
) -> tuple[set[str], set[str]]:
    """Soft 티커 → (실보유 qty>0, 플랫 수량0·미보유).

    표시 SoT · Soft 제안·target 불변.
    """
    soft: set[str] = set()
    for t in soft_tickers or ():
        if isinstance(t, str):
            tk = norm_ticker(t)
        elif isinstance(t, (list, tuple)) and t:
            tk = norm_ticker(t[0])
        else:
            tk = norm_ticker(getattr(t, "ticker", None))
        if tk:
            soft.add(tk)
    qty: dict[str, float] = {
        (norm_ticker(k) or ""): float(v)
        for k, v in dict(qty_by_ticker or {}).items()
        if norm_ticker(k)
    }
    for item in holdings or ():
        if len(item) < 3:
            continue
        tk = norm_ticker(item[0])
        if not tk:
            continue
        try:
            qty[tk] = float(item[2])
        except (TypeError, ValueError):
            continue
    held = {tk for tk in soft if float(qty.get(tk, 0.0) or 0.0) > 0.0}
    flat = {tk for tk in soft if tk not in held}
    return held, flat


@dataclass(frozen=True)
class SoftDeskPlan:
    market: str
    soft_slots: int
    soft_held: int  # Soft 티커 중 실수량>0
    soft_flat: int  # Soft 티커 중 수량0
    hold_min: int
    hold_max: int
    today_buy_max: int
    today_buy_open: int  # 오늘 Soft 사기 가능 잔여(힌트 기준)
    activist_today_max: int
    market_soft_budget_pct: float  # 알파북 대비 Soft 시장 예산 %
    per_name_soft_pct: float | None  # Soft 이퀄 대략 %
    proposal_n: int


def build_soft_desk_plan(
    ctx: Any,
    *,
    holdings: Sequence[tuple[str, str, float]] | None = None,
    soft_hints: dict[str, Any] | None = None,
) -> SoftDeskPlan:
    """중기 Soft 매집·오늘 한도 스냅샷."""
    from alpha_system.ui.services.alpha_book_ops import load_alpha_book_ops
    from alpha_system.ui.services.alpha_envelope_board import market_sleeve_share

    root = Path(getattr(ctx, "root", ".") or ".")
    mkt = str(getattr(ctx, "screen_market", None) or "KOSPI")
    pol = load_alpha_book_ops(root)
    soft_rows = list(getattr(ctx, "portfolio_rows", None) or [])
    soft_tks = {
        tk
        for r in soft_rows
        if (tk := norm_ticker(getattr(r, "ticker", None)))
    }
    if holdings is None:
        holdings = []
    held_set, flat_set = soft_held_flat_sets(soft_tks, holdings=holdings)
    soft_held = len(held_set)
    soft_flat = len(flat_set)
    today_max = int(pol.funnel.today_buy_names_max)
    open_slots = 0
    if soft_hints:
        open_slots = sum(
            1
            for h in soft_hints.values()
            if getattr(h, "today_slot", False)
            and str(getattr(h, "stance", "") or "")
            in {"사기", "조건부사기"}
        )
    budget = float(market_sleeve_share(root, mkt, "mid")) * 100.0
    n = max(1, int(pol.target_names) if mkt.upper().startswith("KOSPI") else int(pol.funnel.proposal_kosdaq))
    # Soft 시장 예산 ÷ 목표 종목 수 (이퀄 근사 · 제안 비중과 별개 안내)
    per = round(budget / float(n), 1) if n else None
    return SoftDeskPlan(
        market=mkt,
        soft_slots=len(soft_tks),
        soft_held=soft_held,
        soft_flat=soft_flat,
        hold_min=int(pol.funnel.hold_soft_min),
        hold_max=int(pol.funnel.hold_soft_max),
        today_buy_max=today_max,
        today_buy_open=int(open_slots),
        activist_today_max=int(pol.funnel.activist_today_buy_names_max),
        market_soft_budget_pct=round(budget, 1),
        per_name_soft_pct=per,
        proposal_n=len(soft_tks),
    )


def today_pct_label(action: str) -> str:
    """할 일 → 오늘 집행 수량 꼬리표."""
    raw = str(action or "").strip()
    for ch in ("🟢", "🔴", "🟠", "🟡", "⚪", "🟣", "⚫"):
        raw = raw.replace(ch, "")
    body = raw.strip()
    if body.startswith(("슬롯 재검토", "Soft 교체")):
        return "0%(이종목)"
    if body.startswith("정리"):
        return "매도아님"
    size = size_for_signal(body)
    return size or "—"


def human_with_how_much(
    *,
    action: str,
    human: str,
    soft_target_pct: float | None,
    held_label: str,
) -> str:
    """사람 열: 다음 행동 + Soft 매집 자리."""
    w = (
        f"Soft자리 {soft_target_pct:g}%"
        if soft_target_pct is not None
        else "Soft자리 —"
    )
    held = str(held_label or "")
    now = "현재 보유" if held == "보유" else "현재 0"
    act = str(action or "")
    base = str(human or "").strip() or "—"
    if act.startswith("슬롯 재검토") or act.startswith("Soft 교체"):
        return (
            f"이 종목 대기·신호대기 아님 · Soft 슬롯에서 빼고 새 Soft 승격 · "
            f"{w}→새 이름 이관 · {now} · "
            f"현금은 Soft 채울 때까지 단기채 임시파킹 · {base}"
        )
    if act.startswith("보류"):
        if "YAML" in base or "출구" in base:
            return (
                f"오늘 사지 않음 · 출구 YAML 승인 후 재판정 · "
                f"{w} · {now} · 승인 뒤 오늘≤33% · {base}"
            )
        return f"오늘 사지 않음 · {w} · {now} · {base}"
    if act.startswith("사기") or act.startswith("조건부"):
        return (
            f"HTS 분할 매수 · 오늘≤33% · {w} 향해 누적 · {base}"
        )
    if act.startswith("팔기"):
        return f"실보유만 · Soft 합산 금지 · {w} · {base}"
    if act in {"전량", "환금", "줄이기"} or act.startswith("트레일"):
        return f"실보유만 집행 · Soft 순위≠매도 · {w} · {base}"
    if act.startswith("정리"):
        return f"장부행 정리 · HTS 매도 아님 · {base}"
    if act.startswith("유지"):
        return f"손대지 않음 · {w} · {now} · {base}"
    return f"{base} · {w} · {now}"


def playbook_caption(plan: SoftDeskPlan) -> str:
    """오늘 매매 표 위 한 덩어리 안내."""
    gap = max(0, int(plan.hold_min) - int(plan.soft_held))
    mlab = "코스닥" if str(plan.market).upper().startswith("KOSDAQ") else "코스피"
    per = (
        f"종목당 Soft≈{plan.per_name_soft_pct:g}%(이퀄 근사)"
        if plan.per_name_soft_pct is not None
        else "종목당 Soft≈제안%"
    )
    fill = (
        f"목표 보유 {plan.hold_min}–{plan.hold_max}종 · 실보유 {plan.soft_held}종"
        + (f" · 부족 {gap}종" if gap else " · 보유 구간 OK")
    )
    cash_note = (
        "현금≈임시파킹(목표 아님) · Soft 교체·승격이 본문 · 신호 올 때까지 대기 금지"
        if int(plan.soft_held) <= 0 and int(plan.soft_flat) > 0
        else "미집행=단기채 파킹(전량 단기채 아님)"
    )
    return (
        f"{mlab} Soft 매집 · Soft슬롯 {plan.soft_slots}종"
        f"(플랫 {plan.soft_flat}) · {fill} · "
        f"시장 Soft예산≈{plan.market_soft_budget_pct:g}% · {per} · "
        f"오늘 Soft 신규 {plan.today_buy_open}/{plan.today_buy_max} · "
        f"행동주의≤{plan.activist_today_max} · "
        f"{cash_note} · target 자동기입 없음"
    )


def soft_exec_steps_html(plan: SoftDeskPlan | None = None) -> str:
    """오늘 매매 위 고정 4단계 · Soft OUT→승격→HTS→누적."""
    today_max = 2
    hold_lo, hold_hi = 4, 6
    if plan is not None:
        today_max = max(1, int(plan.today_buy_max))
        hold_lo = int(plan.hold_min)
        hold_hi = int(plan.hold_max)
    steps = (
        "① 전략 › Soft 운영에서 플랫 Soft OUT",
        "② 표 Soft 승격 중 출구 YAML·목표가 여유 되는 것만 Soft 편입",
        f"③ HTS 사기 ≤33% · 오늘 Soft≤{today_max} · Soft+행동주의 합산 금지",
        f"④ 실보유 {hold_lo}–{hold_hi}까지 누적 · 그 전엔 단기채 파킹 유지",
    )
    body = " · ".join(steps)
    return (
        '<div class="pf-hh-tip" role="note">'
        f"<b>오늘 Soft 순서</b> · {body} · Review-only · target 자동기입 없음"
        "</div>"
    )


def _replace_candidates(
    ctx: Any,
    *,
    soft_tickers: set[str],
    exclude: set[str] | None = None,
    limit: int = 4,
) -> list[tuple[str, str, float, float | None]]:
    """점수판 Soft 밖 상위 · (ticker, name, score, price)."""
    out: list[tuple[str, str, float, float | None]] = []
    soft = {norm_ticker(t) for t in soft_tickers if norm_ticker(t)}
    skip = set(soft)
    for t in exclude or set():
        tk = norm_ticker(t)
        if tk:
            skip.add(tk)
    for s in list(getattr(ctx, "scoreboard_rows", None) or []):
        tk = norm_ticker(getattr(s, "ticker", None))
        if not tk or tk in skip:
            continue
        name = str(getattr(s, "name", None) or tk)
        try:
            sc = float(getattr(s, "total_score", None) or 0.0)
        except (TypeError, ValueError):
            sc = 0.0
        px = getattr(s, "current_price", None)
        if px is None:
            px = getattr(s, "price", None)
        try:
            price = float(px) if px is not None else None
        except (TypeError, ValueError):
            price = None
        if price is not None and price <= 0:
            price = None
        out.append((tk, name, sc, price))
        if len(out) >= max(1, int(limit)):
            break
    return out


def guide_rows_for_today_book(
    ctx: Any,
    plan: SoftDeskPlan,
    *,
    trade_rows: Sequence[dict[str, object]] | None = None,
) -> list[dict[str, object]]:
    """Soft 구성 일관성 · Soft밖 점수판 종목을 종목 행으로 (안내 문구 행 금지)."""
    from alpha_system.ui.services.trade_signal_light import with_light

    gap = max(0, int(plan.hold_min) - int(plan.soft_held))
    # Soft 플랫 수만큼 또는 보유 부족분 · Soft 목표 상한까지
    need = max(gap, int(plan.soft_flat), int(plan.today_buy_max))
    need = min(max(need, 1), int(plan.hold_max))
    per = plan.per_name_soft_pct
    soft_tks = {
        tk
        for r in list(getattr(ctx, "portfolio_rows", None) or [])
        if (tk := norm_ticker(getattr(r, "ticker", None)))
    }
    already = {
        str(r.get("코드") or "")
        for r in (trade_rows or [])
        if str(r.get("코드") or "").strip()
    }
    cands = _replace_candidates(
        ctx, soft_tickers=soft_tks, exclude=already, limit=need
    )
    today_n = max(0, int(plan.today_buy_max))
    rows: list[dict[str, object]] = []
    for i, (tk, name, sc, price) in enumerate(cands, start=1):
        in_today = i <= today_n
        if in_today:
            # 할 일=사기(수량 SoT) · Soft 편입은 구분·사람 열
            action = "사기"
            today_pct = "≤33%"
            human = (
                f"①전략›승격(Soft 편입) ②HTS 사기≤33% · "
                f"Soft자리≈{per:g}% 향해 · 오늘 Soft {i}/{today_n} · "
                f"플랫 Soft 자리 이관 · Soft합산 금지"
                if per is not None
                else (
                    f"①전략›승격 ②HTS 사기≤33% · "
                    f"오늘 Soft {i}/{today_n}"
                )
            )
            signal = f"점수 {sc:g} · Soft 미편입 · 오늘 슬롯 {i}/{today_n}"
        else:
            action = "보류"
            today_pct = "매수금지"
            human = (
                f"오늘 Soft 한도 {today_n} 밖 · Soft자리≈{per:g}% 예약 · "
                f"목표 보유 {plan.hold_min}–{plan.hold_max} · "
                f"앞 슬롯 Soft 채운 뒤 승격"
                if per is not None
                else f"오늘 Soft 한도 {today_n} 밖 · 앞 슬롯 후 승격"
            )
            signal = f"점수 {sc:g} · Soft 미편입 · 한도 밖"
        rows.append(
            {
                "우선": i,
                "할 일": with_light(action),
                "오늘%": today_pct,
                "Soft목표%": per,
                "구분": "Soft 승격",
                "종목": name,
                "코드": tk,
                "보유": "—",
                "제안": "—",
                "비중": per,
                "현재가": price,
                "신호": signal,
                "사람": human,
            }
        )
    return rows


__all__ = [
    "SoftDeskPlan",
    "build_soft_desk_plan",
    "guide_rows_for_today_book",
    "human_with_how_much",
    "playbook_caption",
    "soft_exec_steps_html",
    "soft_held_flat_sets",
    "today_pct_label",
]
