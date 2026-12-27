from __future__ import annotations

from app.education_content.types import (
    CourseSeed,
    KnowledgeCheckSeed,
    LessonSeed,
    ModuleSeed,
    QuestionSeed,
)

BEGINNER_COURSE = CourseSeed(
    slug="level-1-beginner-foundations",
    title="Level 1 — Beginner: Stock Market & Chart Foundations",
    level="BEGINNER",
    level_order=1,
    summary=(
        "Build rock-solid literacy in how Indian (NSE/BSE) and US (NYSE/NASDAQ) equity markets "
        "operate, how orders execute, how to read candlesticks and OHLCV data, and how to protect "
        "capital from day one."
    ),
    estimated_hours=4,
    modules=[
        ModuleSeed(
            slug="beginner-market-foundations",
            title="Market Foundations & Stock Exchanges",
            description=(
                "Understand what stock markets do, how exchanges match buyers and sellers, key "
                "differences between NSE/BSE and NYSE/NASDAQ, share ownership, and market cycles."
            ),
            market_scope="GLOBAL",
            pass_percentage=70,
            lessons=[
                LessonSeed(
                    slug="what-is-the-stock-market",
                    title="What Is the Stock Market?",
                    estimated_minutes=7,
                    introduction=(
                        "Before placing even a simulated trade, you need a clear mental model of "
                        "what the stock market actually is—and what it is not. Far from being a "
                        "random price screen, a stock market is a regulated network where "
                        "businesses raise capital and investors exchange ownership stakes."
                    ),
                    definition=(
                        "The stock market is an organized ecosystem of regulated exchanges, "
                        "clearing corporations, brokers, and investors where shares of publicly "
                        "listed companies are issued and traded transparently."
                    ),
                    explanation=(
                        "Stock markets serve two primary functions. First, in the primary market, "
                        "companies raise money from the public through an Initial Public Offering "
                        "(IPO) to fund expansion, research, or debt reduction. Second, in the "
                        "secondary market—what people interact with daily on NSE, BSE, NYSE, and "
                        "NASDAQ—existing investors buy and sell those shares with one another. "
                        "Prices move continuously based on changing expectations of company "
                        "earnings, macroeconomic conditions, interest rates, and supply-demand "
                        "imbalances. Because trades settle through central clearinghouses, "
                        "counterparty risk is minimized."
                    ),
                    practical_example=(
                        "When you buy 5 shares of Infosys on NSE in INR or 2 shares of Apple on "
                        "NASDAQ in USD, you are purchasing from another market participant willing "
                        "to sell at that price—not directly from Infosys or Apple."
                    ),
                    realistic_scenario=(
                        "Riya hears a friend say 'the stock market is just a casino.' After "
                        "studying how listed businesses generate real revenues and profits—and "
                        "how share prices reflect discounted expectations—she realizes prices can "
                        "fluctuate sharply in the short term while still representing fractional "
                        "ownership in operating enterprises."
                    ),
                    visual_guide={
                        "type": "flow",
                        "title": "Primary vs. Secondary Market Flow",
                        "items": [
                            {"label": "Primary Market (IPO)", "detail": "Company issues new shares -> Receives capital"},
                            {"label": "Secondary Market (Exchanges)", "detail": "Investor A sells shares <-> Investor B buys shares"},
                            {"label": "Clearinghouse", "detail": "Guarantees cash & share settlement between parties"},
                        ],
                    },
                    key_takeaways=[
                        "Stock markets connect capital-seeking companies with investors via regulated venues.",
                        "Daily trading occurs in the secondary market between investors, not with the company.",
                        "Share prices reflect collective supply, demand, and future expectations—never certainty.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="When you buy shares of a listed company on NSE or NASDAQ, who receives your purchase money?",
                        options=[
                            {"key": "A", "label": "The listed company directly"},
                            {"key": "B", "label": "Another market participant selling those existing shares"},
                            {"key": "C", "label": "The stock exchange keeps the entire purchase value"},
                        ],
                        correct_key="B",
                        explanation=(
                            "Secondary-market trades transfer existing shares between a buyer and "
                            "a seller; the company only receives capital when issuing new shares "
                            "(such as in an IPO)."
                        ),
                    ),
                ),
                LessonSeed(
                    slug="how-stock-exchanges-work",
                    title="How Stock Exchanges Work",
                    estimated_minutes=8,
                    introduction=(
                        "Every order you place travels through a structured matching process. "
                        "Understanding how an exchange's electronic order book matches buyers and "
                        "sellers explains why orders fill immediately at some prices and wait at "
                        "others."
                    ),
                    definition=(
                        "A stock exchange is a regulated marketplace that operates an electronic "
                        "order-matching engine, enforces listing standards, publishes official "
                        "price feeds, and coordinates settlement."
                    ),
                    explanation=(
                        "Modern exchanges operate Continuous Limit Order Books (CLOB). Buyers "
                        "submit bids (the highest prices they are willing to pay) and sellers "
                        "submit asks (the lowest prices they will accept). The matching engine "
                        "prioritizes orders using Price-Time Priority: better prices execute "
                        "first, and among orders at the same price, earlier submissions execute "
                        "first. Regulators—SEBI in India and the SEC in the United States—oversee "
                        "exchanges to maintain fair disclosure, surveillance against manipulation, "
                        "and circuit breakers during extreme volatility."
                    ),
                    practical_example=(
                        "Suppose two buyers place limit orders for HDFC Bank at ₹1,775.00: Trader A "
                        "at 09:20:01 IST and Trader B at 09:20:05 IST. If a seller hits ₹1,775.00, "
                        "Trader A's order fills first under Price-Time Priority."
                    ),
                    realistic_scenario=(
                        "During a sudden news release, stock prices drop 10% in minutes. Exchange "
                        "circuit breakers pause trading briefly so participants can digest "
                        "verified information instead of panic-selling into empty order books."
                    ),
                    visual_guide={
                        "type": "cards",
                        "title": "Price-Time Priority Rules",
                        "items": [
                            {"label": "1. Best Price Wins", "detail": "Higher bids and lower asks move to the front of the queue."},
                            {"label": "2. Earlier Time Wins Ties", "detail": "At identical prices, first-in-first-out (FIFO) applies."},
                            {"label": "3. Settlement Cycle", "detail": "Both India and the US use T+1 settlement for equities."},
                        ],
                    },
                    key_takeaways=[
                        "Electronic order books match buyers and sellers using Price-Time Priority.",
                        "Exchanges enforce listing compliance, market hours, and volatility circuit breakers.",
                        "SEBI (India) and the SEC (US) oversee market integrity and investor protection.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="Under Price-Time Priority, if two buy limit orders have the exact same price, which fills first?",
                        options=[
                            {"key": "A", "label": "The larger order quantity"},
                            {"key": "B", "label": "The order submitted earlier in time"},
                            {"key": "C", "label": "Orders are picked randomly"},
                        ],
                        correct_key="B",
                        explanation=(
                            "When prices tie, exchanges match orders FIFO—the earlier timestamp "
                            "gets priority."
                        ),
                    ),
                ),
                LessonSeed(
                    slug="nse-bse-nyse-nasdaq",
                    title="NSE, BSE, NYSE and NASDAQ",
                    estimated_minutes=8,
                    introduction=(
                        "TRADEWISE separates Indian (INR) and US (USD) markets because their "
                        "exchanges, currencies, trading sessions, and benchmark indices operate "
                        "independently. Knowing all four major venues keeps your analysis grounded."
                    ),
                    definition=(
                        "NSE and BSE are India's primary equity exchanges denominated in INR; "
                        "NYSE and NASDAQ are the United States' two flagship equity exchanges "
                        "denominated in USD."
                    ),
                    explanation=(
                        "In India, the National Stock Exchange (NSE) is home to the NIFTY 50 "
                        "benchmark and accounts for the majority of domestic equity turnover, "
                        "while the Bombay Stock Exchange (BSE)—Asia's oldest exchange—hosts the "
                        "30-stock SENSEX benchmark. Both trade regular equity sessions from "
                        "09:15 to 15:30 IST (Mon–Fri) in INR with ₹0.05 tick increments for most "
                        "stocks. In the US, the New York Stock Exchange (NYSE) combines electronic "
                        "matching with Designated Market Makers and lists many legacy industrial "
                        "and financial leaders (represented in the S&P 500 and Dow Jones), while "
                        "NASDAQ is an all-electronic venue famous for major technology firms "
                        "(tracked by the NASDAQ Composite). Regular US hours run 09:30 to 16:00 ET "
                        "in USD with $0.01 standard ticks."
                    ),
                    practical_example=(
                        "Reliance Industries trades on both NSE and BSE in INR (e.g., ₹1,277.10), "
                        "whereas Apple (AAPL) trades on NASDAQ in USD (e.g., $230.34). Because "
                        "currencies and market hours do not overlap directly, INR and USD paper "
                        "accounts are tracked separately on TRADEWISE."
                    ),
                    realistic_scenario=(
                        "An Indian learner watches NASDAQ close at 01:30 AM IST and checks how "
                        "US tech earnings affect sentiment before NSE opens at 09:15 AM IST, "
                        "keeping separate INR and USD watchlists so rupee and dollar figures are "
                        "never confused."
                    ),
                    visual_guide={
                        "type": "comparison",
                        "title": "India vs. US Major Exchanges",
                        "items": [
                            {"label": "NSE & BSE (India)", "detail": "Currency: INR (₹) · Benchmarks: NIFTY 50, SENSEX · 09:15–15:30 IST"},
                            {"label": "NYSE & NASDAQ (US)", "detail": "Currency: USD ($) · Benchmarks: S&P 500, NASDAQ, Dow · 09:30–16:00 ET"},
                        ],
                    },
                    key_takeaways=[
                        "India's NSE (NIFTY 50) and BSE (SENSEX) settle in INR on IST hours.",
                        "US NYSE and NASDAQ (S&P 500, NASDAQ Composite, Dow Jones) settle in USD on ET hours.",
                        "Always keep INR and USD balances, fees, and performance metrics separate.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="Which pairing correctly matches exchange, benchmark index, and currency?",
                        options=[
                            {"key": "A", "label": "NSE · S&P 500 · INR"},
                            {"key": "B", "label": "BSE · SENSEX · INR"},
                            {"key": "C", "label": "NASDAQ · NIFTY 50 · USD"},
                        ],
                        correct_key="B",
                        explanation=(
                            "SENSEX is BSE's flagship 30-company benchmark denominated in INR."
                        ),
                    ),
                ),
                LessonSeed(
                    slug="stocks-shares-and-ownership",
                    title="Stocks, Shares and Ownership",
                    estimated_minutes=7,
                    introduction=(
                        "People use 'stock' and 'share' interchangeably, yet understanding what "
                        "equity ownership actually entitles you to—and what risks it carries—is "
                        "essential for realistic expectations."
                    ),
                    definition=(
                        "A stock represents equity ownership in a corporation, divided into equal "
                        "units called shares. Each share gives its holder a proportional claim on "
                        "the company's net assets and future distributed earnings."
                    ),
                    explanation=(
                        "When you own common shares, you become a part-owner (shareholder) with "
                        "limited liability: you cannot lose more than the amount invested in "
                        "cash-equity shares. Returns come from two sources: capital appreciation "
                        "(selling shares above your average cost) and dividends (periodic cash "
                        "distributions if the board declares them). However, shareholders sit "
                        "last in line behind bondholders and creditors if a company faces "
                        "insolvency—making diversification and research critical."
                    ),
                    practical_example=(
                        "If a company has 10,000,000 shares outstanding trading at $50.00 each, "
                        "its market capitalization is $500,000,000. Buying 100 shares costs "
                        "$5,000.00 (excluding fees) and represents 0.001% ownership."
                    ),
                    realistic_scenario=(
                        "A beginner thinks a ₹100 stock is 'cheaper' than a ₹4,000 stock like TCS. "
                        "By multiplying share price by total shares outstanding (market cap), "
                        "they discover share price alone says nothing about company valuation."
                    ),
                    key_takeaways=[
                        "Shares represent fractional ownership with limited downside in cash equities.",
                        "Share price alone does not indicate value—market capitalization and earnings matter.",
                        "Equity holders earn returns via price appreciation and optional dividends, not fixed guarantees.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="Why can a ₹200 stock actually be larger in company valuation than a ₹3,000 stock?",
                        options=[
                            {"key": "A", "label": "Because valuation depends on share price multiplied by total shares outstanding (market cap)"},
                            {"key": "B", "label": "Because lower-priced stocks always have higher profits"},
                            {"key": "C", "label": "Because exchanges assign arbitrary company sizes"},
                        ],
                        correct_key="A",
                        explanation=(
                            "Market capitalization equals share price times shares outstanding; "
                            "a lower share price with far more shares can represent a much larger business."
                        ),
                    ),
                ),
                LessonSeed(
                    slug="market-participants",
                    title="Market Participants",
                    estimated_minutes=6,
                    introduction=(
                        "Who is on the other side of your trade? Recognizing the different groups "
                        "active in Indian and US markets explains liquidity, volume spikes, and "
                        "why retail traders need discipline."
                    ),
                    definition=(
                        "Market participants are the individuals and institutions that supply "
                        "orders, liquidity, and capital to financial markets, including retail "
                        "investors, institutional funds, market makers, and proprietary desks."
                    ),
                    explanation=(
                        "Retail participants trade personal capital in relatively small sizes. "
                        "Domestic Institutional Investors (DIIs like Indian mutual funds and "
                        "insurers) and Foreign Institutional Investors (FIIs / FPIs) deploy large "
                        "capital pools over days or weeks, often driving major trends. Market "
                        "makers continuously quote both buy and sell prices to earn the bid-ask "
                        "spread while keeping trading smooth. Arbitrageurs and quantitative firms "
                        "close tiny price discrepancies across exchanges like NSE and BSE."
                    ),
                    practical_example=(
                        "When mutual funds rebalance quarterly holdings in large-cap US stocks "
                        "like Microsoft or Indian banks like ICICI Bank, daily trading volume "
                        "often doubles near the market close."
                    ),
                    realistic_scenario=(
                        "A retail learner sees heavy volume at 15:15 IST and assumes 'insiders' "
                        "are panicking, then learns institutional closing-auction rebalancing "
                        "regularly generates end-of-day volume bursts."
                    ),
                    key_takeaways=[
                        "Institutional investors drive large-scale trends; market makers provide liquidity.",
                        "Retail traders hold one key advantage: flexibility and zero mandate to stay fully invested.",
                        "Understanding participant motives helps interpret volume without jumping to conclusions.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="What is the primary role of a market maker on an exchange?",
                        options=[
                            {"key": "A", "label": "Guarantee profits for retail traders"},
                            {"key": "B", "label": "Continuously quote buy and sell prices to provide liquidity"},
                            {"key": "C", "label": "Set company dividend policies"},
                        ],
                        correct_key="B",
                        explanation=(
                            "Market makers post simultaneous bids and asks so buyers and sellers "
                            "can transact smoothly without long waits."
                        ),
                    ),
                ),
                LessonSeed(
                    slug="bull-and-bear-markets",
                    title="Bull and Bear Markets",
                    estimated_minutes=6,
                    introduction=(
                        "Financial markets move in multi-month and multi-year regimes. Knowing "
                        "the difference between bull markets, bear markets, and routine "
                        "corrections helps keep emotions steady."
                    ),
                    definition=(
                        "A bull market is a sustained period of broadly rising prices and "
                        "optimistic sentiment (often 20%+ above a prior low), while a bear "
                        "market is a sustained decline of 20% or more from a recent peak."
                    ),
                    explanation=(
                        "Between extremes, markets also experience 5–10% pullbacks, 10–20% "
                        "corrections, and sideways consolidations. Bull markets typically form "
                        "a sequence of higher highs and higher lows supported by expanding "
                        "earnings or accommodative liquidity. Bear markets feature lower highs, "
                        "lower lows, elevated volatility, and sharp counter-trend 'relief rallies' "
                        "that can trap impatient buyers. No regime lasts forever, and turning "
                        "points are only confirmed in hindsight."
                    ),
                    practical_example=(
                        "If NIFTY 50 rises from 20,000 to 25,000 (+25%), it is in a bull phase; "
                        "a subsequent 8% dip to 23,000 is a normal pullback, whereas a sustained "
                        "drop below 20,000 (-20%) meets the conventional bear-market threshold."
                    ),
                    realistic_scenario=(
                        "During a choppy sideways quarter on the S&P 500, a learner notices trend "
                        "strategies struggle and adjusts expectations instead of forcing trades."
                    ),
                    key_takeaways=[
                        "Bull markets (+20%+) and bear markets (-20%+) describe broad regimes, not single days.",
                        "Pullbacks (5–10%) and corrections (10–20%) occur regularly even inside healthy uptrends.",
                        "Regime awareness helps align risk sizing and patience with market conditions.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="A broad market index drops 12% from its recent high. How is this conventionally classified?",
                        options=[
                            {"key": "A", "label": "A correction (10% to 20% decline)"},
                            {"key": "B", "label": "A bear market (20%+ decline)"},
                            {"key": "C", "label": "A guaranteed reversal"},
                        ],
                        correct_key="A",
                        explanation=(
                            "Declines between 10% and 20% from a peak are conventionally termed "
                            "corrections; 20% or more defines a bear market."
                        ),
                    ),
                ),
            ],
            questions=[
                QuestionSeed(
                    assessment_type="MODULE_QUIZ",
                    question_type="MULTIPLE_CHOICE",
                    prompt="Which regulatory pair oversees stock exchanges in India and the United States respectively?",
                    options=[
                        {"key": "A", "label": "SEBI (India) and SEC (United States)"},
                        {"key": "B", "label": "RBI (India) and NYSE (United States)"},
                        {"key": "C", "label": "NSE (India) and NASDAQ (United States)"},
                    ],
                    correct_key="A",
                    explanation="SEBI regulates Indian securities markets and the SEC regulates US securities markets.",
                ),
                QuestionSeed(
                    assessment_type="MODULE_QUIZ",
                    question_type="SCENARIO",
                    scenario_context=(
                        "Vikram sees Stock X trading at ₹150 and Stock Y trading at ₹3,000. He "
                        "assumes Stock X must be a much smaller, cheaper business."
                    ),
                    prompt="What key concept is Vikram overlooking?",
                    options=[
                        {"key": "A", "label": "Market capitalization depends on both share price and total shares outstanding"},
                        {"key": "B", "label": "Lower share prices always yield higher dividends"},
                        {"key": "C", "label": "Stock Y can only be traded on BSE"},
                    ],
                    correct_key="A",
                    explanation="Share price alone cannot compare company sizes without knowing shares outstanding.",
                ),
                QuestionSeed(
                    assessment_type="MODULE_QUIZ",
                    question_type="MULTIPLE_CHOICE",
                    prompt="Which benchmark indices correspond to the United States market?",
                    options=[
                        {"key": "A", "label": "NIFTY 50 and SENSEX"},
                        {"key": "B", "label": "S&P 500, NASDAQ Composite, and Dow Jones Industrial Average"},
                        {"key": "C", "label": "NIFTY Bank and S&P 500"},
                    ],
                    correct_key="B",
                    explanation="S&P 500, NASDAQ Composite, and Dow Jones are major US equity benchmarks denominated in USD.",
                ),
                QuestionSeed(
                    assessment_type="FINAL_ASSESSMENT",
                    question_type="SCENARIO",
                    scenario_context=(
                        "Meera submits a buy limit order at $225.00 on NASDAQ at 10:01:02 ET. "
                        "Another participant submits a buy limit at $225.00 at 10:01:10 ET, and a "
                        "third submits a buy limit at $225.20 at 10:01:12 ET."
                    ),
                    prompt="Under standard Price-Time Priority, in what order will these bids be matched?",
                    options=[
                        {"key": "A", "label": "$225.20 first, then Meera's $225.00, then the 10:01:10 $225.00"},
                        {"key": "B", "label": "Meera's $225.00 first, then $225.20, then 10:01:10"},
                        {"key": "C", "label": "All three fill simultaneously at $225.00"},
                    ],
                    correct_key="A",
                    explanation="Higher buy price ($225.20) always takes priority first; ties at $225.00 are broken by earlier timestamp.",
                ),
                QuestionSeed(
                    assessment_type="FINAL_ASSESSMENT",
                    question_type="MULTIPLE_CHOICE",
                    prompt="Why does TRADEWISE keep Indian (INR) and US (USD) paper trading accounts strictly separated?",
                    options=[
                        {"key": "A", "label": "Because exchanges, currencies, settlement rules, and trading hours are distinct"},
                        {"key": "B", "label": "Because US stocks cannot have decimal prices"},
                        {"key": "C", "label": "Because INR accounts cannot hold equities"},
                    ],
                    correct_key="A",
                    explanation="Separating INR and USD prevents silent currency distortion and accurately reflects multi-market portfolio accounting.",
                ),
                QuestionSeed(
                    assessment_type="FINAL_ASSESSMENT",
                    question_type="SCENARIO",
                    scenario_context=(
                        "An equity index falls 24% over seven months from its peak with repeated "
                        "lower highs and elevated volatility."
                    ),
                    prompt="How should a disciplined learner classify this market regime?",
                    options=[
                        {"key": "A", "label": "A bear market regime requiring heightened risk awareness"},
                        {"key": "B", "label": "A minor 1-day pullback"},
                        {"key": "C", "label": "A risk-free buying guarantee"},
                    ],
                    correct_key="A",
                    explanation="A 20%+ sustained decline from peak defines a bear market; no market drop guarantees an immediate rebound.",
                ),
            ],
        ),
        ModuleSeed(
            slug="beginner-orders-and-mechanics",
            title="Investing vs. Trading, Order Types & Spreads",
            description=(
                "Distinguish long-term investing from active trading, master Market vs. Limit "
                "orders, and see how bid-ask spreads and slippage affect real execution costs."
            ),
            market_scope="GLOBAL",
            pass_percentage=70,
            lessons=[
                LessonSeed(
                    slug="investing-versus-trading",
                    title="Investing Versus Trading",
                    estimated_minutes=7,
                    introduction=(
                        "Many beginners blur long-term investing and short-term trading—buying a "
                        "stock for a quick trade, then calling it a 'long-term investment' after "
                        "it drops. Defining your timeframe beforehand prevents that trap."
                    ),
                    definition=(
                        "Investing focuses on building wealth over years through business "
                        "fundamentals and compounding, whereas trading focuses on capturing "
                        "shorter-term price movements using defined entries, exits, and risk rules."
                    ),
                    explanation=(
                        "Investors emphasize business quality, revenue growth, balance-sheet "
                        "strength, valuation, and patience across market cycles. Traders focus "
                        "heavily on price structure, liquidity, volatility, execution costs, and "
                        "strict downside limits. Neither approach is inherently 'better'—both "
                        "require matching position size and expectations to your time horizon, "
                        "tax rules, and emotional tolerance."
                    ),
                    practical_example=(
                        "An investor may hold HDFC Bank or Microsoft for 5–10 years across "
                        "multiple quarterly reports, while a swing trader might hold a position "
                        "for 5–15 sessions with a predefined exit plan."
                    ),
                    realistic_scenario=(
                        "Arjun buys a stock expecting a 1-week swing move, forgets to set an exit "
                        "plan, and holds it down 25% without researching fundamentals. Separating "
                        "his investing watchlist from his paper-trading practice solves the confusion."
                    ),
                    key_takeaways=[
                        "Decide whether a position is an investment or a trade BEFORE entering.",
                        "Shorter timeframes amplify transaction costs (brokerage, spread, slippage).",
                        "Paper trading lets you practice trade discipline safely without risking real capital.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="What is a common mistake when learners mix investing and trading?",
                        options=[
                            {"key": "A", "label": "Entering a short-term trade without an exit plan and turning it into an unplanned hold after a loss"},
                            {"key": "B", "label": "Tracking their portfolio in separate INR and USD accounts"},
                            {"key": "C", "label": "Checking brokerage fees before submitting an order"},
                        ],
                        correct_key="A",
                        explanation="Changing your time horizon only after a loss hides risk instead of managing it.",
                    ),
                ),
                LessonSeed(
                    slug="market-orders-and-limit-orders",
                    title="Market Orders and Limit Orders",
                    estimated_minutes=9,
                    introduction=(
                        "Choosing between a Market order and a Limit order is a direct trade-off "
                        "between execution speed and price control. You will use both directly "
                        "inside TRADEWISE's Paper Trading simulator."
                    ),
                    definition=(
                        "A Market order requests immediate execution at the best available "
                        "current price, while a Limit order specifies the maximum price you will "
                        "pay to buy or the minimum price you will accept to sell."
                    ),
                    explanation=(
                        "Market orders prioritize certainty of execution over exact price: in "
                        "fast-moving or thinly traded stocks, the actual fill can differ from the "
                        "last quoted price—a cost called slippage. Limit orders guarantee price "
                        "protection (a Buy Limit never fills above your limit; a Sell Limit never "
                        "fills below your limit), but they carry non-execution risk if the market "
                        "never reaches your price. In TRADEWISE Paper Trading, Market orders "
                        "include configurable simulated slippage, while Limit orders reserve cash "
                        "or shares as PENDING until the reference price satisfies your limit."
                    ),
                    practical_example=(
                        "If Reliance's sample close is ₹1,277.10: a Market Buy fills immediately "
                        "at ₹1,277.10 plus simulated slippage (e.g. ₹1,277.75). A Buy Limit at "
                        "₹1,250.00 remains PENDING and will only fill if the reference price drops "
                        "to ₹1,250.00 or lower."
                    ),
                    realistic_scenario=(
                        "Neha wants to buy 10 shares of NVIDIA ($130 reference) but refuses to "
                        "pay above $126. She places a Buy Limit at $126.00 in her USD paper "
                        "account, locking $1,260.00 in reserved virtual cash while preserving "
                        "strict price discipline."
                    ),
                    visual_guide={
                        "type": "comparison",
                        "title": "Market Order vs. Limit Order Trade-Off",
                        "items": [
                            {"label": "Market Order", "detail": "Immediate fill priority · Subject to spread & slippage"},
                            {"label": "Buy Limit", "detail": "Fills ONLY at <= Limit Price · May stay PENDING"},
                            {"label": "Sell Limit", "detail": "Fills ONLY at >= Limit Price · May stay PENDING"},
                        ],
                    },
                    key_takeaways=[
                        "Market orders guarantee speed (when liquid) but not exact fill price.",
                        "Limit orders strictly cap buy price or floor sell price, but may not fill.",
                        "Always review estimated fees, slippage, and reserved funds before confirming.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="You place a Buy Limit order for 5 shares at $200.00 while the reference price is $208.00. What should happen?",
                        options=[
                            {"key": "A", "label": "It fills immediately at $208.00"},
                            {"key": "B", "label": "It remains PENDING because $208.00 violates the $200.00 maximum limit price"},
                            {"key": "C", "label": "It converts automatically into a short sale"},
                        ],
                        correct_key="B",
                        explanation="A Buy Limit order must never execute above its limit price; it waits as PENDING until price <= $200.00.",
                    ),
                ),
                LessonSeed(
                    slug="bid-ask-and-spread",
                    title="Bid, Ask and Spread",
                    estimated_minutes=7,
                    introduction=(
                        "There is rarely just one price in a live market—there is a buying price "
                        "and a selling price. That tiny gap is an invisible cost every trader pays."
                    ),
                    definition=(
                        "The Bid is the highest price buyers currently offer to pay; the Ask "
                        "(or Offer) is the lowest price sellers accept; the Spread is Ask minus Bid."
                    ),
                    explanation=(
                        "If you immediately buy with a Market order (crossing to the Ask) and "
                        "immediately sell with a Market order (crossing to the Bid), you lose the "
                        "spread plus brokerage fees. Highly liquid large-cap stocks like Reliance "
                        "or Apple generally have very tight spreads (1–2 ticks), whereas thinly "
                        "traded small-cap stocks can have wide spreads of 0.5% to 2%+. Wide "
                        "spreads increase slippage and make frequent Market orders expensive."
                    ),
                    practical_example=(
                        "Suppose a stock has a Bid of ₹500.00 and an Ask of ₹500.50. The spread "
                        "is ₹0.50 (0.10%). Buying 100 shares at the Ask and immediately selling "
                        "at the Bid costs ₹50.00 before brokerage."
                    ),
                    realistic_scenario=(
                        "A trader practices on illiquid stocks using Market orders and wonders "
                        "why every fill starts in the red. Switching to liquid equities and Limit "
                        "orders dramatically reduces execution drag."
                    ),
                    key_takeaways=[
                        "Market buyers pay the Ask; market sellers receive the Bid.",
                        "Tight spreads signal strong liquidity; wide spreads increase trading friction.",
                        "Factor spread, slippage, and brokerage into every trade plan.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="A stock is quoted at Bid $99.90 / Ask $100.10. What is the bid-ask spread?",
                        options=[
                            {"key": "A", "label": "$0.10"},
                            {"key": "B", "label": "$0.20"},
                            {"key": "C", "label": "$100.00"},
                        ],
                        correct_key="B",
                        explanation="Spread = Ask ($100.10) minus Bid ($99.90) = $0.20.",
                    ),
                ),
            ],
            questions=[
                QuestionSeed(
                    assessment_type="MODULE_QUIZ",
                    question_type="MULTIPLE_CHOICE",
                    prompt="Which order type protects you from paying more than your chosen price?",
                    options=[
                        {"key": "A", "label": "Buy Limit order"},
                        {"key": "B", "label": "Buy Market order"},
                        {"key": "C", "label": "Unconstrained order"},
                    ],
                    correct_key="A",
                    explanation="A Buy Limit order sets an upper price ceiling that execution cannot exceed.",
                ),
                QuestionSeed(
                    assessment_type="MODULE_QUIZ",
                    question_type="SCENARIO",
                    scenario_context=(
                        "Siddharth holds 10 shares of TCS (reference ₹4,020). He wants to sell "
                        "only if price reaches ₹4,150 or higher."
                    ),
                    prompt="Which order should he choose?",
                    options=[
                        {"key": "A", "label": "Sell Limit at ₹4,150"},
                        {"key": "B", "label": "Sell Market immediately"},
                        {"key": "C", "label": "Buy Limit at ₹4,150"},
                    ],
                    correct_key="A",
                    explanation="A Sell Limit at ₹4,150 waits as PENDING and fills only at ₹4,150 or better.",
                ),
                QuestionSeed(
                    assessment_type="FINAL_ASSESSMENT",
                    question_type="SCENARIO",
                    scenario_context=(
                        "A thinly traded stock shows Bid ₹248.00 and Ask ₹252.00. A trader submits "
                        "a Market Buy order for 100 shares."
                    ),
                    prompt="What hidden execution cost does this wide spread create?",
                    options=[
                        {"key": "A", "label": "₹4.00 per share (₹400 total) spread friction before brokerage"},
                        {"key": "B", "label": "Zero cost because spreads only apply to US stocks"},
                        {"key": "C", "label": "Guaranteed profit of ₹400"},
                    ],
                    correct_key="A",
                    explanation="Crossing a ₹4.00 spread immediately puts a round-trip trade ₹4.00/share behind before fees.",
                ),
                QuestionSeed(
                    assessment_type="FINAL_ASSESSMENT",
                    question_type="MULTIPLE_CHOICE",
                    prompt="What does slippage represent during a simulated or real Market order?",
                    options=[
                        {"key": "A", "label": "The difference between expected reference price and actual execution price"},
                        {"key": "B", "label": "Annual company dividend yield"},
                        {"key": "C", "label": "Exchange holiday closures"},
                    ],
                    correct_key="A",
                    explanation="Slippage captures adverse fill variance between reference quote and executed fill price.",
                ),
            ],
        ),
        ModuleSeed(
            slug="beginner-charts-and-risk",
            title="Candlesticks, OHLCV Data & Basic Risk Management",
            description=(
                "Learn to decode candlestick anatomy, bullish/bearish bars, OHLCV volume data "
                "using live interactive sample charts, and foundational capital-protection habits."
            ),
            market_scope="GLOBAL",
            pass_percentage=70,
            lessons=[
                LessonSeed(
                    slug="candlestick-basics",
                    title="Candlestick Basics",
                    estimated_minutes=10,
                    introduction=(
                        "Candlestick charts compress an entire trading session's battle between "
                        "buyers and sellers into a single visual shape. Explore the interactive "
                        "historical sample chart below as you learn each part of a candle."
                    ),
                    definition=(
                        "A candlestick displays four prices for a time interval—Open, High, Low, "
                        "and Close—using a rectangular 'real body' between Open and Close and "
                        "thin vertical 'wicks' (shadows) extending to the High and Low."
                    ),
                    explanation=(
                        "When Close > Open, the candle is bullish (typically green), showing "
                        "buyers pushed price higher by the end of the session. When Close < Open, "
                        "the candle is bearish (typically red), showing sellers closed price "
                        "below the open. Long upper wicks indicate buyers pushed higher during "
                        "the session before sellers pulled price back down; long lower wicks "
                        "indicate sellers drove price down before buyers stepped in. A single "
                        "candle never guarantees what happens next—context and trend matter."
                    ),
                    practical_example=(
                        "On a daily Reliance chart: Open ₹1,268.60, High ₹1,281.40, Low ₹1,268.40, "
                        "Close ₹1,277.10 produces a green bullish body of ₹8.50 with a ₹4.30 "
                        "upper wick and a tiny ₹0.20 lower wick."
                    ),
                    realistic_scenario=(
                        "Hover over consecutive green and red candles on the historical sample "
                        "chart below and read the OHLC summary bar to practice identifying strong "
                        "bodies versus indecisive long-wicked candles."
                    ),
                    visual_guide={
                        "type": "candlestick_anatomy",
                        "title": "Anatomy of Bullish vs. Bearish Candles",
                        "items": [
                            {"label": "Upper Wick", "detail": "Highest traded price (High) above top of body"},
                            {"label": "Bullish Body (Green)", "detail": "Close is ABOVE Open — buyers won the session"},
                            {"label": "Bearish Body (Red)", "detail": "Close is BELOW Open — sellers won the session"},
                            {"label": "Lower Wick", "detail": "Lowest traded price (Low) below bottom of body"},
                        ],
                    },
                    chart_config={
                        "symbol": "RELIANCE",
                        "market": "IN",
                        "indicators": [],
                        "focus_caption": (
                            "Interactive Lab (Historical Sample Data): Switch between Candles and "
                            "Line mode, hover across bars, and observe how Open, High, Low, and "
                            "Close form each bullish or bearish candlestick."
                        ),
                    },
                    key_takeaways=[
                        "Green/bullish candles close above open; red/bearish candles close below open.",
                        "Wicks reveal intra-period price rejection that a simple line chart hides.",
                        "Individual candles provide context, never stand-alone buy or sell guarantees.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="A daily candle opens at $220, reaches a high of $226, dips to $218, and closes at $219. Is it bullish or bearish?",
                        options=[
                            {"key": "A", "label": "Bullish, because it reached $226"},
                            {"key": "B", "label": "Bearish, because Close ($219) is below Open ($220)"},
                            {"key": "C", "label": "Neutral, because High > Low"},
                        ],
                        correct_key="B",
                        explanation="Candle polarity is determined by Close relative to Open: $219 < $220 is bearish with a long upper wick.",
                    ),
                ),
                LessonSeed(
                    slug="ohlc-prices-and-volume",
                    title="OHLC Prices and Volume",
                    estimated_minutes=8,
                    introduction=(
                        "Price tells you where trades happened; Volume tells you how much "
                        "participation backed that move. Together, OHLCV forms the standard "
                        "foundation of market analysis."
                    ),
                    definition=(
                        "OHLCV stands for Open, High, Low, Close, and Volume—the five core "
                        "measurements recorded for every chart interval (1D, 1W, 1M)."
                    ),
                    explanation=(
                        "Every valid candle obeys strict mathematical bounds: Low <= Open <= High "
                        "and Low <= Close <= High, with Volume >= 0. Volume counts total shares "
                        "traded during that interval. Price moves accompanied by above-average "
                        "volume reflect broader participation, whereas big moves on unusually thin "
                        "volume may lack conviction. Switching from 1D to 1W aggregates five daily "
                        "candles into one weekly OHLCV bar (first open, max high, min low, last "
                        "close, summed volume)."
                    ),
                    practical_example=(
                        "Inspect Apple's (AAPL) historical sample chart below with the Volume "
                        "histogram enabled, then switch Interval from 1D to 1W to observe how "
                        "daily bars roll up into weekly OHLCV totals."
                    ),
                    realistic_scenario=(
                        "A stock ticks up 2% on half its usual daily volume. Rather than assuming "
                        "broad institutional buying, a disciplined learner notes the light volume "
                        "and waits for clearer confirmation."
                    ),
                    chart_config={
                        "symbol": "AAPL",
                        "market": "US",
                        "indicators": [],
                        "focus_caption": (
                            "Interactive Lab (Historical Sample Data): Toggle the Volume bar and "
                            "compare 1D vs. 1W intervals to see how OHLCV aggregates across timeframes."
                        ),
                    },
                    key_takeaways=[
                        "OHLCV captures Open, High, Low, Close, and share Volume per interval.",
                        "Volume adds participation context to price moves.",
                        "Higher intervals (1W, 1M) aggregate underlying daily OHLCV bars deterministically.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="When aggregating five daily candles into a single weekly (1W) candle, how is the weekly High determined?",
                        options=[
                            {"key": "A", "label": "The average of the five daily highs"},
                            {"key": "B", "label": "The maximum High reached across all five daily bars"},
                            {"key": "C", "label": "Friday's closing price"},
                        ],
                        correct_key="B",
                        explanation="Weekly OHLCV takes Monday's Open, the highest High, the lowest Low, Friday's Close, and the sum of daily volumes.",
                    ),
                ),
                LessonSeed(
                    slug="basic-risk-management",
                    title="Basic Risk Management",
                    estimated_minutes=9,
                    introduction=(
                        "Beginners obsess over finding winning stocks; experienced participants "
                        "obsess over surviving losing ones. Risk management keeps a single bad "
                        "trade from wiping out months of learning."
                    ),
                    definition=(
                        "Risk management is the systematic process of limiting potential capital "
                        "loss per trade and across a portfolio using position sizing, "
                        "diversification, and predefined exit levels."
                    ),
                    explanation=(
                        "Losses hurt asymmetrically: a 50% drawdown requires a +100% gain just to "
                        "return to break-even! Many disciplined traders cap maximum risk per "
                        "single trade at 1%–2% of total account capital and avoid putting their "
                        "entire balance into one stock or sector. Risk management does not "
                        "eliminate losses—losses are a normal statistical part of markets—but it "
                        "keeps them small and survivable."
                    ),
                    practical_example=(
                        "With a ₹5,00,000 virtual India paper account, capping single-trade "
                        "downside risk at 1% means limiting potential loss on any one idea to "
                        "₹5,000, not buying ₹5,00,000 of a single volatile stock."
                    ),
                    realistic_scenario=(
                        "Two paper traders both experience four losing trades in a row. Trader A "
                        "risks 15% per trade and loses half the account; Trader B risks 1% per "
                        "trade, stays down only ~4%, and remains calm enough to keep learning."
                    ),
                    visual_guide={
                        "type": "cards",
                        "title": "The Asymmetry of Drawdowns",
                        "items": [
                            {"label": "-10% Loss", "detail": "Needs +11.1% gain to recover"},
                            {"label": "-25% Loss", "detail": "Needs +33.3% gain to recover"},
                            {"label": "-50% Loss", "detail": "Needs +100.0% gain to recover"},
                        ],
                    },
                    key_takeaways=[
                        "Large losses require disproportionately larger gains to recover.",
                        "Limiting per-trade risk (e.g., 1%–2%) protects both capital and emotional stability.",
                        "Never allocate 100% of an account to a single position without understanding concentration risk.",
                    ],
                    knowledge_check=KnowledgeCheckSeed(
                        prompt="If a portfolio drops by 50%, what percentage gain is required on the remaining balance to break even?",
                        options=[
                            {"key": "A", "label": "50%"},
                            {"key": "B", "label": "75%"},
                            {"key": "C", "label": "100%"},
                        ],
                        correct_key="C",
                        explanation="Dropping from 100 to 50 is -50%; climbing from 50 back to 100 requires +50 on 50, which is +100%.",
                    ),
                ),
            ],
            questions=[
                QuestionSeed(
                    assessment_type="MODULE_QUIZ",
                    question_type="MULTIPLE_CHOICE",
                    prompt="Which four prices define a single candlestick?",
                    options=[
                        {"key": "A", "label": "Open, High, Low, Close"},
                        {"key": "B", "label": "Bid, Ask, Spread, Fee"},
                        {"key": "C", "label": "SMA, EMA, RSI, MACD"},
                    ],
                    correct_key="A",
                    explanation="Candlesticks plot Open, High, Low, and Close (OHLC) for each bar interval.",
                ),
                QuestionSeed(
                    assessment_type="MODULE_QUIZ",
                    question_type="SCENARIO",
                    scenario_context=(
                        "A stock opens at ₹1,000, plunges to ₹940 intraday, and recovers to close "
                        "at ₹995."
                    ),
                    prompt="What visual feature stands out on this daily candlestick?",
                    options=[
                        {"key": "A", "label": "A small bearish body with a very long lower wick"},
                        {"key": "B", "label": "A massive green body with no wicks"},
                        {"key": "C", "label": "Invalid OHLC data"},
                    ],
                    correct_key="A",
                    explanation="Close (₹995) is slightly below Open (₹1,000), while the ₹940 low leaves a long ₹55 lower wick.",
                ),
                QuestionSeed(
                    assessment_type="FINAL_ASSESSMENT",
                    question_type="SCENARIO",
                    scenario_context=(
                        "Priya starts a $50,000 USD paper account and decides to risk at most "
                        "1% of capital on any single trade idea."
                    ),
                    prompt="What is her maximum planned dollar loss per trade?",
                    options=[
                        {"key": "A", "label": "$500"},
                        {"key": "B", "label": "$5,000"},
                        {"key": "C", "label": "$50"},
                    ],
                    correct_key="A",
                    explanation="1% of $50,000 is $500 maximum planned risk per trade.",
                ),
                QuestionSeed(
                    assessment_type="FINAL_ASSESSMENT",
                    question_type="MULTIPLE_CHOICE",
                    prompt="Why should OHLC price action be evaluated alongside Volume?",
                    options=[
                        {"key": "A", "label": "Volume shows the level of market participation supporting a price move"},
                        {"key": "B", "label": "Volume predicts tomorrow's exact closing price"},
                        {"key": "C", "label": "Volume eliminates brokerage charges"},
                    ],
                    correct_key="A",
                    explanation="Volume measures share turnover, adding context on whether broad participation backed a move.",
                ),
            ],
        ),
    ],
)
