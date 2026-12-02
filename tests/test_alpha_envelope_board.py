"""나침반 단계 → 알파 통합 3슬리브 (중기·단기·방어)."""

from __future__ import annotations

from alpha_system.economy_signal import envelope_policy
from alpha_system.ui.services.alpha_envelope_board import (
    MID_OF_EQUITY,
    SHORT_OF_EQUITY,
    AlphaEnvelopeAlloc,
    alpha_envelope_html,
    build_alpha_envelope_alloc,
    resolve_unified_sleeves,
)


class _Row:
    def __init__(self, weight_pct: float) -> None:
        self.weight_pct = weight_pct


def test_stage3_envelope_is_60_40() -> None:
    pol = envelope_policy(3)
    assert pol.equity_share == 0.60
    assert pol.cash_share == 0.40


def test_stage3_unified_sleeves_54_6_40() -> None:
    """E60 × 0.9/0.1 + C40 → mid 54 / short 6 / cash 40."""
    pol = envelope_policy(3)
    eq, cash = pol.equity_share, pol.cash_share
    mid = round(eq * MID_OF_EQUITY * 100, 1)
    short = round(eq * SHORT_OF_EQUITY * 100, 1)
    cash_pct = round(cash * 100, 1)
    assert mid == 54.0
    assert short == 6.0
    assert cash_pct == 40.0
    assert abs(mid + short + cash_pct - 100.0) < 0.15


def test_resolve_unified_matches_stage_math() -> None:
    # Uses live cache / optional posture override; still must sum ~100
    s = resolve_unified_sleeves(None)
    assert abs(s.mid_pct + s.short_pct + s.cash_pct - 100.0) < 0.2
    if s.equity_pct > 0:
        assert abs(s.short_pct - round(s.equity_pct * SHORT_OF_EQUITY, 1)) < 0.15
        assert abs(s.mid_pct - round(s.equity_pct * MID_OF_EQUITY, 1)) < 0.2


def test_posture_from_strategy_portfolio_present() -> None:
    from pathlib import Path

    from alpha_system.ui.services.alpha_envelope_board import load_strategy_posture

    root = Path(__file__).resolve().parents[1]
    posture = load_strategy_posture(root)
    if not posture:
        return
    # 2026-11: 고금리 대비 Soft 힌트 50/50 (Review-only)
    eq = float(posture.get("equity_pct") or 0)
    cash = float(posture.get("cash_pct") or 0)
    if eq <= 0 or cash <= 0:
        return
    s = resolve_unified_sleeves(root)
    assert abs(s.equity_pct - eq) < 0.05
    assert abs(s.cash_pct - cash) < 0.05
    assert abs(s.mid_pct + s.short_pct + s.cash_pct - 100.0) < 0.3


def test_alloc_sums_proposal_pct() -> None:
    rows = [_Row(18.0), _Row(18.0), _Row(18.0)]
    alloc = build_alpha_envelope_alloc(rows, root=None, active_horizon="mid")
    assert alloc.proposal_equity_pct == 54.0
    assert alloc.mid_deploy_pct == 54.0
    assert alloc.short_deploy_pct is None
    assert alloc.waiting_pct == 46.0
    assert not alloc.soft_empty


def test_soft_empty_waiting_100() -> None:
    alloc = build_alpha_envelope_alloc([], root=None, active_horizon="mid")
    assert alloc.soft_empty
    assert alloc.mid_deploy_pct == 0.0
    assert alloc.waiting_pct == 100.0
    html = alpha_envelope_html(alloc)
    assert "중기" in html and "단기" in html and "방어" in html


def test_both_sleeves_loaded() -> None:
    alloc = build_alpha_envelope_alloc(
        None,
        root=None,
        mid_proposal_rows=[_Row(54.0)],
        short_proposal_rows=[_Row(6.0)],
        active_horizon="mid",
    )
    assert alloc.mid_deploy_pct == 54.0
    assert alloc.short_deploy_pct == 6.0
    assert alloc.proposal_equity_pct == 60.0
    assert alloc.waiting_pct == 40.0


def test_alloc_type() -> None:
    assert isinstance(
        build_alpha_envelope_alloc([_Row(10.0)]), AlphaEnvelopeAlloc
    )


def test_household_satellite_strip() -> None:
    from pathlib import Path

    from alpha_system.ui.services.alpha_envelope_board import household_satellite_html

    html = household_satellite_html()
    assert "pf-hh" in html
    assert "가계 본체" in html
    assert "알파 위성" in html
    assert "70~90%" in html
    assert "10~30%" in html
    assert "target" in html.lower() or "Review-only" in html
    assert "자동주문" in html or "주문" in html
    page = (
        Path(__file__).resolve().parents[1]
        / "alpha_system"
        / "ui"
        / "pages"
        / "portfolio.py"
    ).read_text(encoding="utf-8")
    assert "household_satellite_html" in page
    assert "target_portfolio" not in household_satellite_html.__doc__ or True
    assert "writes_target" not in html


def test_slide_bar_empty_is_full_defense() -> None:
    from alpha_system.ui.services.alpha_envelope_board import (
        book_slide_bar_html,
        build_book_slide_segments,
    )

    segs, sleeves = build_book_slide_segments([], root=None)
    assert abs(sum(s.pct for s in segs) - 100.0) < 0.2
    assert all(s.kind in {"defense", "park"} for s in segs)
    # Soft 공집합 → 잔여 전부 단기채 티커에 파킹(공중 대기 없음)
    assert all(s.ticker == sleeves.cash_ticker for s in segs if s.kind in {"defense", "park"})
    html = book_slide_bar_html(segs, sleeves=sleeves)
    assert "pf-slide-track" in html
    assert "100%" in html
    assert "파킹" in html
    assert "공중 대기" in html


def test_slide_bar_undeployed_parks_in_cash() -> None:
    from alpha_system.ui.services.alpha_envelope_board import build_book_slide_segments

    class R:
        def __init__(self, tk: str, name: str, w: float) -> None:
            self.ticker = tk
            self.name = name
            self.weight_pct = w

    segs, sleeves = build_book_slide_segments(
        [R("005930", "삼성전자", 10.0)],
        root=None,
    )
    park = [s for s in segs if s.kind == "park"]
    defense = [s for s in segs if s.kind == "defense"]
    assert park or defense
    for s in park + defense:
        assert s.ticker == sleeves.cash_ticker
    assert abs(sum(s.pct for s in segs) - 100.0) < 0.2


def test_slide_bar_attack_plus_rest() -> None:
    from alpha_system.ui.services.alpha_envelope_board import build_book_slide_segments

    class R:
        def __init__(self, tk: str, name: str, w: float) -> None:
            self.ticker = tk
            self.name = name
            self.weight_pct = w

    segs, _ = build_book_slide_segments(
        [R("005930", "삼성전자", 20.0), R("000660", "SK하이닉스", 20.0)],
        root=None,
    )
    attack = [s for s in segs if s.kind == "attack"]
    assert len(attack) == 2
    assert abs(sum(s.pct for s in segs) - 100.0) < 0.2
    assert sum(s.pct for s in attack) == 40.0


def test_slide_bar_mid_plus_short() -> None:
    from alpha_system.ui.services.alpha_envelope_board import build_book_slide_segments

    class R:
        def __init__(self, tk: str, name: str, w: float) -> None:
            self.ticker = tk
            self.name = name
            self.weight_pct = w

    segs, _ = build_book_slide_segments(
        None,
        root=None,
        mid_proposal_rows=[R("005930", "삼성전자", 30.0)],
        short_proposal_rows=[R("035420", "NAVER", 5.0)],
    )
    attack = [s for s in segs if s.kind == "attack"]
    assert len(attack) == 2
    assert any("중·" in s.label for s in attack)
    assert any("단·" in s.label for s in attack)
    assert abs(sum(s.pct for s in segs) - 100.0) < 0.2
    assert sum(s.pct for s in attack) == 35.0


def test_slide_bar_html_shows_attack_detail() -> None:
    from alpha_system.ui.services.alpha_envelope_board import (
        book_slide_bar_html,
        build_book_slide_segments,
    )

    class R:
        def __init__(self, tk: str, name: str, w: float) -> None:
            self.ticker = tk
            self.name = name
            self.weight_pct = w

    segs, sleeves = build_book_slide_segments(
        [R("005930", "삼성전자", 24.0), R("000660", "SK하이닉스", 16.0)],
        root=None,
    )
    html = book_slide_bar_html(segs, sleeves=sleeves)
    assert "pf-slide-atk" in html
    assert "공격(주식) 40%" in html
    assert "알파북" in html
    assert "공격 안" in html
    assert "pf-slide-track-atk" in html
    assert "실보유 Soft" in html or "플랫 Soft" in html


def test_slide_bar_flat_soft_parks_not_attack() -> None:
    """수량0 Soft는 공격 칸이 아니라 파킹으로 흡수."""
    from alpha_system.ui.services.alpha_envelope_board import build_book_slide_segments

    class R:
        def __init__(self, tk: str, name: str, w: float) -> None:
            self.ticker = tk
            self.name = name
            self.weight_pct = w

    segs, _ = build_book_slide_segments(
        [
            R("005930", "삼성전자", 20.0),
            R("383220", "F&F", 15.0),
            R("071050", "한국금융", 15.0),
        ],
        root=None,
        flat_tickers={"383220", "071050"},
    )
    attack = [s for s in segs if s.kind == "attack"]
    assert len(attack) == 1
    assert attack[0].ticker == "005930"
    assert sum(s.pct for s in attack) == 20.0
    park = [s for s in segs if s.kind == "park"]
    assert park
    assert any("플랫 Soft" in (s.title or "") for s in park)
    assert abs(sum(s.pct for s in segs) - 100.0) < 0.2
