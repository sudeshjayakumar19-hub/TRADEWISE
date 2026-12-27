from __future__ import annotations

from app.education_content.types import (
    CourseSeed,
    KnowledgeCheckSeed,
    LessonSeed,
    ModuleSeed,
    QuestionSeed,
)

INTERMEDIATE_COURSE = CourseSeed(
    slug="level-2-intermediate-technical-and-risk",
    title="Level 2 — Intermediate: Technical Analysis, Indicators & Risk Discipline",
    level="INTERMEDIATE",
    level_order=2,
    summary=(
        "Learn how to read price structure, support/resistance, and core technical indicators "
        "(SMA, EMA, RSI, MACD, Bollinger Bands, VWAP, Volume) alongside rigorous position sizing, "
        "risk/reward math, and trading psychology."
    ),
    estimated_hours=5,
    modules=[
        ModuleSeed(
            slug="intermediate-chart-structure",
            title="Technical Analysis, Support/Resistance & Chart Patterns",
            description=(
                "Understand what technical analysis can and cannot do, identify historical "
                "support/resistance zones, and interpret trendlines and price consolidations."
            ),
            market_scope="GLOBAL",
            pass_percentage=70,
            lessons=[
                LessonSeed(
                    slug="technical-analysis",
                    title="Technical Analysis",
                    estimated_minutes=8,
                    introduction=(
                        "Technical analysis studies historical price and volume patterns to "
                        "organize risk and understand market structure—not to predict the future "
                        "with certainty."
                    ),
                    definition=(
                        "Technical analysis is the discipline of evaluating securities by "
                        "analyzing statistical price and volume history on charts rather than "
                        "company financial statements."
                    ),
                    explanation=(
                        "Technical tools summarize past collective behavior—trends, ranges, "
                        "volatility shifts, and participation. Used responsibly, technical "
                        "analysis helps define objective entry zones, invalidation levels, and "
                        "risk/reward geometry. Used poorly (assuming indicators 'guarantee' "
                        "future direction), it leads to overtrading. Every pattern works in "
                        "probabilities, never certainties."
                    ),
                    practical_example=(
                        "On the historical TCS sample chart below, notice how zooming from 1M to "
                        "6M shifts your view from noisy daily swings to broader structural phases."
                    ),
                    realistic_scenario=(
                        "Two learners inspect the same chart: one searches for a 'magic signal,' "
                        "while the other identifies trend context, key historical price zones, "
                        "and where an idea would be invalidated."
                    ),
                    chart_config={
                        "symbol": "TCS",
                        "market": "IN",
                        "indicators": ["sma"],
                        "focus_caption": (
                            "Interactive Lab (Historical Sample Data): Compare 1M, 3M, and 6M "
                            "ranges on TCS to observe how technical context shifts with zoom."
                        ),
                    },
                    key_takeaways=[
                        "Technical analysis organizes historical price/volume context and risk levels.",
                        "No chart pattern or indicator guarantees future price movement.",
                        "Context, timeframe, and risk management matter more than isolated patterns.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="What is the most realistic purpose of technical analysis?",
                        options=[
                            {"key": "A", "label": "Guaranteeing profitable trades on every signal"},
                            {"key": "B", "label": "Structuring historical price/volume context and defining objective risk levels"},
                            {"key": "C", "label": "Eliminating the need for position sizing"},
                        ],
                        correct_key="B",
                        explanation="Technical analysis provides probabilistic context and clear invalidation points—never certainty.",
                    ),
                ),
                LessonSeed(
                    slug="support-and-resistance",
                    title="Support and Resistance",
                    estimated_minutes=9,
                    introduction=(
                        "Markets have memory. Price zones where buyers previously stepped in "
                        "aggressively or sellers repeatedly capped advances often attract renewed "
                        "attention when revisited."
                    ),
                    definition=(
                        "Support is a historical price zone where demand has previously slowed or "
                        "halted declines; Resistance is a historical zone where supply has "
                        "previously capped rallies."
                    ),
                    explanation=(
                        "Think of support and resistance as shaded zones rather than single-tick "
                        "lines—orders cluster around round numbers (like ₹1,300 or $200) and "
                        "prior swing highs/lows. Repeated tests of a level can gradually absorb "
                        "resting orders, making eventual breaks more likely. When broken cleanly, "
                        "former resistance sometimes transitions into support (polarity), though "
                        "false breaks happen frequently."
                    ),
                    practical_example=(
                        "Inspect HDFC Bank's historical sample chart below and locate price bands "
                        "where multiple daily lows clustered (support) versus swing highs that "
                        "repeatedly stalled (resistance)."
                    ),
                    realistic_scenario=(
                        "Instead of buying directly into a historical resistance ceiling, a "
                        "disciplined paper trader waits to observe how price behaves at the zone "
                        "and calculates risk/reward before risking virtual capital."
                    ),
                    chart_config={
                        "symbol": "HDFCBANK",
                        "market": "IN",
                        "indicators": [],
                        "focus_caption": (
                            "Interactive Lab (Historical Sample Data): Switch to 6M Candles on "
                            "HDFCBANK and trace horizontal swing lows (support) and swing highs (resistance)."
                        ),
                    },
                    key_takeaways=[
                        "Treat support and resistance as approximate zones, not exact single ticks.",
                        "More touches do not make a level unbreakable—orders can eventually exhaust.",
                        "Use historical zones to frame risk/reward rather than guessing tops or bottoms.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="Why are support and resistance better viewed as 'zones' rather than razor-thin single prices?",
                        options=[
                            {"key": "A", "label": "Because market orders and limit clusters span a small range around prior swings"},
                            {"key": "B", "label": "Because exchanges round all prices to ₹100"},
                            {"key": "C", "label": "Because charts cannot render horizontal lines"},
                        ],
                        correct_key="A",
                        explanation="Buyers and sellers rarely agree on one exact tick; resting liquidity forms a price band.",
                    ),
                ),
                LessonSeed(
                    slug="trendlines-and-chart-patterns",
                    title="Trendlines and Chart Patterns",
                    estimated_minutes=9,
                    introduction=(
                        "When markets trend or coil sideways, price swings often trace diagonal "
                        "boundaries and recognizable consolidation shapes."
                    ),
                    definition=(
                        "Trendlines connect successive rising swing lows (uptrend) or falling "
                        "swing highs (downtrend); chart patterns are recurring consolidation "
                        "structures such as ranges, triangles, flags, and double tops/bottoms."
                    ),
                    explanation=(
                        "A trendline needs at least two swing points to draw and a third touch "
                        "to validate—and should never be forced to fit noise. Continuation "
                        "patterns (flags, channels, ascending triangles) reflect pauses inside "
                        "an existing trend, while reversal patterns (double tops, head-and-"
                        "shoulders) highlight waning momentum. Always remember that subjective "
                        "patterns frequently fail and must be paired with strict risk rules."
                    ),
                    practical_example=(
                        "Examine Microsoft's (MSFT) 6M historical sample chart below to spot "
                        "trending legs separated by sideways consolidation bands."
                    ),
                    realistic_scenario=(
                        "A learner spots a symmetrical triangle and resists predicting which side "
                        "breaks first, recognizing consolidation simply signals compressed "
                        "volatility awaiting directional resolution."
                    ),
                    chart_config={
                        "symbol": "MSFT",
                        "market": "US",
                        "indicators": ["sma"],
                        "focus_caption": (
                            "Interactive Lab (Historical Sample Data): Observe trending advances "
                            "and consolidation ranges on MSFT across 6M daily candles."
                        ),
                    },
                    key_takeaways=[
                        "Never force diagonal trendlines across candle bodies just to confirm a bias.",
                        "Chart patterns describe supply/demand pauses—they do not guarantee breakout direction.",
                        "Define invalidation clearly in case a pattern fails.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="What does a tightening sideways consolidation pattern primarily indicate?",
                        options=[
                            {"key": "A", "label": "A guaranteed upward rally"},
                            {"key": "B", "label": "Temporary equilibrium and compressing price range between buyers and sellers"},
                            {"key": "C", "label": "That volume has permanently dropped to zero"},
                        ],
                        correct_key="B",
                        explanation="Consolidations reflect temporary balance between supply and demand without guaranteeing direction.",
                    ),
                ),
            ],
            questions=[
                QuestionSeed(
                    assessment_type="MODULE_QUIZ",
                    question_type="MULTIPLE_CHOICE",
                    prompt="Which statement about support and resistance is most accurate?",
                    options=[
                        {"key": "A", "label": "They are historical zones where buying or selling interest clustered"},
                        {"key": "B", "label": "They never break once touched three times"},
                        {"key": "C", "label": "They predict exact future closing prices"},
                    ],
                    correct_key="A",
                    explanation="Support and resistance are historical liquidity zones that can hold or break.",
                ),
                QuestionSeed(
                    assessment_type="FINAL_ASSESSMENT",
                    question_type="SCENARIO",
                    scenario_context=(
                        "A stock rallies into a major prior swing-high resistance zone on declining "
                        "volume after a 15% run-up."
                    ),
                    prompt="What is the most disciplined analytical response?",
                    options=[
                        {"key": "A", "label": "Note the unfavorable immediate risk/reward at resistance and wait for clearer structure"},
                        {"key": "B", "label": "Buy immediately with 100% of virtual capital"},
                        {"key": "C", "label": "Ignore the prior swing high completely"},
                    ],
                    correct_key="A",
                    explanation="Recognizing nearby resistance helps avoid poor risk/reward entries.",
                ),
            ],
        ),
        ModuleSeed(
            slug="intermediate-core-indicators",
            title="Core Technical Indicators (SMA, EMA, RSI, MACD, BBands, VWAP & Volume)",
            description=(
                "Master the math, visual behavior, and limitations of every technical indicator "
                "available on TRADEWISE using live interactive historical sample charts."
            ),
            market_scope="GLOBAL",
            pass_percentage=70,
            lessons=[
                LessonSeed(
                    slug="sma-and-ema",
                    title="SMA and EMA",
                    estimated_minutes=9,
                    introduction=(
                        "Moving averages are the most widely used trend-smoothing overlays. "
                        "Compare SMA (20) and EMA (20) directly on the live sample chart below."
                    ),
                    definition=(
                        "A Simple Moving Average (SMA) weights the last N closing prices equally, "
                        "whereas an Exponential Moving Average (EMA) assigns heavier weight to "
                        "more recent closes using the multiplier 2 / (N + 1)."
                    ),
                    explanation=(
                        "Because SMA treats day 1 and day 20 identically, it creates a smoother "
                        "line with slightly more lag. EMA responds quicker to sharp shifts in "
                        "price—helpful during fast trends, though more prone to whipsaws in "
                        "choppy sideways markets. Moving averages summarize past trend slope; "
                        "they are lagging descriptors, not predictive forecasts."
                    ),
                    practical_example=(
                        "On the Infosys (INFY) sample chart below, both SMA (20) (amber) and "
                        "EMA (20) (blue) are enabled. Notice how the blue EMA hugs sudden turns "
                        "faster while the amber SMA stays slightly smoother."
                    ),
                    realistic_scenario=(
                        "During a sideways range, price crosses back and forth across the 20-day "
                        "EMA repeatedly. Recognizing the flat slope prevents a learner from "
                        "chasing false 'crossover' myths."
                    ),
                    chart_config={
                        "symbol": "INFY",
                        "market": "IN",
                        "indicators": ["sma", "ema"],
                        "focus_caption": (
                            "Interactive Lab (Historical Sample Data): Compare amber SMA (20) vs. "
                            "blue EMA (20) on INFY to observe responsiveness vs. smoothness."
                        ),
                    },
                    key_takeaways=[
                        "SMA weights all N closes equally; EMA emphasizes recent closes.",
                        "Both are lagging trend summaries—flat slopes indicate sideways conditions.",
                        "Never treat a moving-average cross alone as an automatic buy or sell signal.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="Why does an EMA (20) react faster to a sudden price jump than an SMA (20)?",
                        options=[
                            {"key": "A", "label": "Because EMA assigns greater mathematical weight to the most recent closing prices"},
                            {"key": "B", "label": "Because EMA uses future prices"},
                            {"key": "C", "label": "Because EMA ignores volume"},
                        ],
                        correct_key="A",
                        explanation="The EMA smoothing factor weights recent bars more heavily than older bars.",
                    ),
                ),
                LessonSeed(
                    slug="rsi-and-macd",
                    title="RSI and MACD",
                    estimated_minutes=10,
                    introduction=(
                        "Momentum oscillators sit beneath the main price chart to measure the "
                        "speed and persistence of historical price moves. Explore RSI (14) and "
                        "MACD (12, 26, 9) interactively below."
                    ),
                    definition=(
                        "RSI (0–100) compares average recent gains to average recent losses via "
                        "Wilder smoothing; MACD measures the spread between a 12-period EMA and "
                        "a 26-period EMA alongside a 9-period signal EMA and histogram."
                    ),
                    explanation=(
                        "Common RSI reference lines at 70 and 30 indicate stretched short-term "
                        "moves—NOT automatic sell or buy commands. In a strong uptrend, RSI can "
                        "remain above 65–75 for weeks while price keeps climbing. MACD visualizes "
                        "trend momentum expansion (widening positive/negative histogram) versus "
                        "momentum deceleration (shrinking histogram toward zero). Both derive "
                        "purely from past closing prices."
                    ),
                    practical_example=(
                        "Inspect NVIDIA's (NVDA) historical sample chart below with both RSI (14) "
                        "and MACD (12, 26, 9) sub-panes enabled."
                    ),
                    realistic_scenario=(
                        "A beginner sees RSI hit 72 in a steady uptrend and assumes price 'must' "
                        "crash immediately. Reviewing historical charts teaches them elevated RSI "
                        "often reflects sustained momentum rather than an instant reversal."
                    ),
                    chart_config={
                        "symbol": "NVDA",
                        "market": "US",
                        "indicators": ["rsi", "macd"],
                        "focus_caption": (
                            "Interactive Lab (Historical Sample Data): Compare price swings on "
                            "NVDA with the RSI (14) and MACD (12, 26, 9) oscillator sub-panes below."
                        ),
                    },
                    key_takeaways=[
                        "RSI bounds recent gain/loss balance between 0 and 100.",
                        "MACD tracks the spread between fast (12) and slow (26) EMAs plus a 9-EMA signal line.",
                        "Extreme oscillator readings describe stretched historical momentum—never guaranteed reversals.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="What does the MACD histogram mathematically measure?",
                        options=[
                            {"key": "A", "label": "The difference between the MACD line and its 9-period Signal line"},
                            {"key": "B", "label": "Daily share volume"},
                            {"key": "C", "label": "Exact future return percentage"},
                        ],
                        correct_key="A",
                        explanation="MACD Histogram = MACD Line − Signal Line, visualizing momentum acceleration or contraction.",
                    ),
                ),
                LessonSeed(
                    slug="bollinger-bands",
                    title="Bollinger Bands",
                    estimated_minutes=8,
                    introduction=(
                        "Markets alternate between quiet compression and energetic expansion. "
                        "Bollinger Bands wrap price in a dynamic volatility envelope."
                    ),
                    definition=(
                        "Bollinger Bands plot a 20-period SMA as the middle band, with upper and "
                        "lower bands placed two rolling standard deviations above and below."
                    ),
                    explanation=(
                        "When historical price dispersion rises, standard deviation expands and "
                        "the bands widen. When volatility subsides, the bands narrow into a "
                        "'squeeze.' A common misconception is that touching the upper band means "
                        "'sell' or touching the lower band means 'buy'—during strong trends, "
                        "price can 'walk the band' for many consecutive bars."
                    ),
                    practical_example=(
                        "Study Apple's (AAPL) sample chart below with Bollinger Bands (20, 2) "
                        "enabled and notice how band width expands during sharper swings and "
                        "narrows during calm stretches."
                    ),
                    realistic_scenario=(
                        "Seeing narrowed Bollinger Bands, a trader notes volatility is compressed "
                        "and prepares objective risk levels without guessing breakout direction."
                    ),
                    chart_config={
                        "symbol": "AAPL",
                        "market": "US",
                        "indicators": ["bbands"],
                        "focus_caption": (
                            "Interactive Lab (Historical Sample Data): Observe upper, middle "
                            "(20-SMA), and lower Bollinger Bands expanding and contracting on AAPL."
                        ),
                    },
                    key_takeaways=[
                        "Band width directly reflects rolling historical price volatility.",
                        "Band touches describe statistical extremes, not automatic reversal signals.",
                        "Volatility contraction often precedes expansion, though direction remains uncertain.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="What causes Bollinger Bands to widen noticeably on a chart?",
                        options=[
                            {"key": "A", "label": "An increase in the rolling standard deviation (volatility) of closing prices"},
                            {"key": "B", "label": "A decrease in the stock's share count"},
                            {"key": "C", "label": "Switching from light theme to dark theme"},
                        ],
                        correct_key="A",
                        explanation="Upper and lower bands sit ±2 standard deviations from the SMA, so higher volatility widens the envelope.",
                    ),
                ),
                LessonSeed(
                    slug="vwap-explained",
                    title="VWAP (Volume-Weighted Average Price)",
                    estimated_minutes=8,
                    introduction=(
                        "Unlike moving averages that treat quiet days and high-volume days "
                        "equally, VWAP weights prices by actual traded share volume."
                    ),
                    definition=(
                        "VWAP is the cumulative ratio of traded value (Typical Price × Volume) "
                        "divided by cumulative Volume over a defined historical window."
                    ),
                    explanation=(
                        "Typical Price is (High + Low + Close) / 3. Institutional execution desks "
                        "use VWAP as an execution quality benchmark: buying below VWAP indicates "
                        "paying less than the period's volume-weighted consensus price. On daily "
                        "charts, anchored/window VWAP acts as a descriptive volume-weighted "
                        "equilibrium line across the selected range."
                    ),
                    practical_example=(
                        "Inspect ICICI Bank's sample chart below with VWAP (dotted teal line) "
                        "enabled and compare how price oscillates around the volume-weighted average."
                    ),
                    realistic_scenario=(
                        "A heavy-volume session at ₹1,260 shifts VWAP noticeably more than three "
                        "quiet, low-volume sessions at ₹1,290—showing where real volume transacted."
                    ),
                    chart_config={
                        "symbol": "ICICIBANK",
                        "market": "IN",
                        "indicators": ["vwap"],
                        "focus_caption": (
                            "Interactive Lab (Historical Sample Data): Compare ICICIBANK's daily "
                            "closes against the cumulative dotted VWAP reference line."
                        ),
                    },
                    key_takeaways=[
                        "VWAP incorporates both price and volume, weighting high-turnover bars more heavily.",
                        "Institutions benchmark execution quality against VWAP.",
                        "VWAP is a descriptive equilibrium reference, not a standalone buy/sell trigger.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="How does VWAP differ fundamentally from an SMA?",
                        options=[
                            {"key": "A", "label": "VWAP weights prices by traded share volume; SMA weights every bar equally"},
                            {"key": "B", "label": "VWAP ignores closing prices"},
                            {"key": "C", "label": "SMA can only be calculated on US stocks"},
                        ],
                        correct_key="A",
                        explanation="VWAP multiplies typical price by volume so heavy-volume bars carry greater influence.",
                    ),
                ),
                LessonSeed(
                    slug="volume-analysis",
                    title="Volume Analysis",
                    estimated_minutes=8,
                    introduction=(
                        "Volume is the fuel gauge of market participation. Reading volume bars "
                        "alongside candlesticks helps separate broad conviction from thin moves."
                    ),
                    definition=(
                        "Volume analysis examines the number of shares traded per bar relative to "
                        "recent averages to contextualize price trends, consolidations, and breakouts."
                    ),
                    explanation=(
                        "Rising price alongside expanding volume indicates wider buyer "
                        "participation; shrinking volume during a pullback can suggest temporary "
                        "profit-taking rather than heavy liquidation. Conversely, sudden climactic "
                        "volume spikes after an extended move often signal emotional exhaustion. "
                        "Because volume varies vastly between stocks, always compare a stock's "
                        "volume against its own recent baseline."
                    ),
                    practical_example=(
                        "Examine Amazon (AMZN) below with Volume enabled and compare tall volume "
                        "spikes against candle body sizes."
                    ),
                    realistic_scenario=(
                        "A stock nudges past a prior high on 40% below-average volume. A patient "
                        "learner treats the move cautiously instead of assuming strong momentum."
                    ),
                    chart_config={
                        "symbol": "AMZN",
                        "market": "US",
                        "indicators": ["sma"],
                        "focus_caption": (
                            "Interactive Lab (Historical Sample Data): Compare AMZN volume bars "
                            "with candle ranges to spot high-participation vs. quiet sessions."
                        ),
                    },
                    key_takeaways=[
                        "Compare current volume against each instrument's own typical volume baseline.",
                        "High-volume moves reflect broader participation than thin-volume drift.",
                        "Volume adds context to price structure rather than predicting outcomes alone.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="Why should you compare a stock's daily volume against its own recent average rather than another stock?",
                        options=[
                            {"key": "A", "label": "Because different companies have vastly different share counts and normal turnover"},
                            {"key": "B", "label": "Because exchanges hide volume on large-cap stocks"},
                            {"key": "C", "label": "Because volume is measured in INR on NSE"},
                        ],
                        correct_key="A",
                        explanation="Normal daily share turnover depends on float and liquidity, making relative volume meaningful.",
                    ),
                ),
            ],
            questions=[
                QuestionSeed(
                    assessment_type="MODULE_QUIZ",
                    question_type="MULTIPLE_CHOICE",
                    prompt="Which indicator measures rolling historical volatility using standard deviation bands?",
                    options=[
                        {"key": "A", "label": "Bollinger Bands"},
                        {"key": "B", "label": "RSI"},
                        {"key": "C", "label": "VWAP"},
                    ],
                    correct_key="A",
                    explanation="Bollinger Bands plot ±2 rolling standard deviations around a 20-period SMA.",
                ),
                QuestionSeed(
                    assessment_type="MODULE_QUIZ",
                    question_type="SCENARIO",
                    scenario_context=(
                        "During a strong multi-week rally, RSI (14) rises to 74 and stays between "
                        "68 and 78 for ten consecutive sessions."
                    ),
                    prompt="What does this demonstrate about RSI?",
                    options=[
                        {"key": "A", "label": "Elevated RSI reflects strong momentum and is NOT an automatic reversal guarantee"},
                        {"key": "B", "label": "The RSI calculation must be broken"},
                        {"key": "C", "label": "Price is mathematically forced to fall the next day"},
                    ],
                    correct_key="A",
                    explanation="RSI can stay elevated in strong trends; 70/30 are descriptive reference thresholds, not guarantees.",
                ),
                QuestionSeed(
                    assessment_type="FINAL_ASSESSMENT",
                    question_type="MULTIPLE_CHOICE",
                    prompt="Which three components make up MACD (12, 26, 9)?",
                    options=[
                        {"key": "A", "label": "MACD line (EMA12−EMA26), 9-EMA Signal line, and Histogram"},
                        {"key": "B", "label": "Open, High, and Low prices"},
                        {"key": "C", "label": "Upper band, Lower band, and Volume"},
                    ],
                    correct_key="A",
                    explanation="MACD combines the 12/26 EMA spread, its 9-period EMA signal line, and their difference as a histogram.",
                ),
                QuestionSeed(
                    assessment_type="FINAL_ASSESSMENT",
                    question_type="SCENARIO",
                    scenario_context=(
                        "A stock trades 10,000,000 shares near ₹1,280 and only 500,000 shares near "
                        "₹1,330 over a week."
                    ),
                    prompt="Where will the period's VWAP sit relative to the simple average of ₹1,305?",
                    options=[
                        {"key": "A", "label": "Much closer to ₹1,280 because VWAP weights by volume"},
                        {"key": "B", "label": "Much closer to ₹1,330"},
                        {"key": "C", "label": "Exactly at ₹1,305 regardless of volume"},
                    ],
                    correct_key="A",
                    explanation="VWAP gives proportional weight to share volume, pulling the average toward ₹1,280.",
                ),
            ],
        ),
        ModuleSeed(
            slug="intermediate-risk-and-psychology",
            title="Risk/Reward, Position Sizing, Stop-Losses & Trading Psychology",
            description=(
                "Turn chart observation into disciplined execution with mathematical position "
                "sizing, risk/reward ratios, stop-loss planning, and emotional control."
            ),
            market_scope="GLOBAL",
            pass_percentage=70,
            lessons=[
                LessonSeed(
                    slug="risk-reward-ratio",
                    title="Risk/Reward Ratio",
                    estimated_minutes=8,
                    introduction=(
                        "You do not need to be right on 80% of trades to manage a disciplined "
                        "process—what matters is how much you lose when wrong versus how much you "
                        "make when right."
                    ),
                    definition=(
                        "Risk/Reward Ratio compares planned downside risk per share (Entry − "
                        "Invalidation) against planned upside target (Target − Entry)."
                    ),
                    explanation=(
                        "At a 1:1 risk/reward ratio, you must win over 50% of trades (plus cover "
                        "brokerage and slippage) to break even. At a 1:2 ratio, breaking even "
                        "before fees requires winning just 33.4% of trades; at 1:3, only 25%. "
                        "However, very distant targets also have lower probability of being "
                        "reached—realistic targets must respect actual market structure and "
                        "volatility rather than arbitrary wishes."
                    ),
                    practical_example=(
                        "Entry ₹1,000, invalidation stop ₹960 (risk ₹40/share), target ₹1,080 "
                        "(reward ₹80/share) equals a 1:2 risk/reward ratio."
                    ),
                    realistic_scenario=(
                        "Before clicking Confirm on a simulated paper trade, a learner checks "
                        "that nearby resistance is at least twice as far away as their planned "
                        "downside invalidation level."
                    ),
                    visual_guide={
                        "type": "cards",
                        "title": "Break-Even Win Rates (Before Fees & Slippage)",
                        "items": [
                            {"label": "1:1 Risk/Reward", "detail": "Needs > 50.0% win rate to break even"},
                            {"label": "1:2 Risk/Reward", "detail": "Needs > 33.3% win rate to break even"},
                            {"label": "1:3 Risk/Reward", "detail": "Needs > 25.0% win rate to break even"},
                        ],
                    },
                    key_takeaways=[
                        "Always measure downside risk BEFORE estimating potential upside.",
                        "Higher reward targets reduce break-even win rate but can also reduce hit rate.",
                        "Account for simulated brokerage fees and slippage in net reward calculations.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="Entry is $100, planned stop is $95, and target is $115. What is the Risk/Reward ratio?",
                        options=[
                            {"key": "A", "label": "1:2"},
                            {"key": "B", "label": "1:3"},
                            {"key": "C", "label": "3:1"},
                        ],
                        correct_key="B",
                        explanation="Risk = $5 ($100−$95); Reward = $15 ($115−$100); Ratio = 5:15 = 1:3.",
                    ),
                ),
                LessonSeed(
                    slug="position-sizing",
                    title="Position Sizing",
                    estimated_minutes=9,
                    introduction=(
                        "Even the clearest setup becomes dangerous if oversized. Position sizing "
                        "translates your account balance and risk limit into an exact share count."
                    ),
                    definition=(
                        "Position sizing calculates the number of shares to purchase so that if "
                        "price reaches your stop-loss level, the resulting loss stays within your "
                        "predetermined percentage of total capital."
                    ),
                    explanation=(
                        "Use the standard fixed-fractional formula: "
                        "Share Quantity = floor(Account Risk Amount / Risk Per Share). "
                        "Additionally, enforce a maximum single-position allocation cap (for "
                        "example, no more than 15%–20% of total capital in one equity) so an "
                        "unexpected overnight gap cannot cause catastrophic damage. Inside "
                        "TRADEWISE's Paper Trading Order Ticket, watch the position-allocation "
                        "percentage before confirming any order."
                    ),
                    practical_example=(
                        "Account capital: ₹5,00,000. Max risk per trade (1%): ₹5,000. Entry: "
                        "₹1,250, planned stop: ₹1,200 (risk ₹50/share). Position size = "
                        "₹5,000 / ₹50 = 100 shares (total capital allocated: ₹1,25,000 = 25%)."
                    ),
                    realistic_scenario=(
                        "A trader notices a volatile stock needs a wide $10 stop instead of a $2 "
                        "stop. Using the formula automatically shrinks share count by 5x so "
                        "dollar risk remains identical."
                    ),
                    key_takeaways=[
                        "Shares = Account Risk Amount ÷ Per-Share Stop Distance.",
                        "Higher volatility requires wider stops and therefore SMALLER share quantities.",
                        "Combine risk-based sizing with a maximum capital-allocation cap per stock.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="Your $50,000 account risks 1% ($500) per trade. Entry is $200 with a $190 stop ($10 risk/share). How many shares fit your rule?",
                        options=[
                            {"key": "A", "label": "50 shares"},
                            {"key": "B", "label": "250 shares"},
                            {"key": "C", "label": "10 shares"},
                        ],
                        correct_key="A",
                        explanation="$500 risk budget ÷ $10 risk per share = 50 shares ($10,000 allocation = 20% of capital).",
                    ),
                ),
                LessonSeed(
                    slug="stop-loss-concepts",
                    title="Stop-Loss Concepts",
                    estimated_minutes=8,
                    introduction=(
                        "Every trade idea has a point where the original reason for entering is "
                        "no longer valid. Defining that point objectively is what a stop-loss does."
                    ),
                    definition=(
                        "A stop-loss is a predetermined exit level chosen before entry to limit "
                        "loss when price invalidates a trade thesis."
                    ),
                    explanation=(
                        "Effective stops sit at logical structural invalidation levels (such as "
                        "below a key support zone or volatility buffer), rather than arbitrary "
                        "round percentages placed right inside normal daily noise. Never widen a "
                        "stop-loss further away just to avoid accepting a planned loss—doing so "
                        "breaks your position-sizing math. Also understand gap risk: overnight "
                        "news can open a stock below your stop level in live markets."
                    ),
                    practical_example=(
                        "Buying a stock above ₹1,200 support with daily swings of ₹20, placing a "
                        "stop at ₹1,198 sits inside routine noise, whereas placing invalidation "
                        "below the zone (e.g., ₹1,165) with smaller share size respects volatility."
                    ),
                    realistic_scenario=(
                        "When a paper position hits the learner's pre-written invalidation level, "
                        "they execute a disciplined simulated Sell instead of hoping for a rebound."
                    ),
                    key_takeaways=[
                        "Choose invalidation levels from structure and volatility BEFORE entering.",
                        "Never move a stop farther away to 'give a losing trade more room.'",
                        "Recognize overnight gap risk when holding equities across sessions.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="Why is moving a planned stop-loss farther away during a losing trade harmful?",
                        options=[
                            {"key": "A", "label": "It breaks your pre-calculated risk budget and turns small planned losses into large drawdowns"},
                            {"key": "B", "label": "It automatically lowers brokerage fees"},
                            {"key": "C", "label": "It guarantees the stock will bounce back"},
                        ],
                        correct_key="A",
                        explanation="Widening stops destroys risk discipline and exposes the account to oversized losses.",
                    ),
                ),
                LessonSeed(
                    slug="trading-psychology",
                    title="Trading Psychology",
                    estimated_minutes=8,
                    introduction=(
                        "Charts and formulas are only half the craft. Fear, greed, impatience, "
                        "and revenge-trading derail more accounts than lack of indicators ever will."
                    ),
                    definition=(
                        "Trading psychology is the study of how human emotions and cognitive "
                        "shortcuts influence decision-making under financial uncertainty."
                    ),
                    explanation=(
                        "Four classic emotional traps affect beginners: FOMO (chasing a stock "
                        "after a big green candle), Loss Aversion (holding losers too long while "
                        "cutting winners too early), Revenge Trading (doubling size immediately "
                        "after a loss to 'make it back'), and Overconfidence after a lucky streak. "
                        "Paper trading helps you notice these impulses early, though real money "
                        "later intensifies emotions—making written rules essential."
                    ),
                    practical_example=(
                        "After two simulated losses in a day, taking a mandatory 24-hour review "
                        "pause prevents impulsive third and fourth orders."
                    ),
                    realistic_scenario=(
                        "Seeing NVDA jump 6% in one day, a learner feels urgent FOMO. Checking "
                        "their written checklist reminds them chasing stretched moves ruins risk/reward."
                    ),
                    key_takeaways=[
                        "Recognize FOMO, loss aversion, and revenge trading before clicking confirm.",
                        "Process quality (following rules) matters more than any single trade outcome.",
                        "Keep a brief trade journal noting both technical rationale and emotional state.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="Doubling your next order size immediately after a loss to quickly recover is an example of:",
                        options=[
                            {"key": "A", "label": "Revenge trading"},
                            {"key": "B", "label": "Fixed-fractional position sizing"},
                            {"key": "C", "label": "Diversification"},
                        ],
                        correct_key="A",
                        explanation="Revenge trading escalates risk emotionally and frequently compounds drawdowns.",
                    ),
                ),
                LessonSeed(
                    slug="trading-plans-and-discipline",
                    title="Trading Plans and Discipline",
                    estimated_minutes=8,
                    introduction=(
                        "A written trading plan shifts decisions from heated market moments to "
                        "calm preparation beforehand."
                    ),
                    definition=(
                        "A trading plan is a written rulebook specifying which markets you trade, "
                        "setup criteria, position-sizing limits, entry/exit mechanics, maximum "
                        "drawdown rules, and review cadence."
                    ),
                    explanation=(
                        "Every structured plan answers six questions before any order is placed: "
                        "(1) Which market & liquid equities are eligible? (2) What defines a valid "
                        "setup? (3) Where is invalidation? (4) How many shares fit my 1%–2% risk "
                        "rule? (5) How will exits or partial scaling work? (6) When do I stop and "
                        "review? Reviewing your TRADEWISE Order Book, Trade History, and Ledger "
                        "weekly reveals whether results came from discipline or impulsive drift."
                    ),
                    practical_example=(
                        "A clean Phase 1 paper plan: trade only liquid NSE large-caps in INR "
                        "using Limit orders, max 1% risk per trade, max 4 open positions, weekly "
                        "ledger & P&L review."
                    ),
                    realistic_scenario=(
                        "By reviewing 20 simulated trades in the TRADEWISE Trade History tab, a "
                        "learner discovers their disciplined planned trades outperformed "
                        "impulsive Market buys by a wide margin."
                    ),
                    key_takeaways=[
                        "Write your entry, exit, sizing, and review rules while calm—not mid-trade.",
                        "Audit your paper Order Book and Ledger regularly to measure rule adherence.",
                        "Consistency beats excitement over a large sample of trades.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="When should you define your exit and risk-sizing rules for a trade?",
                        options=[
                            {"key": "A", "label": "Before submitting the order"},
                            {"key": "B", "label": "Only after the trade shows a loss"},
                            {"key": "C", "label": "Never—decide purely on instinct"},
                        ],
                        correct_key="A",
                        explanation="Pre-defining rules before entry prevents emotional improvisation.",
                    ),
                ),
            ],
            questions=[
                QuestionSeed(
                    assessment_type="MODULE_QUIZ",
                    question_type="SCENARIO",
                    scenario_context=(
                        "An account has ₹4,00,000 virtual capital and caps single-trade risk at "
                        "1% (₹4,000). Entry is ₹800 and planned invalidation stop is ₹760."
                    ),
                    prompt="How many shares match the fixed-fractional position-sizing rule?",
                    options=[
                        {"key": "A", "label": "100 shares"},
                        {"key": "B", "label": "500 shares"},
                        {"key": "C", "label": "40 shares"},
                    ],
                    correct_key="A",
                    explanation="₹4,000 risk ÷ ₹40 per-share stop distance = 100 shares.",
                ),
                QuestionSeed(
                    assessment_type="FINAL_ASSESSMENT",
                    question_type="MULTIPLE_CHOICE",
                    prompt="Which habit best counters FOMO and revenge trading?",
                    options=[
                        {"key": "A", "label": "Following a written pre-trade checklist, strict position sizing, and post-loss cooldowns"},
                        {"key": "B", "label": "Adding ten more oscillators to the chart"},
                        {"key": "C", "label": "Doubling order size after each losing trade"},
                    ],
                    correct_key="A",
                    explanation="Objective pre-trade rules and sizing constraints keep emotions from dictating execution.",
                ),
            ],
        ),
    ],
)
