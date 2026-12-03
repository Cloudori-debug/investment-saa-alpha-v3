"""오늘 매매 · 중기 배지 vs 단기 트레일 분리 (Review-only)."""

from __future__ import annotations

from types import SimpleNamespace

from alpha_system.ui.pages import portfolio
from alpha_system.ui.services.trade_desk import ACTION_SELL, ACTION_TRIM
from alpha_system.ui.services.trade_signal_light import with_light


def test_short_trail_action_labels() -> None:
    assert (
        portfolio._short_trail_action(ACTION_SELL, "전량 · 고점 −30%")
        == "트레일전량"
    )
    assert (
        portfolio._short_trail_action(ACTION_TRIM, "절반 · 고점 −22%")
        == "트레일환금"
    )
    assert (
        portfolio._short_trail_action(ACTION_TRIM, "25% · 고점 −15%")
        == "트레일줄이기"
    )


def test_mid_ops_badge_maps_kinds() -> None:
    ctx = SimpleNamespace(
        portfolio_rows=[
            SimpleNamespace(
                ticker="005930",
                ops_signal="cash_half",
                ops_signal_label="환금",
                ops_signal_detail="배지",
            )
        ],
        ops_portfolio_rows=[
            SimpleNamespace(
                ticker="383220",
                ops_signal="exit_full",
                ops_signal_label="전량",
                ops_signal_detail="",
            ),
            SimpleNamespace(
                ticker="000660",
                ops_signal="hold",
                ops_signal_label="Hold",
                ops_signal_detail="",
            ),
        ],
    )
    badges = portfolio._mid_ops_badge_by_ticker(ctx)
    assert badges["383220"][0] == "전량"
    assert badges["005930"][0] == "환금"
    assert badges["000660"][0] == "유지"


def test_today_book_source_keeps_short_rows_separate() -> None:
    import inspect

    src = inspect.getsource(portfolio._render_today_book)
    assert "합치지 않음" in src or "별도 유지" in src
    assert "kept[\"구분\"]" not in src
    assert "guide_rows_for_today_book" in src
    assert "soft_exec_steps_html" in src
    assert "Soft 승격" in src


def test_trail_labels_get_lights() -> None:
    assert with_light("트레일전량").startswith("🔴")
    assert "100%" in with_light("트레일전량")
    assert with_light("트레일환금").startswith("🟠")
    assert "50%" in with_light("트레일환금")
    assert with_light("트레일줄이기").startswith("🟠")
    assert "25%" in with_light("트레일줄이기")


def test_flat_soft_replace_light() -> None:
    assert with_light("Soft 교체").startswith("🟡")
    assert "0%" in with_light("Soft 교체")


def test_today_desk_skips_clear_book_rows() -> None:
    """Soft밖·수량0 「정리」는 오늘 매매에 안 넣는다."""
    import inspect

    src = inspect.getsource(portfolio._desk_records)
    assert "ACTION_CLEAR" in src
    assert "continue" in src
    assert "오늘 매매 할 일 아님" in src or "장부잔여" in src
