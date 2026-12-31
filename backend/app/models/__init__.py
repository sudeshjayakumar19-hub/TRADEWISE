"""ORM models package."""

from app.models.ai_research import (
    AIResearchMessage,
    AIResearchSession,
    AISavedBrief,
    AIUsageQuota,
)
from app.models.alerts import (
    UserAlertRule,
    UserNotification,
    UserNotificationPreference,
    UserPushSubscription,
)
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
from app.models.fundamentals import (
    CompanyProfile,
    FinancialReportingPeriod,
    FinancialStatementLine,
    FundamentalMetricSnapshot,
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
from app.models.news import (
    CorporateEvent,
    MacroEconomicEvent,
    NewsArticle,
    NewsRefreshLog,
)
from app.models.portfolio import (
    InvestmentPlan,
    PortfolioAllocationTarget,
    PortfolioTrackedHolding,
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
    "AIResearchMessage",
    "AIResearchSession",
    "AISavedBrief",
    "AIUsageQuota",
    "BacktestRun",
    "BacktestTrade",
    "CompanyProfile",
    "CorporateEvent",
    "EducationCourse",
    "EducationLesson",
    "EducationModule",
    "EducationQuizQuestion",
    "EmailVerificationToken",
    "FinancialReportingPeriod",
    "FinancialStatementLine",
    "FundamentalMetricSnapshot",
    "GlossaryEntry",
    "HistoricalSyncJob",
    "Instrument",
    "InstrumentProviderMapping",
    "InvestmentPlan",
    "JournalEntry",
    "JournalEntryTag",
    "JournalTag",
    "MacroEconomicEvent",
    "MarketCandle",
    "MarketQuoteCache",
    "NewsArticle",
    "NewsRefreshLog",
    "PaperAccountResetAudit",
    "PaperCashLedgerEntry",
    "PaperOrder",
    "PaperPosition",
    "PaperTradeExecution",
    "PaperTradingAccount",
    "PasswordResetToken",
    "PortfolioAllocationTarget",
    "PortfolioTrackedHolding",
    "ProviderHealthSnapshot",
    "ProviderOAuthState",
    "ProviderOAuthToken",
    "TimestampMixin",
    "UTCDateTime",
    "UUIDMixin",
    "User",
    "UserAlertRule",
    "UserLearningStreak",
    "UserLessonProgress",
    "UserNotification",
    "UserNotificationPreference",
    "UserPreferences",
    "UserPushSubscription",
    "UserQuizAttempt",
    "UserSession",
    "Watchlist",
    "WatchlistItem",
]
