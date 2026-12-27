from __future__ import annotations

from app.education_content.types import (
    CourseSeed,
    KnowledgeCheckSeed,
    LessonSeed,
    ModuleSeed,
    QuestionSeed,
)

ADVANCED_COURSE = CourseSeed(
    slug="level-3-advanced-systems-and-risk",
    title="Level 3 — Advanced: Market Structure, Strategy Design & Portfolio Risk",
    level="ADVANCED",
    level_order=3,
    summary=(
        "Advance from isolated indicators to multi-timeframe structure, volatility normalization, "
        "systematic strategy design, honest backtesting hygiene, portfolio-level risk, "
        "expectancy math, and cognitive bias mitigation."
    ),
    estimated_hours=5,
    modules=[
        ModuleSeed(
            slug="advanced-structure-and-volatility",
            title="Multi-Timeframe Analysis, Market Structure, Price Action & Volatility",
            description=(
                "Align higher-timeframe context with execution intervals, analyze structural "
                "swings, measure volatility with ATR, and distinguish breakouts from traps."
            ),
            market_scope="GLOBAL",
            pass_percentage=70,
            lessons=[
                LessonSeed(
                    slug="multi-timeframe-analysis",
                    title="Multi-Timeframe Analysis",
                    estimated_minutes=9,
                    introduction=(
                        "What looks like a steep downtrend on a 1-month zoom can simply be a "
                        "normal pullback inside a larger 1-year uptrend. Multi-timeframe analysis "
                        "keeps you aligned with the bigger picture."
                    ),
                    definition=(
                        "Multi-timeframe analysis examines the same instrument across a higher "
                        "context interval (e.g., 1W/1M) and a lower execution interval (e.g., 1D) "
                        "to ensure directional context and key zones do not conflict."
                    ),
                    explanation=(
                        "A classic top-down sequence uses two or three intervals separated by a "
                        "factor of ~4–5x (such as Weekly for broad trend and major zones, Daily "
                        "for structure and order planning). Higher-timeframe levels carry more "
                        "institutional weight than minor intraday noise. Avoid checking six "
                        "conflicting timeframes at once—that creates analysis paralysis."
                    ),
                    practical_example=(
                        "Use the interactive Reliance chart below: inspect 1W candles across ALL "
                        "history first to map the macro direction, then switch to 1D (3M) to see "
                        "the detailed swing behavior inside that macro trend."
                    ),
                    realistic_scenario=(
                        "A daily setup looks attractive, until zooming out to 1W reveals price "
                        "sitting directly beneath a major multi-month ceiling—saving the learner "
                        "from a low-probability entry."
                    ),
                    chart_config={
                        "symbol": "RELIANCE",
                        "market": "IN",
                        "indicators": ["sma", "ema"],
                        "focus_caption": (
                            "Interactive Lab (Historical Sample Data): Toggle Interval between 1W "
                            "and 1D on RELIANCE to practice top-down multi-timeframe alignment."
                        ),
                    },
                    key_takeaways=[
                        "Use a higher interval (1W/1M) for context and a lower interval (1D) for detail.",
                        "Higher-timeframe support/resistance zones generally override minor local swings.",
                        "Limit analysis to 2–3 clear intervals to avoid conflicting signals.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="What is the primary goal of top-down multi-timeframe analysis?",
                        options=[
                            {"key": "A", "label": "Aligning shorter-term chart structure with broader higher-timeframe trend and key levels"},
                            {"key": "B", "label": "Checking ten random intervals until one agrees with your bias"},
                            {"key": "C", "label": "Eliminating market volatility"},
                        ],
                        correct_key="A",
                        explanation="Higher intervals establish macro context and major zones before examining granular price action.",
                    ),
                ),
                LessonSeed(
                    slug="market-structure",
                    title="Market Structure",
                    estimated_minutes=9,
                    introduction=(
                        "Strip away every indicator and what remains is Market Structure—the "
                        "sequence of swing highs and swing lows revealing who controls price."
                    ),
                    definition=(
                        "Market structure is the sequential mapping of swing highs and swing lows "
                        "to classify uptrends (Higher Highs / Higher Lows), downtrends (Lower "
                        "Highs / Lower Lows), and transitions."
                    ),
                    explanation=(
                        "An uptrend remains structurally intact while pullbacks hold above prior "
                        "Higher Lows and rallies push to new Higher Highs. A Break of Structure "
                        "(BOS) confirms trend continuation, whereas a Change of Character—failing "
                        "to make a new high and breaking below the prior Higher Low—warns that "
                        "control may be shifting into consolidation or reversal."
                    ),
                    practical_example=(
                        "Inspect Microsoft (MSFT) below on 1D candles and mark successive swing "
                        "highs and lows to trace bullish vs. corrective legs."
                    ),
                    realistic_scenario=(
                        "Instead of guessing a bottom during a sequence of Lower Highs and Lower "
                        "Lows, a patient learner waits for structure to stabilize first."
                    ),
                    chart_config={
                        "symbol": "MSFT",
                        "market": "US",
                        "indicators": [],
                        "focus_caption": (
                            "Interactive Lab (Historical Sample Data): Read raw candlestick swings "
                            "on MSFT to identify Higher Highs/Lows and structural shifts."
                        ),
                    },
                    key_takeaways=[
                        "Uptrends print Higher Highs and Higher Lows; downtrends print Lower Highs and Lower Lows.",
                        "Structure transitions often pass through choppy ranges before reversing.",
                        "Market structure provides objective invalidation points without indicator lag.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="Which swing sequence defines a classic bullish market structure?",
                        options=[
                            {"key": "A", "label": "Higher Highs (HH) and Higher Lows (HL)"},
                            {"key": "B", "label": "Lower Highs (LH) and Lower Lows (LL)"},
                            {"key": "C", "label": "Identical daily closes with zero range"},
                        ],
                        correct_key="A",
                        explanation="Successive Higher Highs and Higher Lows indicate sustained upward structural control.",
                    ),
                ),
                LessonSeed(
                    slug="advanced-price-action",
                    title="Advanced Price Action",
                    estimated_minutes=9,
                    introduction=(
                        "Advanced price action goes beyond naming single candlesticks—it reads "
                        "momentum, overlap, wick rejection, and location together."
                    ),
                    definition=(
                        "Price action analysis interprets raw bar-by-bar momentum, candle body "
                        "dominance, bar overlap, and wick rejections relative to key structural zones."
                    ),
                    explanation=(
                        "Strong directional legs display large bodies closing near their extremes "
                        "with minimal bar-to-bar overlap. Exhaustion or absorption appears when "
                        "bars shrink, overlap heavily, or leave repeated rejection wicks into a "
                        "historical zone. Location is everything: a rejection wick in the middle "
                        "of a noisy range means very little compared to one at a major weekly zone."
                    ),
                    practical_example=(
                        "Examine Larsen & Toubro (LT on BSE) below and notice how directional "
                        "impulse bars differ visually from overlapping consolidation bars."
                    ),
                    realistic_scenario=(
                        "Seeing three consecutive candles stall with long upper wicks at a prior "
                        "high, a learner recognizes supply absorption rather than chasing higher."
                    ),
                    chart_config={
                        "symbol": "LT",
                        "market": "IN",
                        "indicators": ["vwap"],
                        "focus_caption": (
                            "Interactive Lab (Historical Sample Data): Compare wide-body impulse "
                            "bars against tight overlapping consolidation bars on LT (BSE)."
                        ),
                    },
                    key_takeaways=[
                        "Location gives price action meaning—patterns in mid-range carry weak significance.",
                        "Compare impulse bar size and overlap against corrective pullbacks.",
                        "Price action informs probabilities and risk placement, never guarantees.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="Why does a long lower rejection wick carry more analytical weight at a major support zone than in the middle of a random range?",
                        options=[
                            {"key": "A", "label": "Because location at a known historical demand zone provides meaningful structural context"},
                            {"key": "B", "label": "Because wicks only form on BSE stocks"},
                            {"key": "C", "label": "Because it guarantees a 10% gain the next day"},
                        ],
                        correct_key="A",
                        explanation="Context and structural location separate meaningful rejections from routine noise.",
                    ),
                ),
                LessonSeed(
                    slug="volatility-and-atr",
                    title="Volatility and ATR",
                    estimated_minutes=9,
                    introduction=(
                        "A ₹20 move means completely different things on a ₹400 stock versus a "
                        "₹4,000 stock—and during calm months versus turbulent ones. Normalizing "
                        "for volatility keeps risk consistent."
                    ),
                    definition=(
                        "Average True Range (ATR) averages each bar's True Range—the greatest of "
                        "(High − Low), |High − Prev Close|, or |Low − Prev Close|—over N periods "
                        "to measure typical price movement magnitude."
                    ),
                    explanation=(
                        "Because True Range incorporates overnight gaps, ATR captures real risk "
                        "better than intraday range alone. Volatility-adjusted sizing scales "
                        "position size inversely to ATR so a calm equity (like Visa) and a "
                        "volatile equity (like NVIDIA) contribute comparable risk to your "
                        "portfolio. Bollinger Band width visually echoes ATR regime shifts."
                    ),
                    practical_example=(
                        "Compare NVIDIA's historical Bollinger Band swings below against Visa (V) "
                        "on the Markets Dashboard to see volatility differences firsthand."
                    ),
                    realistic_scenario=(
                        "When volatility doubles, cutting share count in half keeps rupee or "
                        "dollar risk stable instead of letting turbulent swings dominate P&L."
                    ),
                    chart_config={
                        "symbol": "NVDA",
                        "market": "US",
                        "indicators": ["bbands"],
                        "focus_caption": (
                            "Interactive Lab (Historical Sample Data): Observe how NVDA's "
                            "Bollinger Band width expands during high-volatility regimes."
                        ),
                    },
                    key_takeaways=[
                        "ATR measures movement magnitude (including overnight gaps), not direction.",
                        "Expressing stops in ATR multiples prevents stops from being choked by normal noise.",
                        "Scale position size down when volatility expands.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="Why does True Range include |High − Previous Close| and |Low − Previous Close|?",
                        options=[
                            {"key": "A", "label": "To capture overnight price gaps that intraday High−Low misses"},
                            {"key": "B", "label": "To predict tomorrow's open"},
                            {"key": "C", "label": "To calculate brokerage charges"},
                        ],
                        correct_key="A",
                        explanation="Overnight gaps are a major source of real equity volatility and risk.",
                    ),
                ),
                LessonSeed(
                    slug="breakouts-and-false-breakouts",
                    title="Breakouts and False Breakouts",
                    estimated_minutes=9,
                    introduction=(
                        "Breakouts above resistance look exciting—and fail far more often than "
                        "textbooks admit. Understanding why traps happen protects you from chasing."
                    ),
                    definition=(
                        "A breakout occurs when price moves decisively beyond an established "
                        "support or resistance boundary; a false breakout (trap/fakeout) occurs "
                        "when price quickly snaps back inside the prior range."
                    ),
                    explanation=(
                        "Stops and breakout orders cluster just outside obvious levels. When "
                        "price pierces resistance briefly without sustained follow-through or "
                        "volume expansion, early buyers get trapped as price slips back into the "
                        "range. Healthy breakouts typically show strong closing acceptance beyond "
                        "the level, expanding volume, and constructive retests—yet even strong "
                        "breakouts can fail, requiring predefined invalidation."
                    ),
                    practical_example=(
                        "Review JPMorgan (JPM) on the historical sample chart below and inspect "
                        "where price closed cleanly beyond prior highs versus brief wick pokes."
                    ),
                    realistic_scenario=(
                        "Instead of blindly buying an intraday wick poke above resistance, a "
                        "patient learner waits for daily candle close confirmation and sizes small."
                    ),
                    chart_config={
                        "symbol": "JPM",
                        "market": "US",
                        "indicators": ["sma"],
                        "focus_caption": (
                            "Interactive Lab (Historical Sample Data): Distinguish decisive "
                            "closing breaks from brief wick excursions on JPM daily candles."
                        ),
                    },
                    key_takeaways=[
                        "False breakouts are common—especially on low volume or stretched rallies.",
                        "Candle closes beyond a boundary provide cleaner confirmation than brief wicks.",
                        "Pre-plan what constitutes a failed breakout before entering.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="What distinguishes a false breakout (fakeout) from a sustained breakout?",
                        options=[
                            {"key": "A", "label": "Price pierces a boundary briefly and quickly reverses back inside the prior range"},
                            {"key": "B", "label": "The stock switches exchanges"},
                            {"key": "C", "label": "Volume increases for ten straight weeks"},
                        ],
                        correct_key="A",
                        explanation="A fakeout fails to hold beyond the boundary and snaps back into the range, trapping breakout chasers.",
                    ),
                ),
            ],
            questions=[
                QuestionSeed(
                    assessment_type="MODULE_QUIZ",
                    question_type="MULTIPLE_CHOICE",
                    prompt="What does ATR (Average True Range) tell a trader?",
                    options=[
                        {"key": "A", "label": "Typical price movement volatility magnitude, including gaps"},
                        {"key": "B", "label": "Whether the stock will go up tomorrow"},
                        {"key": "C", "label": "Company debt-to-equity ratio"},
                    ],
                    correct_key="A",
                    explanation="ATR measures volatility magnitude only, never price direction.",
                ),
                QuestionSeed(
                    assessment_type="FINAL_ASSESSMENT",
                    question_type="SCENARIO",
                    scenario_context=(
                        "Stock A has an ATR of ₹15 and Stock B has an ATR of ₹60. Both trade "
                        "around ₹1,500."
                    ),
                    prompt="To keep dollar/rupee volatility risk comparable between both positions, how should share sizing compare?",
                    options=[
                        {"key": "A", "label": "Hold roughly 4x fewer shares of Stock B than Stock A"},
                        {"key": "B", "label": "Hold 4x MORE shares of Stock B"},
                        {"key": "C", "label": "Hold identical share counts regardless of volatility"},
                    ],
                    correct_key="A",
                    explanation="Because Stock B moves 4x more per bar, sizing inversely to ATR keeps risk balanced.",
                ),
            ],
        ),
        ModuleSeed(
            slug="advanced-strategy-and-backtesting",
            title="Strategy Development & Backtesting Hygiene",
            description=(
                "Learn how to formulate testable, rule-based hypotheses and avoid the classic "
                "statistical pitfalls that make backtests look great on paper and fail live."
            ),
            market_scope="GLOBAL",
            pass_percentage=70,
            lessons=[
                LessonSeed(
                    slug="strategy-development",
                    title="Strategy Development",
                    estimated_minutes=9,
                    introduction=(
                        "A strategy is not a vague hunch—it is a repeatable, unambiguous set of "
                        "rules specifying universe, entry, exit, sizing, and cost assumptions."
                    ),
                    definition=(
                        "Strategy development is the structured design of objective rules built "
                        "around a clear market hypothesis (e.g., trend-following, mean-reversion, "
                        "or earnings drift) that can be tested and audited."
                    ),
                    explanation=(
                        "Robust strategies stay simple: fewer parameters reduce the risk of "
                        "fitting random historical noise. Every specification must explicitly "
                        "define: (1) tradable universe and liquidity filter, (2) entry trigger, "
                        "(3) stop-loss and profit-taking exits, (4) position-sizing formula, and "
                        "(5) realistic brokerage and slippage costs. Forward-testing in a paper "
                        "simulator like TRADEWISE validates whether you can actually execute the "
                        "rules consistently."
                    ),
                    practical_example=(
                        "Instead of 'buy strong tech stocks,' a testable rule states: 'Trade "
                        "liquid NASDAQ equities above their 20-day SMA, limit order on pullbacks, "
                        "1% fixed risk per trade, 5 bps simulated slippage.'"
                    ),
                    realistic_scenario=(
                        "A learner simplifies an 8-indicator strategy down to 2 objective rules "
                        "and immediately finds execution, journaling, and review far clearer."
                    ),
                    key_takeaways=[
                        "Simple, objective rules outperform complex over-engineered indicator stacks.",
                        "Always include realistic brokerage fees and slippage in strategy design.",
                        "Paper trading tests both rule clarity and personal execution discipline.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="Why do overly complex strategies with 10+ tuned parameters often disappoint in live markets?",
                        options=[
                            {"key": "A", "label": "They tend to overfit past random noise rather than capture durable behavior"},
                            {"key": "B", "label": "Exchanges ban multi-indicator rules"},
                            {"key": "C", "label": "Simple strategies cannot be tested"},
                        ],
                        correct_key="A",
                        explanation="Extra parameters memorize historical quirks that do not repeat out-of-sample.",
                    ),
                ),
                LessonSeed(
                    slug="backtesting-concepts",
                    title="Backtesting Concepts",
                    estimated_minutes=10,
                    introduction=(
                        "Backtesting evaluates rules on past data—yet flawed backtests are one "
                        "of the biggest traps in trading education. Knowing the pitfalls protects "
                        "you from false confidence."
                    ),
                    definition=(
                        "Backtesting is the historical simulation of a rule-based strategy on "
                        "past OHLCV data to study return distribution, drawdowns, and sensitivity "
                        "to transaction costs."
                    ),
                    explanation=(
                        "Four critical biases ruin naive backtests: (1) Look-Ahead Bias—using "
                        "information not yet available at the moment of the trade (like trading "
                        "at a bar's Open using that same bar's Close); (2) Overfitting / Curve-"
                        "Fitting—tweaking parameters until historical curves look perfect; "
                        "(3) Survivorship Bias—testing only today's surviving winners while "
                        "ignoring delisted failures; and (4) Zero-Cost Illusion—omitting spread, "
                        "slippage, and brokerage. Always keep an untouched out-of-sample period "
                        "and remember past performance never guarantees future results."
                    ),
                    practical_example=(
                        "A high-frequency strategy showing +18% gross historical return with 400 "
                        "trades drops to −4% once realistic 10 bps fees and 5 bps slippage are applied."
                    ),
                    realistic_scenario=(
                        "Before trusting any historical study, a skeptical learner checks whether "
                        "out-of-sample validation, delisted symbols, and execution costs were included."
                    ),
                    visual_guide={
                        "type": "cards",
                        "title": "Four Backtesting Pitfalls to Avoid",
                        "items": [
                            {"label": "Look-Ahead Bias", "detail": "Accidentally using future bar data in past decisions"},
                            {"label": "Overfitting", "detail": "Memorizing historical noise via excessive parameter tuning"},
                            {"label": "Survivorship Bias", "detail": "Excluding failed/delisted stocks from test history"},
                            {"label": "Ignoring Friction", "detail": "Omitting brokerage fees, taxes, spread, and slippage"},
                        ],
                    },
                    key_takeaways=[
                        "Never leak future bar information into historical decisions (no look-ahead).",
                        "Always validate on unseen out-of-sample data and include realistic fees/slippage.",
                        "Historical simulations describe past behavior—never guaranteed future profits.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="Testing a strategy exclusively on companies still listed in today's NIFTY 50 while ignoring stocks that fell out of the index introduces:",
                        options=[
                            {"key": "A", "label": "Survivorship bias"},
                            {"key": "B", "label": "Price-time priority"},
                            {"key": "C", "label": "Positive liquidity"},
                        ],
                        correct_key="A",
                        explanation="Excluding historical failures inflates apparent returns—classic survivorship bias.",
                    ),
                ),
            ],
            questions=[
                QuestionSeed(
                    assessment_type="MODULE_QUIZ",
                    question_type="MULTIPLE_CHOICE",
                    prompt="Using Tuesday's closing price to simulate a buy at Tuesday's morning open is an example of:",
                    options=[
                        {"key": "A", "label": "Look-ahead bias"},
                        {"key": "B", "label": "Position sizing"},
                        {"key": "C", "label": "VWAP weighting"},
                    ],
                    correct_key="A",
                    explanation="At Tuesday's open, Tuesday's close is unknowable future data—classic look-ahead bias.",
                ),
                QuestionSeed(
                    assessment_type="FINAL_ASSESSMENT",
                    question_type="SCENARIO",
                    scenario_context=(
                        "A trader tunes 7 indicator parameters on 2023–2024 data until the backtest "
                        "shows zero losing months, then skips out-of-sample validation."
                    ),
                    prompt="What is the highest statistical risk with this result?",
                    options=[
                        {"key": "A", "label": "Severe overfitting to historical noise that is unlikely to hold going forward"},
                        {"key": "B", "label": "Guaranteed live profits"},
                        {"key": "C", "label": "Zero drawdown in future regimes"},
                    ],
                    correct_key="A",
                    explanation="Excessive tuning without out-of-sample testing typically memorizes noise rather than true edge.",
                ),
            ],
        ),
        ModuleSeed(
            slug="advanced-portfolio-risk-and-biases",
            title="Portfolio Risk, Drawdown, Expectancy, Evaluation & Cognitive Biases",
            description=(
                "Think at the portfolio level: manage correlated positions, calculate expectancy "
                "and drawdown, evaluate performance objectively, and guard against cognitive biases."
            ),
            market_scope="GLOBAL",
            pass_percentage=70,
            lessons=[
                LessonSeed(
                    slug="portfolio-risk",
                    title="Portfolio Risk",
                    estimated_minutes=9,
                    introduction=(
                        "Owning five stocks does not automatically mean you are diversified. If "
                        "all five belong to the same sector, they often drop together on the "
                        "same macro headline."
                    ),
                    definition=(
                        "Portfolio risk measures aggregate exposure across all open positions—"
                        "accounting for total capital at risk, sector concentration, correlation, "
                        "and currency separation."
                    ),
                    explanation=(
                        "Individual 1% trade risks add up quickly: holding 5 highly correlated "
                        "banking stocks (or 5 semiconductor stocks) at 1% risk each can behave "
                        "like a single 5% bet during a sector sell-off. Track total open portfolio "
                        "heat (sum of open position risks), cap single-sector exposure, and keep "
                        "INR and USD portfolios analyzed independently without hiding currency risk."
                    ),
                    practical_example=(
                        "Holding HDFC Bank, ICICI Bank, and SBI simultaneously concentrates an "
                        "India paper portfolio heavily in Financial Services—review the Portfolio "
                        "Allocation panel in TRADEWISE to spot concentration."
                    ),
                    realistic_scenario=(
                        "A trader limits total open risk across all active positions to 4% and "
                        "caps any single sector at 30% of portfolio value."
                    ),
                    key_takeaways=[
                        "Correlated stocks in the same sector often move together during stress.",
                        "Monitor total portfolio heat across all open positions, not just single trades.",
                        "Review allocation percentages regularly on your Portfolio Dashboard.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="Why can holding four different IT stocks at 1% risk each still carry elevated portfolio risk?",
                        options=[
                            {"key": "A", "label": "High sector correlation means all four can drop simultaneously on the same industry news"},
                            {"key": "B", "label": "Four stocks cannot be held in one account"},
                            {"key": "C", "label": "IT stocks never experience drawdowns"},
                        ],
                        correct_key="A",
                        explanation="Correlated holdings reduce true diversification during sector-wide moves.",
                    ),
                ),
                LessonSeed(
                    slug="drawdown-and-expectancy",
                    title="Drawdown and Expectancy",
                    estimated_minutes=9,
                    introduction=(
                        "Win rate alone tells you almost nothing. Expectancy and maximum drawdown "
                        "together reveal whether a process is sustainable across losing streaks."
                    ),
                    definition=(
                        "Expectancy is the average net gain or loss per trade: "
                        "(Win Rate × Avg Win) − (Loss Rate × Avg Loss); Drawdown is the peak-to-"
                        "trough equity decline experienced along the way."
                    ),
                    explanation=(
                        "Even a disciplined system with positive expectancy experiences losing "
                        "streaks by pure probability—a 50% win-rate process has roughly a 1-in-16 "
                        "chance of four straight losses on any sequence. Keeping per-trade risk "
                        "small ensures routine losing streaks stay psychologically manageable. "
                        "Always compute expectancy net of simulated brokerage fees and slippage."
                    ),
                    practical_example=(
                        "45% win rate with ₹2,200 average win and 55% loss rate with ₹1,000 "
                        "average loss: Expectancy = (0.45 × 2,200) − (0.55 × 1,000) = "
                        "990 − 550 = +₹440 per trade (before adjusting for regime shifts)."
                    ),
                    realistic_scenario=(
                        "A paper trader with a 75% win rate still loses money overall because "
                        "one oversized −₹25,000 loss erased ten small +₹2,000 gains—negative "
                        "expectancy despite a high win rate."
                    ),
                    key_takeaways=[
                        "High win rate with huge occasional losses yields negative expectancy.",
                        "Losing streaks occur naturally even in disciplined systems.",
                        "Keep per-trade risk small so drawdowns stay recoverable.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="A trader wins 40% of trades (avg win $300) and loses 60% (avg loss $100). What is the expectancy per trade?",
                        options=[
                            {"key": "A", "label": "+$60 per trade"},
                            {"key": "B", "label": "-$60 per trade"},
                            {"key": "C", "label": "$0 per trade"},
                        ],
                        correct_key="A",
                        explanation="(0.40 × $300) − (0.60 × $100) = $120 − $60 = +$60 average historical expectancy.",
                    ),
                ),
                LessonSeed(
                    slug="performance-evaluation",
                    title="Performance Evaluation",
                    estimated_minutes=8,
                    introduction=(
                        "Judging yourself by yesterday's P&L alone creates whiplash. Objective "
                        "performance evaluation separates skill and process from short-term luck."
                    ),
                    definition=(
                        "Performance evaluation systematically reviews a statistically meaningful "
                        "sample of closed trades using metrics like net realised P&L, profit "
                        "factor, average R-multiple, fee drag, maximum drawdown, and rule adherence."
                    ),
                    explanation=(
                        "Inspect both Realised P&L (closed fills minus simulated fees) and "
                        "Unrealised P&L (open positions marked to reference price). Track Profit "
                        "Factor (Gross Wins ÷ Gross Losses), total fee/slippage drag from the "
                        "immutable Transaction Ledger, and compare performance against a simple "
                        "benchmark like NIFTY 50 or S&P 500 to see whether active effort actually "
                        "added value."
                    ),
                    practical_example=(
                        "After 30 simulated trades in your TRADEWISE Trade History and Ledger, "
                        "total brokerage fees reveal whether overtrading is silently eating returns."
                    ),
                    realistic_scenario=(
                        "A learner sees a profitable single trade where they broke their stop "
                        "rule. Honest evaluation grades it as a process failure—not skill—so bad "
                        "habits are not reinforced."
                    ),
                    key_takeaways=[
                        "Evaluate performance over 20–50+ trades, never 1–2 lucky fills.",
                        "Separate Realised P&L, Unrealised P&L, and transaction-cost drag.",
                        "Grade both financial metrics and adherence to your written trading plan.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="What is the difference between Realised P&L and Unrealised P&L?",
                        options=[
                            {"key": "A", "label": "Realised P&L comes from closed sell executions; Unrealised P&L reflects open holdings at current reference prices"},
                            {"key": "B", "label": "Unrealised P&L ignores quantity held"},
                            {"key": "C", "label": "Realised P&L never deducts brokerage fees"},
                        ],
                        correct_key="A",
                        explanation="Open holdings carry fluctuating unrealised P&L until a sell order locks in realised P&L.",
                    ),
                ),
                LessonSeed(
                    slug="common-trading-biases",
                    title="Common Trading Biases",
                    estimated_minutes=8,
                    introduction=(
                        "Even analytical minds fall prey to predictable cognitive biases. Naming "
                        "these biases makes it dramatically easier to catch them in real time."
                    ),
                    definition=(
                        "Trading biases are systematic psychological distortions—such as "
                        "confirmation bias, recency bias, anchoring, disposition effect, and "
                        "hindsight bias—that skew risk judgment."
                    ),
                    explanation=(
                        "Confirmation Bias searches only for news/indicators supporting an open "
                        "position while ignoring warnings. Anchoring fixates on your purchase "
                        "price ('I will sell once it gets back to ₹1,800') even though the market "
                        "does not know or care what you paid. The Disposition Effect sells winners "
                        "too soon to feel good while holding losers too long to avoid admitting a "
                        "mistake. Recency Bias assumes the last two weeks' trend will continue "
                        "forever. Written checklists and pre-committed limits counteract all four."
                    ),
                    practical_example=(
                        "Refusing to sell a weak position because 'it is down 8% from my buy "
                        "price' is classic anchoring—ask instead: 'Would I buy this stock fresh "
                        "at today's price?'"
                    ),
                    realistic_scenario=(
                        "Before confirming a paper trade, a learner explicitly writes down one "
                        "reason the trade could fail—directly countering confirmation bias."
                    ),
                    key_takeaways=[
                        "The market does not know your entry price—avoid anchoring to break-even.",
                        "Actively look for disconfirming evidence before placing an order.",
                        "Pre-trade checklists and post-trade journals expose recurring biases.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="Refusing to exit an invalidated losing trade solely because you want it to 'get back to your purchase price' illustrates:",
                        options=[
                            {"key": "A", "label": "Anchoring bias"},
                            {"key": "B", "label": "Multi-timeframe alignment"},
                            {"key": "C", "label": "Positive expectancy"},
                        ],
                        correct_key="A",
                        explanation="Anchoring fixates on an irrelevant historical reference point—your own entry price.",
                    ),
                ),
            ],
            questions=[
                QuestionSeed(
                    assessment_type="MODULE_QUIZ",
                    question_type="SCENARIO",
                    scenario_context=(
                        "A paper trader only reads bullish articles after buying a stock and "
                        "dismisses weakening volume and sector headwinds."
                    ),
                    prompt="Which cognitive bias is most evident?",
                    options=[
                        {"key": "A", "label": "Confirmation bias"},
                        {"key": "B", "label": "Survivorship bias"},
                        {"key": "C", "label": "Liquidity preference"},
                    ],
                    correct_key="A",
                    explanation="Confirmation bias selectively filters evidence to validate an existing belief.",
                ),
                QuestionSeed(
                    assessment_type="FINAL_ASSESSMENT",
                    question_type="SCENARIO",
                    scenario_context=(
                        "An account has 50% win rate, average win ₹1,800, average loss ₹1,000, "
                        "and average round-trip simulated fees of ₹100 per trade."
                    ),
                    prompt="What is the net historical expectancy per trade after fees?",
                    options=[
                        {"key": "A", "label": "+₹300 per trade"},
                        {"key": "B", "label": "+₹400 per trade"},
                        {"key": "C", "label": "-₹100 per trade"},
                    ],
                    correct_key="A",
                    explanation="Gross expectancy = (0.50×1800) − (0.50×1000) = ₹400; minus ₹100 fees = +₹300 net.",
                ),
            ],
        ),
    ],
)
