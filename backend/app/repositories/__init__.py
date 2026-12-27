"""User-scoped and market data-access repositories."""

from app.repositories.auth_repo import AuthRepository
from app.repositories.backtest_repo import BacktestRepository
from app.repositories.education_repo import EducationRepository
from app.repositories.journal_repo import JournalRepository
from app.repositories.market_repo import MarketRepository
from app.repositories.trading_repo import PaperTradingRepository
from app.repositories.user_repo import UserRepository
from app.repositories.watchlist_repo import WatchlistRepository

__all__ = [
    "AuthRepository",
    "BacktestRepository",
    "EducationRepository",
    "JournalRepository",
    "MarketRepository",
    "PaperTradingRepository",
    "UserRepository",
    "WatchlistRepository",
]
