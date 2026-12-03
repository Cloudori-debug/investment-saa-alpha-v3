"""오늘 매매 · 무엇을/얼마나 Review 안내."""

from __future__ import annotations

from types import SimpleNamespace

from alpha_system.ui.services.today_book_plan import (
    SoftDeskPlan,
    human_with_how_much,
    playbook_caption,
    soft_exec_steps_html,
    soft_held_flat_sets,
    today_pct_label,
)


def test_soft_held_flat_sets_qty() -> None:
    held, flat = soft_held_flat_sets(
        ["005930", "383220", "071050"],
        holdings=[
            ("005930", "삼성전자", 10.0),
            ("383220", "F&F", 0.0),
        ],
    )
    assert held == {"005930"}
    assert flat == {"383220", "071050"}


def test_today_pct_labels() -> None:
    assert today_pct_label("사기") == "≤33%"
    assert today_pct_label("Soft 교체") == "0%(이종목)"
    assert today_pct_label("보류") == "매수금지"
    assert today_pct_label("전량") == "100%"
    assert today_pct_label("환금") == "50%"
    assert today_pct_label("정리") == "매도아님"


def test_human_soft_replace_not_wait() -> None:
    h = human_with_how_much(
        action="Soft 교체",
        human="배지참고=전량",
        soft_target_pct=10.5,
        held_label="수량 0",
    )
    assert "신호대기 아님" in h
    assert "승격" in h
    assert "임시파킹" in h
    assert "Soft자리 10.5%" in h


def test_human_yaml_hold_and_buy() -> None:
    hold = human_with_how_much(
        action="보류",
        human="출구 YAML 없음 · 사기 금지",
        soft_target_pct=2.7,
        held_label="—",
    )
    assert "오늘 사지 않음" in hold
    assert "YAML" in hold
    assert "≤33%" in hold
    buy = human_with_how_much(
        action="사기",
        human="사기 1순위",
        soft_target_pct=15.0,
        held_label="—",
    )
    assert "HTS 분할 매수" in buy
    assert "Soft자리 15%" in buy


def test_soft_exec_steps_html_has_four_steps() -> None:
    plan = SoftDeskPlan(
        market="KOSPI",
        soft_slots=3,
        soft_held=0,
        soft_flat=3,
        hold_min=4,
        hold_max=6,
        today_buy_max=2,
        today_buy_open=0,
        activist_today_max=1,
        market_soft_budget_pct=31.5,
        per_name_soft_pct=5.2,
        proposal_n=3,
    )
    html = soft_exec_steps_html(plan)
    assert "오늘 Soft 순서" in html
    assert "플랫 Soft OUT" in html
    assert "출구 YAML" in html
    assert "≤33%" in html
    assert "4–6" in html
    assert "단기채 파킹" in html
    assert "target 자동기입 없음" in html


def test_playbook_caption_has_hold_band() -> None:
    plan = SoftDeskPlan(
        market="KOSPI",
        soft_slots=3,
        soft_held=0,
        soft_flat=3,
        hold_min=4,
        hold_max=6,
        today_buy_max=2,
        today_buy_open=0,
        activist_today_max=1,
        market_soft_budget_pct=54.0,
        per_name_soft_pct=9.0,
        proposal_n=3,
    )
    cap = playbook_caption(plan)
    assert "실보유 0종" in cap
    assert "부족 4종" in cap
    assert "오늘 Soft 신규 0/2" in cap
    assert "target 자동기입 없음" in cap
    assert "대기 금지" in cap or "임시파킹" in cap


def test_build_soft_desk_plan_smoke(tmp_path) -> None:
    from alpha_system.ui.services.today_book_plan import build_soft_desk_plan

    # minimal yaml so load works from tmp — use real repo root via ctx
    ctx = SimpleNamespace(
        root=".",
        screen_market="KOSPI",
        portfolio_rows=[
            SimpleNamespace(ticker="383220"),
            SimpleNamespace(ticker="071050"),
        ],
    )
    plan = build_soft_desk_plan(
        ctx,
        holdings=[("383220", "F&F", 0.0), ("071050", "한국금융", 0.0)],
    )
    assert plan.soft_slots == 2
    assert plan.soft_held == 0
    assert plan.soft_flat == 2
    assert plan.hold_min >= 1


def test_guide_rows_are_real_tickers_not_labels() -> None:
    from alpha_system.ui.services.today_book_plan import (
        SoftDeskPlan,
        guide_rows_for_today_book,
    )

    plan = SoftDeskPlan(
        market="KOSPI",
        soft_slots=3,
        soft_held=0,
        soft_flat=3,
        hold_min=4,
        hold_max=6,
        today_buy_max=2,
        today_buy_open=0,
        activist_today_max=1,
        market_soft_budget_pct=31.5,
        per_name_soft_pct=5.2,
        proposal_n=3,
    )
    ctx = SimpleNamespace(
        portfolio_rows=[SimpleNamespace(ticker="383220", name="F&F")],
        scoreboard_rows=[
            SimpleNamespace(ticker="462870", name="시프트업", total_score=74.0),
            SimpleNamespace(ticker="100840", name="SNT에너지", total_score=73.0),
            SimpleNamespace(ticker="138040", name="메리츠금융지주", total_score=70.5),
            SimpleNamespace(ticker="036830", name="솔브레인홀딩스", total_score=68.5),
            SimpleNamespace(ticker="383220", name="F&F", total_score=70.0),
        ],
    )
    trade = [
        {
            "할 일": "🟡 Soft 교체 0%",
            "구분": "중기 Soft",
            "종목": "F&F",
            "코드": "383220",
        }
    ]
    guide = guide_rows_for_today_book(ctx, plan, trade_rows=trade)
    names = [str(r["종목"]) for r in guide]
    codes = [str(r["코드"]) for r in guide]
    assert "시프트업" in names
    assert "SNT에너지" in names
    assert "메리츠금융지주" in names
    assert "솔브레인홀딩스" in names
    assert "462870" in codes
    assert "점수판 Soft밖" not in names
    assert "플랫 Soft 빼기" not in names
    assert "코스피 Soft 목표" not in names
    assert all(r["구분"] == "Soft 승격" for r in guide)
    assert str(guide[0]["할 일"]).startswith("🟢")
    assert "사기" in str(guide[0]["할 일"])
    assert "승격 후" not in str(guide[0]["할 일"])
    assert "승격" in str(guide[0]["사람"])
    assert guide[0]["오늘%"] == "≤33%"
    assert guide[2]["오늘%"] == "매수금지"
