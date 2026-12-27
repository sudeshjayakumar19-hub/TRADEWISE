from __future__ import annotations

from app.education_content.types import GlossarySeed

GLOSSARY_ENTRIES: tuple[GlossarySeed, ...] = (
    GlossarySeed(
        slug="ohlc",
        term="OHLC (Open, High, Low, Close)",
        category="Charting",
        simple_definition="The four core prices recorded for a financial instrument within a single chart timeframe.",
        detailed_explanation=(
            "Open is the first traded price of the interval, High is the peak price reached, Low "
            "is the lowest price reached, and Close is the final traded price. Together with "
            "Volume (OHLCV), they form candlestick and bar charts."
        ),
        practical_example="A daily candle on Reliance with O ₹1,268.60, H ₹1,281.40, L ₹1,268.40, C ₹1,277.10.",
        related_terms=["Candlestick", "Volume", "VWAP"],
    ),
    GlossarySeed(
        slug="liquidity",
        term="Liquidity",
        category="Market Mechanics",
        simple_definition="How quickly and easily a stock can be bought or sold without significantly moving its price.",
        detailed_explanation=(
            "High-liquidity stocks feature heavy daily share volume and tight bid-ask spreads, "
            "allowing orders to execute smoothly. Low-liquidity stocks carry wider spreads and "
            "higher slippage risk."
        ),
        practical_example="Large-cap stocks like HDFC Bank (NSE) and Apple (NASDAQ) have much higher liquidity than micro-cap equities.",
        related_terms=["Bid-Ask Spread", "Slippage", "Order Book"],
    ),
    GlossarySeed(
        slug="volatility",
        term="Volatility",
        category="Risk & Statistics",
        simple_definition="A statistical measure of how widely and rapidly an asset's price fluctuates over time.",
        detailed_explanation=(
            "Higher volatility means wider daily price swings (both upward and downward), "
            "increasing uncertainty and requiring smaller position sizes to keep dollar or rupee "
            "risk constant. Indicators like Bollinger Bands and ATR help visualize volatility."
        ),
        practical_example="A semiconductor stock moving ±3% daily has higher volatility than a consumer staple moving ±0.6%.",
        related_terms=["Bollinger Bands", "ATR", "Drawdown"],
    ),
    GlossarySeed(
        slug="spread",
        term="Bid-Ask Spread",
        category="Market Mechanics",
        simple_definition="The price gap between the highest buyer bid and the lowest seller ask.",
        detailed_explanation=(
            "The spread represents an immediate implicit transaction cost when crossing the order "
            "book with Market orders. Tight spreads lower execution friction; wide spreads erode "
            "short-term trade returns."
        ),
        practical_example="If Bid is $230.30 and Ask is $230.34, the spread is $0.04 per share.",
        related_terms=["Liquidity", "Slippage", "Market Order"],
    ),
    GlossarySeed(
        slug="slippage",
        term="Slippage",
        category="Execution",
        simple_definition="The difference between the expected reference price and the actual fill price of an order.",
        detailed_explanation=(
            "Slippage occurs during fast price changes or when large Market orders consume "
            "multiple levels of the order book. TRADEWISE models configurable simulated slippage "
            "(in basis points) on Market orders so learners see realistic execution drag."
        ),
        practical_example="With 5 bps simulated slippage on a ₹1,778.35 Market Buy, the simulated fill becomes ₹1,779.25.",
        related_terms=["Market Order", "Limit Order", "Bid-Ask Spread"],
    ),
    GlossarySeed(
        slug="market-capitalization",
        term="Market Capitalization",
        category="Fundamentals",
        simple_definition="Total market value of a publicly listed company's outstanding shares.",
        detailed_explanation=(
            "Calculated as Current Share Price multiplied by Total Shares Outstanding. Market cap "
            "categorizes companies into large-cap, mid-cap, and small-cap tiers—offering a true "
            "size comparison where raw share price alone does not."
        ),
        practical_example="100 million shares × $50 per share = $5 billion market capitalization.",
        related_terms=["Liquidity", "Volatility"],
    ),
    GlossarySeed(
        slug="drawdown",
        term="Drawdown",
        category="Risk & Statistics",
        simple_definition="The peak-to-trough percentage decline in an account's equity before a new high is achieved.",
        detailed_explanation=(
            "Maximum drawdown measures the worst historical drop experienced by a portfolio or "
            "strategy. Because drawdowns recover asymmetrically (a -50% drop needs +100% to "
            "recover), managing drawdown is central to longevity."
        ),
        practical_example="An account falling from ₹5,00,000 to ₹4,25,000 experiences a 15% drawdown.",
        related_terms=["Risk/Reward Ratio", "Position Sizing", "Expectancy"],
    ),
    GlossarySeed(
        slug="leverage",
        term="Leverage",
        category="Risk & Statistics",
        simple_definition="Using borrowed capital or margin to control a position larger than your cash balance.",
        detailed_explanation=(
            "Leverage magnifies both gains and losses proportionally—meaning a modest adverse "
            "price move can wipe out account equity rapidly. TRADEWISE Phase 1 intentionally "
            "disables leverage so learners master unlevered, long-only cash risk first."
        ),
        practical_example="5x leverage turns a 10% stock decline into a 50% equity loss before interest and fees.",
        related_terms=["Drawdown", "Position Sizing", "Stop-Loss"],
    ),
    GlossarySeed(
        slug="risk-reward-ratio",
        term="Risk/Reward Ratio",
        category="Risk & Statistics",
        simple_definition="The comparison between potential loss on a trade and its planned target gain.",
        detailed_explanation=(
            "Expressed as Risk : Reward (e.g., 1:2 means risking ₹1,000 for a planned ₹2,000 "
            "target). Favorable risk/reward ratios reduce the win rate required to break even, "
            "though targets are never guaranteed to be reached."
        ),
        practical_example="Buying at $100 with a $95 stop ($5 risk) and $115 target ($15 reward) is a 1:3 ratio.",
        related_terms=["Expectancy", "Stop-Loss", "Position Sizing"],
    ),
    GlossarySeed(
        slug="position-sizing",
        term="Position Sizing",
        category="Risk & Statistics",
        simple_definition="Determining how many shares to buy so a trade's potential loss stays within your risk limit.",
        detailed_explanation=(
            "A standard formula is: Shares = (Account Risk Amount) / (Entry Price − Stop Price), "
            "subject to available cash and concentration caps. Proper sizing prevents any single "
            "idea from dominating portfolio outcomes."
        ),
        practical_example="Risking ₹5,000 with a ₹50 per-share stop distance yields a position size of 100 shares.",
        related_terms=["Risk/Reward Ratio", "Stop-Loss", "Drawdown"],
    ),
    GlossarySeed(
        slug="stop-loss",
        term="Stop-Loss",
        category="Risk & Statistics",
        simple_definition="A predefined price level at which a trader plans to exit a losing position to cap downside.",
        detailed_explanation=(
            "Stop-loss levels define where your original thesis is invalidated. In live markets, "
            "gaps overnight can still cause fills worse than a stop price—another reason position "
            "sizing remains essential."
        ),
        practical_example="Entering at ₹1,300 with an invalidation stop below support at ₹1,260 caps planned per-share risk at ₹40.",
        related_terms=["Position Sizing", "Support & Resistance", "Risk/Reward Ratio"],
    ),
    GlossarySeed(
        slug="candlestick",
        term="Candlestick",
        category="Charting",
        simple_definition="A chart bar depicting Open, High, Low, and Close with a colored body and upper/lower wicks.",
        detailed_explanation=(
            "Bullish candles close above their open; bearish candles close below their open. "
            "Body length reflects directional conviction over the interval, while wicks show "
            "intraday extremes rejected before the close."
        ),
        practical_example="A long green body closing near its high indicates steady buying pressure across the session.",
        related_terms=["OHLC (Open, High, Low, Close)", "Support & Resistance"],
    ),
    GlossarySeed(
        slug="support-and-resistance",
        term="Support & Resistance",
        category="Technical Analysis",
        simple_definition="Historical price zones where buying interest (support) or selling supply (resistance) repeatedly emerged.",
        detailed_explanation=(
            "Support and resistance work best as approximate zones rather than razor-thin lines. "
            "When a resistance zone breaks decisively, market participants often watch whether it "
            "later acts as support—though breaks frequently fail."
        ),
        practical_example="A stock bouncing three times near ₹1,220 forms a historical support zone around ₹1,215–₹1,225.",
        related_terms=["Candlestick", "Breakout", "Stop-Loss"],
    ),
    GlossarySeed(
        slug="sma",
        term="Simple Moving Average (SMA)",
        category="Technical Indicators",
        simple_definition="The unweighted arithmetic average of closing prices over a fixed number of historical bars.",
        detailed_explanation=(
            "An SMA(20) sums the last 20 closing prices and divides by 20, smoothing day-to-day "
            "noise. Because it averages historical closes equally, it lags sudden turning points."
        ),
        practical_example="Enable SMA (20) on TRADEWISE charts to visualize the rolling 20-bar historical trend line.",
        related_terms=["Exponential Moving Average (EMA)", "Bollinger Bands"],
    ),
    GlossarySeed(
        slug="ema",
        term="Exponential Moving Average (EMA)",
        category="Technical Indicators",
        simple_definition="A moving average that applies greater weight to more recent historical closing prices.",
        detailed_explanation=(
            "Using a smoothing multiplier of 2 / (Period + 1), the EMA reacts faster to recent "
            "price changes than an SMA of the same length, making it popular for trend context "
            "and MACD construction."
        ),
        practical_example="EMA (20) hugs sharp swings on NVDA more closely than SMA (20) on the same sample chart.",
        related_terms=["Simple Moving Average (SMA)", "MACD"],
    ),
    GlossarySeed(
        slug="rsi",
        term="Relative Strength Index (RSI)",
        category="Technical Indicators",
        simple_definition="A momentum oscillator bounded between 0 and 100 comparing recent average gains to average losses.",
        detailed_explanation=(
            "Standard RSI(14) uses Wilder smoothing over 14 bars. Readings above 70 or below 30 "
            "indicate historically stretched recent moves, NOT automatic reversal signals—strong "
            "trends can stay above 70 or below 30 for extended periods."
        ),
        practical_example="Enable RSI (14) in the TRADEWISE chart panel to compare momentum swings with price peaks.",
        related_terms=["MACD", "Volatility"],
    ),
    GlossarySeed(
        slug="macd",
        term="MACD (Moving Average Convergence Divergence)",
        category="Technical Indicators",
        simple_definition="An oscillator measuring the spread between a 12-period EMA and a 26-period EMA.",
        detailed_explanation=(
            "MACD plots three components: the MACD line (EMA12 − EMA26), the Signal line "
            "(9-period EMA of MACD), and the Histogram (MACD − Signal). It visualizes momentum "
            "expansion and contraction from historical prices."
        ),
        practical_example="When the MACD histogram narrows toward zero, the gap between fast and slow EMAs is shrinking.",
        related_terms=["Exponential Moving Average (EMA)", "Relative Strength Index (RSI)"],
    ),
    GlossarySeed(
        slug="bollinger-bands",
        term="Bollinger Bands",
        category="Technical Indicators",
        simple_definition="An SMA flanked by upper and lower bands placed two rolling standard deviations away.",
        detailed_explanation=(
            "Bollinger Bands automatically widen when historical price volatility rises and "
            "contract ('squeeze') when volatility subsides. Touching an upper or lower band is a "
            "statistical volatility observation, not a stand-alone trade signal."
        ),
        practical_example="Compare AAPL Bollinger Bands during quiet weeks versus volatile earnings-style swings.",
        related_terms=["Simple Moving Average (SMA)", "Volatility", "ATR"],
    ),
    GlossarySeed(
        slug="vwap",
        term="VWAP (Volume-Weighted Average Price)",
        category="Technical Indicators",
        simple_definition="The average price weighted by share volume traded across a period.",
        detailed_explanation=(
            "Computed as cumulative (Typical Price × Volume) divided by cumulative Volume. "
            "Institutional execution desks use VWAP as a benchmark to gauge whether fills occurred "
            "above or below the volume-weighted consensus price."
        ),
        practical_example="A day with heavy volume at ₹1,300 pulls VWAP closer to ₹1,300 than a low-volume spike to ₹1,340.",
        related_terms=["OHLC (Open, High, Low, Close)", "Liquidity"],
    ),
    GlossarySeed(
        slug="expectancy",
        term="Expectancy",
        category="Risk & Statistics",
        simple_definition="The average amount a trading system wins or loses per trade over a large sample.",
        detailed_explanation=(
            "Calculated as (Win Rate × Average Win) − (Loss Rate × Average Loss), net of fees "
            "and slippage. A strategy with a 40% win rate can still have positive historical "
            "expectancy if average wins meaningfully exceed average losses."
        ),
        practical_example="(0.40 × ₹3,000) − (0.60 × ₹1,200) = +₹480 average historical expectancy per trade.",
        related_terms=["Risk/Reward Ratio", "Drawdown"],
    ),
    GlossarySeed(
        slug="realised-vs-unrealised-pnl",
        term="Realised vs. Unrealised P&L",
        category="Portfolio Accounting",
        simple_definition="Realised P&L comes from closed sales; Unrealised P&L reflects open holdings marked to a reference price.",
        detailed_explanation=(
            "While you still hold shares, paper gains or losses fluctuate with the reference price "
            "and are 'unrealised.' Once you sell shares, the difference between execution price "
            "and average cost (minus simulated brokerage fees) locks in as 'realised' P&L."
        ),
        practical_example="Holding 10 HDFCBANK bought at ₹1,779.25 with reference ₹1,778.35 shows −₹9.00 unrealised P&L until sold.",
        related_terms=["Brokerage Fee", "Position Sizing"],
    ),
    GlossarySeed(
        slug="brokerage-fee",
        term="Brokerage & Transaction Charges",
        category="Execution",
        simple_definition="Commissions, exchange fees, and statutory costs incurred when orders execute.",
        detailed_explanation=(
            "Even small flat or percentage fees compound significantly for frequent traders. "
            "TRADEWISE displays simulated brokerage charges separately on both order confirmations "
            "and the immutable cash ledger."
        ),
        practical_example="₹20 flat fee + 10 bps on a ₹17,792.50 buy equals ₹37.79 in simulated brokerage.",
        related_terms=["Slippage", "Realised vs. Unrealised P&L"],
    ),
    GlossarySeed(
        slug="order-book",
        term="Order Book",
        category="Market Mechanics",
        simple_definition="The live electronic ledger of pending buy (bid) and sell (ask) limit orders arranged by price.",
        detailed_explanation=(
            "On exchanges, the order book shows market depth at each price tick. Inside your "
            "TRADEWISE paper account, your personal Order Book tracks Pending, Filled, Cancelled, "
            "and Rejected orders."
        ),
        practical_example="Inspecting pending Buy Limit orders in TRADEWISE shows the exact virtual cash reserved.",
        related_terms=["Bid-Ask Spread", "Limit Order", "Liquidity"],
    ),
    GlossarySeed(
        slug="atr",
        term="Average True Range (ATR)",
        category="Risk & Statistics",
        simple_definition="A volatility metric averaging the true high-to-low trading range (including overnight gaps) over N bars.",
        detailed_explanation=(
            "ATR does not measure price direction—it measures movement magnitude. Traders often "
            "express stop-loss distances or volatility regimes in multiples of ATR (e.g., 1.5× ATR) "
            "so risk adapts automatically to calmer or choppier markets."
        ),
        practical_example="If a stock's 14-day ATR is $4.00, a $1.00 stop-loss sits well inside normal daily noise.",
        related_terms=["Volatility", "Bollinger Bands", "Stop-Loss"],
    ),
)
