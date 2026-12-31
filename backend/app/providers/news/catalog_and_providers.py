from __future__ import annotations

import hashlib
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

import httpx

SAMPLE_NEWS_AS_OF = datetime(2025, 12, 19, 10, 30, tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class RawNewsRecord:
    provider_key: str
    external_id: str
    headline: str
    summary: str | None
    publisher: str
    source_url: str
    published_at: datetime
    market: str
    category: str
    is_official_filing: bool
    is_sample: bool
    redistribution_scope: str
    provenance_source: str
    related_symbols: tuple[str, ...]
    relevance_note: str | None = None


@dataclass(frozen=True, slots=True)
class RawCorporateEvent:
    symbol: str
    exchange: str
    market: str
    event_type: str
    event_date: date
    title: str
    details: str | None
    source: str
    source_url: str | None
    is_sample: bool


@dataclass(frozen=True, slots=True)
class RawMacroEvent:
    region: str
    event_name: str
    category: str
    scheduled_at: datetime
    importance: str
    previous_value: str | None
    consensus_value: str | None
    actual_value: str | None
    source: str
    source_url: str | None
    is_sample: bool


SAMPLE_NEWS_RECORDS: tuple[RawNewsRecord, ...] = (
    RawNewsRecord(
        provider_key="sample_news",
        external_id="sample-in-rel-001",
        headline=(
            "Reliance Industries outlines renewable energy & retail capex schedule "
            "in exchange filing"
        ),
        summary=(
            "Historical educational demonstration record summarizing how integrated energy and "
            "telecom conglomerates disclose quarterly capital allocation updates via NSE/BSE "
            "filings."
        ),
        publisher="TRADEWISE Sample Exchange Archive (NSE/BSE Demo)",
        source_url="https://www.nseindia.com",
        published_at=datetime(2025, 12, 19, 9, 15, tzinfo=UTC),
        market="IN",
        category="EXCHANGE_FILING",
        is_official_filing=True,
        is_sample=True,
        redistribution_scope="SAMPLE_ONLY",
        provenance_source="tradewise_sample_news_v1",
        related_symbols=("RELIANCE",),
        relevance_note="Capital expenditure updates directly influence Free Cash Flow and ROCE.",
    ),
    RawNewsRecord(
        provider_key="sample_news",
        external_id="sample-in-tcs-002",
        headline="Indian IT services leaders highlight North America BFSI deal pipeline stability",
        summary=(
            "Educational sector brief illustrating how US enterprise technology spending and "
            "USD/INR currency movements affect Indian IT exporters such as TCS and Infosys."
        ),
        publisher="TRADEWISE Sample Market Wire (Demo)",
        source_url="https://www.nseindia.com",
        published_at=datetime(2025, 12, 18, 14, 20, tzinfo=UTC),
        market="IN",
        category="SECTOR",
        is_official_filing=False,
        is_sample=True,
        redistribution_scope="SAMPLE_ONLY",
        provenance_source="tradewise_sample_news_v1",
        related_symbols=("TCS", "INFY"),
        relevance_note="Deal TCV and operating margin commentary are key IT sector drivers.",
    ),
    RawNewsRecord(
        provider_key="sample_news",
        external_id="sample-in-hdfc-003",
        headline="Private-sector Indian banks report steady deposit growth ahead of Q3 results",
        summary=(
            "Educational summary covering net interest margins (NIM), credit-deposit ratios, and "
            "asset quality metrics tracked across HDFCBANK, ICICIBANK, and SBIN."
        ),
        publisher="TRADEWISE Sample Banking Desk (Demo)",
        source_url="https://www.bseindia.com",
        published_at=datetime(2025, 12, 17, 11, 5, tzinfo=UTC),
        market="IN",
        category="EARNINGS",
        is_official_filing=False,
        is_sample=True,
        redistribution_scope="SAMPLE_ONLY",
        provenance_source="tradewise_sample_news_v1",
        related_symbols=("HDFCBANK", "ICICIBANK", "SBIN"),
        relevance_note="Deposit mobilization and NIM trends shape bank earnings visibility.",
    ),
    RawNewsRecord(
        provider_key="sample_news",
        external_id="sample-in-rbi-004",
        headline=(
            "RBI Monetary Policy Committee liquidity stance remains focal point "
            "for rate-sensitive sectors"
        ),
        summary=(
            "Educational macro brief explaining how repo rate guidance and CPI inflation prints "
            "influence Indian financials, infrastructure (LT), and NIFTY 50 valuation multiples."
        ),
        publisher="TRADEWISE Sample Macro Wire (Demo)",
        source_url="https://www.rbi.org.in",
        published_at=datetime(2025, 12, 16, 8, 30, tzinfo=UTC),
        market="IN",
        category="MACRO",
        is_official_filing=True,
        is_sample=True,
        redistribution_scope="SAMPLE_ONLY",
        provenance_source="tradewise_sample_news_v1",
        related_symbols=("HDFCBANK", "SBIN", "LT"),
        relevance_note="Policy rate expectations directly impact funding costs and credit growth.",
    ),
    RawNewsRecord(
        provider_key="sample_news",
        external_id="sample-us-aapl-005",
        headline="Apple Form 10-K/10-Q disclosure highlights Services gross margin contribution",
        summary=(
            "Educational US filing summary illustrating how high-margin recurring Services revenue "
            "stabilizes consolidated operating margins and free cash flow."
        ),
        publisher="TRADEWISE Sample SEC Filing Archive (Demo)",
        source_url="https://www.sec.gov/edgar/searchedgar/companysearch",
        published_at=datetime(2025, 12, 19, 13, 0, tzinfo=UTC),
        market="US",
        category="EXCHANGE_FILING",
        is_official_filing=True,
        is_sample=True,
        redistribution_scope="SAMPLE_ONLY",
        provenance_source="tradewise_sample_news_v1",
        related_symbols=("AAPL",),
        relevance_note="Services mix shift is a primary driver of gross margin stability.",
    ),
    RawNewsRecord(
        provider_key="sample_news",
        external_id="sample-us-nvda-006",
        headline=(
            "Data-center AI infrastructure demand keeps semiconductor & hyperscaler "
            "capex elevated"
        ),
        summary=(
            "Educational US technology sector note exploring cloud capital expenditure linkages "
            "across NVDA, MSFT, and AMZN."
        ),
        publisher="TRADEWISE Sample US Tech Wire (Demo)",
        source_url="https://www.nasdaq.com",
        published_at=datetime(2025, 12, 18, 16, 45, tzinfo=UTC),
        market="US",
        category="TOP_STORIES",
        is_official_filing=False,
        is_sample=True,
        redistribution_scope="SAMPLE_ONLY",
        provenance_source="tradewise_sample_news_v1",
        related_symbols=("NVDA", "MSFT", "AMZN"),
        relevance_note="Hyperscaler capex budgets drive semiconductor revenue visibility.",
    ),
    RawNewsRecord(
        provider_key="sample_news",
        external_id="sample-us-fomc-007",
        headline=(
            "Federal Reserve FOMC dot-plot and US CPI path guide Treasury yields "
            "and equity multiples"
        ),
        summary=(
            "Educational macro brief detailing how FOMC rate projections and inflation readings "
            "impact US growth equities and financial institutions (JPM, V)."
        ),
        publisher="TRADEWISE Sample US Macro Wire (Demo)",
        source_url="https://www.federalreserve.gov",
        published_at=datetime(2025, 12, 17, 19, 0, tzinfo=UTC),
        market="US",
        category="MACRO",
        is_official_filing=True,
        is_sample=True,
        redistribution_scope="SAMPLE_ONLY",
        provenance_source="tradewise_sample_news_v1",
        related_symbols=("JPM", "V", "MSFT"),
        relevance_note="Yield-curve shifts influence discount rates and bank net interest income.",
    ),
    RawNewsRecord(
        provider_key="sample_news",
        external_id="sample-global-008",
        headline=(
            "Global equity flows balance emerging-market growth against US large-cap "
            "earnings leadership"
        ),
        summary=(
            "Educational global cross-market overview comparing institutional allocation dynamics "
            "between Indian domestic demand and US technology earnings cycles."
        ),
        publisher="TRADEWISE Sample Global Wire (Demo)",
        source_url="https://www.imf.org",
        published_at=datetime(2025, 12, 15, 12, 0, tzinfo=UTC),
        market="GLOBAL",
        category="TOP_STORIES",
        is_official_filing=False,
        is_sample=True,
        redistribution_scope="SAMPLE_ONLY",
        provenance_source="tradewise_sample_news_v1",
        related_symbols=("RELIANCE", "AAPL", "MSFT"),
        relevance_note="Cross-border liquidity flows affect both INR and USD equity indices.",
    ),
)

SAMPLE_CORPORATE_EVENTS: tuple[RawCorporateEvent, ...] = (
    RawCorporateEvent(
        symbol="TCS",
        exchange="NSE",
        market="IN",
        event_type="EARNINGS",
        event_date=date(2026, 1, 12),
        title="Q3 FY2026 Quarterly Financial Results (Sample Calendar)",
        details="Illustrative scheduled quarterly earnings release and interim dividend review.",
        source="tradewise_sample_events_v1",
        source_url="https://www.nseindia.com",
        is_sample=True,
    ),
    RawCorporateEvent(
        symbol="INFY",
        exchange="NSE",
        market="IN",
        event_type="DIVIDEND",
        event_date=date(2026, 1, 22),
        title="Interim Dividend Ex-Date (Sample Calendar)",
        details=(
            "Educational demonstration corporate action record showing dividend ex-date tracking."
        ),
        source="tradewise_sample_events_v1",
        source_url="https://www.nseindia.com",
        is_sample=True,
    ),
    RawCorporateEvent(
        symbol="RELIANCE",
        exchange="NSE",
        market="IN",
        event_type="EARNINGS",
        event_date=date(2026, 1, 19),
        title="Q3 FY2026 Consolidated Results & Board Meeting (Sample Calendar)",
        details="Illustrative consolidated O2C, Retail, and Digital Services quarterly results.",
        source="tradewise_sample_events_v1",
        source_url="https://www.nseindia.com",
        is_sample=True,
    ),
    RawCorporateEvent(
        symbol="HDFCBANK",
        exchange="NSE",
        market="IN",
        event_type="EARNINGS",
        event_date=date(2026, 1, 20),
        title="Q3 FY2026 Earnings Release (Sample Calendar)",
        details="Illustrative net interest income, NIM, and GNPA disclosure schedule.",
        source="tradewise_sample_events_v1",
        source_url="https://www.bseindia.com",
        is_sample=True,
    ),
    RawCorporateEvent(
        symbol="AAPL",
        exchange="NASDAQ",
        market="US",
        event_type="EARNINGS",
        event_date=date(2026, 1, 29),
        title="Q1 FY2026 Earnings Conference Call (Sample Calendar)",
        details="Illustrative quarterly earnings announcement and Form 10-Q filing.",
        source="tradewise_sample_events_v1",
        source_url="https://www.sec.gov",
        is_sample=True,
    ),
    RawCorporateEvent(
        symbol="MSFT",
        exchange="NASDAQ",
        market="US",
        event_type="DIVIDEND",
        event_date=date(2026, 2, 18),
        title="Quarterly Cash Dividend Ex-Dividend Date (Sample Calendar)",
        details="Illustrative quarterly shareholder dividend distribution schedule.",
        source="tradewise_sample_events_v1",
        source_url="https://www.nasdaq.com",
        is_sample=True,
    ),
    RawCorporateEvent(
        symbol="NVDA",
        exchange="NASDAQ",
        market="US",
        event_type="EARNINGS",
        event_date=date(2026, 2, 25),
        title="Q4 FY2026 Earnings Release (Sample Calendar)",
        details="Illustrative quarterly data-center & gaming revenue report.",
        source="tradewise_sample_events_v1",
        source_url="https://www.sec.gov",
        is_sample=True,
    ),
    RawCorporateEvent(
        symbol="JPM",
        exchange="NYSE",
        market="US",
        event_type="EARNINGS",
        event_date=date(2026, 1, 14),
        title="Q4 Quarterly Earnings & Full-Year Review (Sample Calendar)",
        details="Illustrative US banking earnings release kicking off earnings season.",
        source="tradewise_sample_events_v1",
        source_url="https://www.sec.gov",
        is_sample=True,
    ),
)

SAMPLE_MACRO_EVENTS: tuple[RawMacroEvent, ...] = (
    RawMacroEvent(
        region="IN",
        event_name="RBI Monetary Policy Committee (MPC) Rate Decision",
        category="CENTRAL_BANK",
        scheduled_at=datetime(2026, 2, 6, 4, 30, tzinfo=UTC),
        importance="HIGH",
        previous_value="6.25%",
        consensus_value="6.00%",
        actual_value=None,
        source="tradewise_sample_macro_v1",
        source_url="https://www.rbi.org.in",
        is_sample=True,
    ),
    RawMacroEvent(
        region="IN",
        event_name="India Retail Inflation (CPI YoY)",
        category="INFLATION",
        scheduled_at=datetime(2026, 1, 12, 12, 0, tzinfo=UTC),
        importance="HIGH",
        previous_value="5.22%",
        consensus_value="5.05%",
        actual_value=None,
        source="tradewise_sample_macro_v1",
        source_url="https://www.mospi.gov.in",
        is_sample=True,
    ),
    RawMacroEvent(
        region="US",
        event_name="US Federal Reserve FOMC Interest Rate Decision",
        category="CENTRAL_BANK",
        scheduled_at=datetime(2026, 1, 28, 19, 0, tzinfo=UTC),
        importance="HIGH",
        previous_value="4.25%-4.50%",
        consensus_value="4.25%-4.50%",
        actual_value=None,
        source="tradewise_sample_macro_v1",
        source_url="https://www.federalreserve.gov",
        is_sample=True,
    ),
    RawMacroEvent(
        region="US",
        event_name="US Consumer Price Index (CPI YoY)",
        category="INFLATION",
        scheduled_at=datetime(2026, 1, 14, 13, 30, tzinfo=UTC),
        importance="HIGH",
        previous_value="2.7%",
        consensus_value="2.8%",
        actual_value=None,
        source="tradewise_sample_macro_v1",
        source_url="https://www.bls.gov",
        is_sample=True,
    ),
    RawMacroEvent(
        region="US",
        event_name="US Non-Farm Payrolls & Unemployment Rate",
        category="EMPLOYMENT",
        scheduled_at=datetime(2026, 1, 9, 13, 30, tzinfo=UTC),
        importance="HIGH",
        previous_value="227K / 4.2%",
        consensus_value="195K / 4.2%",
        actual_value=None,
        source="tradewise_sample_macro_v1",
        source_url="https://www.bls.gov",
        is_sample=True,
    ),
    RawMacroEvent(
        region="GLOBAL",
        event_name="IMF World Economic Outlook Update",
        category="GDP",
        scheduled_at=datetime(2026, 1, 20, 14, 0, tzinfo=UTC),
        importance="MEDIUM",
        previous_value="3.2% Global GDP",
        consensus_value="3.3% Global GDP",
        actual_value=None,
        source="tradewise_sample_macro_v1",
        source_url="https://www.imf.org",
        is_sample=True,
    ),
)


def parse_rss_xml_feed(
    xml_text: str,
    *,
    feed_url: str,
    market: str = "GLOBAL",
    publisher_fallback: str = "RSS Feed",
    known_symbols: set[str] | None = None,
) -> list[RawNewsRecord]:
    """Safely parse standard RSS 2.0 / Atom XML headlines & links without full-article scraping."""
    records: list[RawNewsRecord] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return records

    symbols_set = {s.upper() for s in (known_symbols or set())}
    parsed_host = urlparse(feed_url).netloc or publisher_fallback
    items = root.findall(".//item")
    if not items:
        # Atom fallback
        items = root.findall(".//{http://www.w3.org/2005/Atom}entry")

    for entry in items[:30]:
        title = (
            entry.findtext("title")
            or entry.findtext("{http://www.w3.org/2005/Atom}title")
            or ""
        ).strip()
        link = (entry.findtext("link") or "").strip()
        if not link:
            link_el = entry.find("{http://www.w3.org/2005/Atom}link")
            if link_el is not None:
                link = (link_el.attrib.get("href") or "").strip()
        if not title or not link or not link.startswith(("http://", "https://")):
            continue

        desc = (
            entry.findtext("description")
            or entry.findtext("{http://www.w3.org/2005/Atom}summary")
            or ""
        ).strip()
        summary = desc[:400] if desc else None

        raw_pub = (
            entry.findtext("pubDate")
            or entry.findtext("{http://www.w3.org/2005/Atom}updated")
            or ""
        ).strip()
        published_at = datetime.now(UTC)
        if raw_pub:
            try:
                dt = parsedate_to_datetime(raw_pub)
                published_at = dt.astimezone(UTC) if dt.tzinfo else dt.replace(tzinfo=UTC)
            except (ValueError, TypeError):
                try:
                    dt = datetime.fromisoformat(raw_pub.replace("Z", "+00:00"))
                    published_at = dt.astimezone(UTC) if dt.tzinfo else dt.replace(tzinfo=UTC)
                except ValueError:
                    pass

        guid = (
            entry.findtext("guid")
            or entry.findtext("{http://www.w3.org/2005/Atom}id")
            or link
        ).strip()
        ext_id = hashlib.sha256(guid.encode("utf-8")).hexdigest()[:40]

        upper_text = f" {title.upper()} "
        matched_syms = tuple(
            sorted(sym for sym in symbols_set if len(sym) >= 2 and f" {sym} " in upper_text)
        )
        cat = "TOP_STORIES"
        low = title.lower()
        if any(k in low for k in ("earnings", "q1", "q2", "q3", "q4", "results", "profit")):
            cat = "EARNINGS"
        elif any(k in low for k in ("rbi", "fed", "fomc", "cpi", "inflation", "gdp", "rate")):
            cat = "MACRO"
        elif any(k in low for k in ("dividend", "split", "bonus", "buyback")):
            cat = "CORPORATE_ACTION"
        elif any(k in low for k in ("10-k", "10-q", "8-k", "filing", "exchange")):
            cat = "EXCHANGE_FILING"

        records.append(
            RawNewsRecord(
                provider_key="rss_feed",
                external_id=ext_id,
                headline=title[:360],
                summary=summary,
                publisher=parsed_host[:120],
                source_url=link[:500],
                published_at=published_at,
                market=market if market in {"IN", "US", "GLOBAL"} else "GLOBAL",
                category=cat,
                is_official_filing=cat == "EXCHANGE_FILING",
                is_sample=False,
                redistribution_scope="PUBLIC_DOMAIN",
                provenance_source=f"rss:{parsed_host}",
                related_symbols=matched_syms,
                relevance_note="Attributed headline from configured public RSS feed.",
            )
        )
    return records


async def fetch_rss_feed(
    feed_url: str,
    *,
    market: str = "GLOBAL",
    known_symbols: set[str] | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[RawNewsRecord]:
    async with httpx.AsyncClient(
        transport=transport,
        timeout=httpx.Timeout(12.0),
        headers={"User-Agent": "TRADEWISE-NewsBot/1.0 (+https://tradewise.local)"},
    ) as client:
        resp = await client.get(feed_url)
    if resp.status_code >= 400:
        return []
    return parse_rss_xml_feed(
        resp.text,
        feed_url=feed_url,
        market=market,
        known_symbols=known_symbols,
    )
