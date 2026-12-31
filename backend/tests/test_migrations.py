from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, inspect

BACKEND_DIR = Path(__file__).resolve().parents[1]


def test_alembic_upgrade_downgrade_roundtrip(tmp_path: Path) -> None:
    """Verify Alembic migrations cleanly create and tear down all TRADEWISE tables."""
    db_file = tmp_path / "alembic_test.db"
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_file.as_posix()}"

    alembic_cmd = [sys.executable, "-m", "alembic"]

    upgrade_res = subprocess.run(
        [*alembic_cmd, "upgrade", "head"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert upgrade_res.returncode == 0, upgrade_res.stderr

    sync_engine = create_engine(f"sqlite:///{db_file.as_posix()}")
    try:
        tables_after_up = set(inspect(sync_engine).get_table_names())
        expected_tables = {
            "users",
            "user_preferences",
            "user_sessions",
            "email_verification_tokens",
            "password_reset_tokens",
            "instruments",
            "market_candles",
            "watchlists",
            "watchlist_items",
            "paper_trading_accounts",
            "paper_positions",
            "paper_orders",
            "paper_trade_executions",
            "paper_cash_ledger_entries",
            "paper_account_reset_audits",
            "education_courses",
            "education_modules",
            "education_lessons",
            "education_quiz_questions",
            "user_lesson_progress",
            "user_quiz_attempts",
            "user_learning_streaks",
            "glossary_entries",
            "journal_tags",
            "journal_entries",
            "journal_entry_tags",
            "backtest_runs",
            "backtest_trades",
            "instrument_provider_mappings",
            "market_quotes_cache",
            "provider_health_snapshots",
            "provider_oauth_tokens",
            "provider_oauth_states",
            "historical_sync_jobs",
            "company_profiles",
            "financial_reporting_periods",
            "financial_statement_lines",
            "fundamental_metric_snapshots",
            "portfolio_tracked_holdings",
            "portfolio_allocation_targets",
            "investment_plans",
            "news_articles",
            "corporate_events",
            "macro_economic_events",
            "news_refresh_logs",
            "user_alert_rules",
            "user_notifications",
            "user_notification_preferences",
            "user_push_subscriptions",
            "ai_research_sessions",
            "ai_research_messages",
            "ai_saved_briefs",
            "ai_usage_quotas",
        }
        assert expected_tables.issubset(tables_after_up)

        downgrade_res = subprocess.run(
            [*alembic_cmd, "downgrade", "base"],
            cwd=BACKEND_DIR,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert downgrade_res.returncode == 0, downgrade_res.stderr

        tables_after_down = set(inspect(sync_engine).get_table_names())
        assert expected_tables.isdisjoint(tables_after_down)

        reupgrade_res = subprocess.run(
            [*alembic_cmd, "upgrade", "head"],
            cwd=BACKEND_DIR,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert reupgrade_res.returncode == 0, reupgrade_res.stderr
        tables_after_reup = set(inspect(sync_engine).get_table_names())
        assert expected_tables.issubset(tables_after_reup)
    finally:
        sync_engine.dispose()
