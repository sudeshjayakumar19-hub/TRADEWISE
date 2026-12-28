"""ORM models package."""

from app.models.backtest import BacktestRun, BacktestTrade
from app.models.base import TimestampMixin, UTCDateTime, UUIDMixin
from app.models.education import (
    EducationCourse,
    EducationLesson,
    EducationModule,
    EducationQuizQuestion,
    GlossaryEntry,
    UserLearningStreak,
    UserLessonProgress,
    UserQuizAttempt,
)
from app.models.journal import JournalEntry, JournalEntryTag, JournalTag
from app.models.market import Instrument, MarketCandle
from app.models.market_data_ops import (
    HistoricalSyncJob,
    InstrumentProviderMapping,
    MarketQuoteCache,
    ProviderHealthSnapshot,
    ProviderOAuthState,
    ProviderOAuthToken,
)
from app.models.trading import (
    PaperAccountResetAudit,
    PaperCashLedgerEntry,
    PaperOrder,
    PaperPosition,
    PaperTradeExecution,
    PaperTradingAccount,
)
from app.models.user import (
    EmailVerificationToken,
    PasswordResetToken,
    User,
    UserPreferences,
    UserSession,
)
from app.models.watchlist import Watchlist, WatchlistItem

__all__ = [
    "BacktestRun",
    "BacktestTrade",
    "EducationCourse",
    "EducationLesson",
    "EducationModule",
    "EducationQuizQuestion",
    "EmailVerificationToken",
    "GlossaryEntry",
    "HistoricalSyncJob",
    "Instrument",
    "InstrumentProviderMapping",
    "JournalEntry",
    "JournalEntryTag",
    "JournalTag",
    "MarketCandle",
    "MarketQuoteCache",
    "PaperAccountResetAudit",
    "PaperCashLedgerEntry",
    "PaperOrder",
    "PaperPosition",
    "PaperTradeExecution",
    "PaperTradingAccount",
    "PasswordResetToken",
    "ProviderHealthSnapshot",
    "ProviderOAuthState",
    "ProviderOAuthToken",
    "TimestampMixin",
    "UTCDateTime",
    "UUIDMixin",
    "User",
    "UserLearningStreak",
    "UserLessonProgress",
    "UserPreferences",
    "UserQuizAttempt",
    "UserSession",
    "Watchlist",
    "WatchlistItem",
]
