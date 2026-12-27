import { useCallback, useEffect, useMemo, useState } from "react";
import { RotateCcw, SlidersHorizontal, Wallet } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { MARKETS, type MarketCode } from "@/config/markets";
import { useAuth } from "@/context/AuthContext";
import {
  ApiRequestError,
  cancelPaperOrder,
  createPaperAccount,
  evaluatePendingPaperOrders,
  fetchInstrumentCandles,
  fetchInstrumentIndicators,
  fetchMarketInstruments,
  fetchPaperAccounts,
  fetchPaperLedger,
  fetchPaperOrders,
  fetchPaperPortfolio,
  fetchPaperTrades,
  placePaperOrder,
  resetPaperAccount,
  updatePaperAccountConfig,
} from "@/lib/api-client";
import { cn } from "@/lib/cn";
import type {
  CandleInterval,
  CandleRange,
  CandleSeriesResponse,
  IndicatorKey,
  IndicatorSeries,
  InstrumentSnapshot,
} from "@/types/market";
import type {
  OrderSide,
  OrderStatus,
  OrderType,
  PaperAccount,
  PaperHolding,
  PaperLedgerResponse,
  PaperOrder,
  PaperTradeExecution,
  PortfolioSummary,
} from "@/types/trading";
import { InteractiveChart } from "@/components/charts/InteractiveChart";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { AccountSetupCard } from "@/features/trading/AccountSetupCard";
import { OrderBookAndHistory } from "@/features/trading/OrderBookAndHistory";
import { OrderTicket } from "@/features/trading/OrderTicket";
import { PortfolioDashboard } from "@/features/trading/PortfolioDashboard";
import { ResetAccountModal } from "@/features/trading/ResetAccountModal";

export function PaperTradingPage() {
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();

  const initialMarketParam = searchParams.get("market")?.toUpperCase();
  const initialSymbolParam = searchParams.get("symbol")?.toUpperCase() ?? null;
  const prefillQtyParam = searchParams.get("qty");
  const prefillRiskEstParam = searchParams.get("riskEst");

  const [market, setMarket] = useState<MarketCode>(
    initialMarketParam === "US" || initialMarketParam === "IN"
      ? initialMarketParam
      : (user?.preferences?.default_market ?? "IN"),
  );

  const [account, setAccount] = useState<PaperAccount | null>(null);
  const [accountLoading, setAccountLoading] = useState(true);
  const [accountError, setAccountError] = useState<string | null>(null);

  const [portfolio, setPortfolio] = useState<PortfolioSummary | null>(null);
  const [orders, setOrders] = useState<PaperOrder[]>([]);
  const [trades, setTrades] = useState<PaperTradeExecution[]>([]);
  const [ledger, setLedger] = useState<PaperLedgerResponse | null>(null);

  const [instruments, setInstruments] = useState<InstrumentSnapshot[]>([]);
  const [selectedInstrument, setSelectedInstrument] = useState<InstrumentSnapshot | null>(null);

  const [interval, setInterval] = useState<CandleInterval>("1d");
  const [range, setRange] = useState<CandleRange>("6m");
  const [enabledIndicators, setEnabledIndicators] = useState<IndicatorKey[]>(["sma"]);
  const [candleData, setCandleData] = useState<CandleSeriesResponse | null>(null);
  const [indicatorSeries, setIndicatorSeries] = useState<IndicatorSeries[]>([]);
  const [chartLoading, setChartLoading] = useState(false);

  // Order book & history filters
  const [statusFilter, setStatusFilter] = useState<OrderStatus | "ALL">("ALL");
  const [instrumentFilter, setInstrumentFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  // Cost config inline drawer & reset modal
  const [showCostConfig, setShowCostConfig] = useState(false);
  const [cfgFeeBps, setCfgFeeBps] = useState("");
  const [cfgFlatFee, setCfgFlatFee] = useState("");
  const [cfgSlipBps, setCfgSlipBps] = useState("");
  const [configNotice, setConfigNotice] = useState<string | null>(null);
  const [showResetModal, setShowResetModal] = useState(false);
  const [resetNotice, setResetNotice] = useState<string | null>(null);

  // Load tradable equity instruments for active market
  useEffect(() => {
    const controller = new AbortController();
    fetchMarketInstruments(market, { assetClass: "EQUITY" }, controller.signal)
      .then((list) => {
        setInstruments(list);
        const preferred =
          (initialSymbolParam && list.find((item) => item.symbol === initialSymbolParam)) ||
          list[0] ||
          null;
        setSelectedInstrument(preferred);
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setInstruments([]);
          setSelectedInstrument(null);
        }
      });
    return () => controller.abort();
  }, [market, initialSymbolParam]);

  // Load account + portfolio + orders + trades + ledger
  const loadAccountState = useCallback(async () => {
    setAccountLoading(true);
    setAccountError(null);
    try {
      const accounts = await fetchPaperAccounts(market);
      const found = accounts[0] ?? null;
      setAccount(found);
      if (!found) {
        setPortfolio(null);
        setOrders([]);
        setTrades([]);
        setLedger(null);
        return;
      }

      setCfgFeeBps(found.simulated_fee_bps);
      setCfgFlatFee(found.simulated_flat_fee);
      setCfgSlipBps(found.simulated_slippage_bps);

      const dateFromIso = dateFrom ? `${dateFrom}T00:00:00Z` : undefined;
      const dateToIso = dateTo ? `${dateTo}T23:59:59Z` : undefined;

      const [pf, ord, trd, ldg] = await Promise.all([
        fetchPaperPortfolio(found.id),
        fetchPaperOrders(found.id, {
          status: statusFilter === "ALL" ? undefined : statusFilter,
          instrumentId: instrumentFilter || undefined,
          dateFrom: dateFromIso,
          dateTo: dateToIso,
        }),
        fetchPaperTrades(found.id, {
          instrumentId: instrumentFilter || undefined,
          dateFrom: dateFromIso,
          dateTo: dateToIso,
        }),
        fetchPaperLedger(found.id, {
          dateFrom: dateFromIso,
          dateTo: dateToIso,
        }),
      ]);
      setAccount(pf.account);
      setPortfolio(pf);
      setOrders(ord);
      setTrades(trd);
      setLedger(ldg);
    } catch (err) {
      setAccountError(
        err instanceof ApiRequestError ? err.message : "Could not load paper trading account.",
      );
    } finally {
      setAccountLoading(false);
    }
  }, [market, statusFilter, instrumentFilter, dateFrom, dateTo]);

  useEffect(() => {
    void loadAccountState();
  }, [loadAccountState]);

  // Load chart candles & indicators for selected equity
  useEffect(() => {
    if (!selectedInstrument) {
      setCandleData(null);
      setIndicatorSeries([]);
      return;
    }

    const controller = new AbortController();
    setChartLoading(true);

    const candlesPromise = fetchInstrumentCandles(
      selectedInstrument.id,
      { interval, range },
      controller.signal,
    );
    const indicatorsPromise =
      enabledIndicators.length > 0
        ? fetchInstrumentIndicators(
            selectedInstrument.id,
            { indicators: enabledIndicators, interval, range },
            controller.signal,
          )
        : Promise.resolve(null);

    Promise.all([candlesPromise, indicatorsPromise])
      .then(([cRes, iRes]) => {
        setCandleData(cRes);
        setIndicatorSeries(iRes ? iRes.indicators : []);
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setCandleData(null);
          setIndicatorSeries([]);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setChartLoading(false);
      });

    return () => controller.abort();
  }, [selectedInstrument, interval, range, enabledIndicators]);

  const activeHolding = useMemo(
    () =>
      portfolio?.holdings.find((h) => h.instrument_id === selectedInstrument?.id) ?? null,
    [portfolio, selectedInstrument],
  );

  const handleMarketSwitch = (nextMarket: MarketCode) => {
    setMarket(nextMarket);
    setInstrumentFilter("");
    setStatusFilter("ALL");
    setResetNotice(null);
    setConfigNotice(null);
    setSearchParams({ market: nextMarket });
  };

  const handleCreateAccount = async (payload: {
    market: MarketCode;
    name?: string;
    initial_capital: string;
    simulated_fee_bps: string;
    simulated_flat_fee: string;
    simulated_slippage_bps: string;
  }) => {
    setAccountError(null);
    try {
      await createPaperAccount(payload);
      await loadAccountState();
    } catch (err) {
      setAccountError(
        err instanceof ApiRequestError ? err.message : "Could not initialize paper account.",
      );
    }
  };

  const handleSubmitOrder = async (payload: {
    instrument_id: string;
    side: OrderSide;
    order_type: OrderType;
    quantity: string;
    limit_price?: string;
    client_order_id: string;
    confirmed: true;
  }): Promise<PaperOrder> => {
    if (!account) {
      throw new Error("Paper account is not initialized.");
    }
    const order = await placePaperOrder(account.id, payload);
    await loadAccountState();
    return order;
  };

  const handleCancelOrder = async (orderId: string) => {
    if (!account) return;
    await cancelPaperOrder(account.id, orderId);
    await loadAccountState();
  };

  const handleEvaluatePending = async () => {
    if (!account) return;
    await evaluatePendingPaperOrders(account.id);
    await loadAccountState();
  };

  const handleSaveCostConfig = async () => {
    if (!account) return;
    setConfigNotice(null);
    await updatePaperAccountConfig(account.id, {
      simulated_fee_bps: cfgFeeBps,
      simulated_flat_fee: cfgFlatFee,
      simulated_slippage_bps: cfgSlipBps,
    });
    setConfigNotice("Simulated brokerage fee and slippage settings updated.");
    await loadAccountState();
  };

  const handleConfirmReset = async (payload: {
    confirm_reset: true;
    new_initial_capital?: string;
    reason?: string;
  }) => {
    if (!account) return;
    const res = await resetPaperAccount(account.id, payload);
    setResetNotice(res.message);
    await loadAccountState();
  };

  const handleSelectHolding = (holding: PaperHolding) => {
    const match = instruments.find((i) => i.id === holding.instrument_id);
    if (match) {
      setSelectedInstrument(match);
    }
  };

  const marketMeta = MARKETS[market];

  return (
    <div className="space-y-6">
      {/* Header + Market Selector */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <Wallet className="h-5 w-5 text-brand" aria-hidden="true" />
            <h1 className="text-2xl font-bold tracking-tight text-ink">
              Paper Trading Simulator ({marketMeta.name})
            </h1>
            <Badge variant="brand">
              {marketMeta.currency} ({marketMeta.currencySymbol})
            </Badge>
            <Badge variant="warning">Virtual Money Only</Badge>
          </div>
          <p className="text-xs text-ink-muted">
            Long-only equity simulation using historical sample reference prices. Indian (INR) and
            US (USD) accounts are strictly isolated and never converted.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div
            role="group"
            aria-label="Select paper trading market"
            className="inline-flex rounded-xl border border-line bg-surface p-1 shadow-sm"
          >
            {(["IN", "US"] as const).map((code) => {
              const info = MARKETS[code];
              const active = market === code;
              return (
                <button
                  key={code}
                  type="button"
                  onClick={() => handleMarketSwitch(code)}
                  aria-pressed={active}
                  className={cn(
                    "rounded-lg px-4 py-2 text-xs font-semibold transition-colors",
                    active
                      ? "bg-brand text-brand-foreground shadow-sm"
                      : "text-ink-muted hover:text-ink",
                  )}
                >
                  {info.name} ({info.currency} {info.currencySymbol})
                </button>
              );
            })}
          </div>

          {account && (
            <>
              <button
                type="button"
                onClick={() => setShowCostConfig((prev) => !prev)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-2 text-xs font-semibold text-ink hover:bg-surface-muted"
              >
                <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
                Fees &amp; Slippage
              </button>
              <button
                type="button"
                onClick={() => setShowResetModal(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-bear/40 bg-bear/10 px-3 py-2 text-xs font-semibold text-bear hover:bg-bear/15"
              >
                <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                Reset Account
              </button>
            </>
          )}
        </div>
      </div>

      <Alert variant="warning" title="Simulated Paper Trading Environment — No Real Money">
        All balances, executions, brokerage fees, slippage, and P&amp;L are simulated with virtual
        capital using historical sample data. No real broker orders are placed.
      </Alert>

      {resetNotice && <Alert variant="success">{resetNotice}</Alert>}
      {configNotice && <Alert variant="success">{configNotice}</Alert>}
      {accountError && account && <Alert variant="error">{accountError}</Alert>}

      {/* Collapsible Fee & Slippage Config */}
      {account && showCostConfig && (
        <Card className="space-y-3">
          <h2 className="text-sm font-semibold text-ink">
            Simulated Cost Configuration ({account.currency})
          </h2>
          <div className="grid gap-3 sm:grid-cols-4">
            <div className="space-y-1">
              <label htmlFor="cfg-fee-bps" className="block text-xs text-ink-muted">
                Brokerage (bps)
              </label>
              <input
                id="cfg-fee-bps"
                type="number"
                min={0}
                max={500}
                step="0.5"
                value={cfgFeeBps}
                onChange={(e) => setCfgFeeBps(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-2.5 py-1.5 font-mono text-xs text-ink"
              />
            </div>
            <div className="space-y-1">
              <label htmlFor="cfg-flat-fee" className="block text-xs text-ink-muted">
                Flat Fee ({account.currency})
              </label>
              <input
                id="cfg-flat-fee"
                type="number"
                min={0}
                max={1000}
                step="0.5"
                value={cfgFlatFee}
                onChange={(e) => setCfgFlatFee(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-2.5 py-1.5 font-mono text-xs text-ink"
              />
            </div>
            <div className="space-y-1">
              <label htmlFor="cfg-slip-bps" className="block text-xs text-ink-muted">
                Market Slippage (bps)
              </label>
              <input
                id="cfg-slip-bps"
                type="number"
                min={0}
                max={500}
                step="0.5"
                value={cfgSlipBps}
                onChange={(e) => setCfgSlipBps(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-2.5 py-1.5 font-mono text-xs text-ink"
              />
            </div>
            <div className="flex items-end">
              <button
                type="button"
                onClick={() => void handleSaveCostConfig()}
                className="w-full rounded-lg bg-brand px-3 py-1.5 text-xs font-semibold text-brand-foreground hover:opacity-90"
              >
                Save Settings
              </button>
            </div>
          </div>
        </Card>
      )}

      {accountLoading && !account ? (
        <Card className="p-8 text-center text-sm text-ink-muted">
          Loading your {marketMeta.name} ({marketMeta.currency}) paper trading account…
        </Card>
      ) : !account ? (
        <AccountSetupCard
          market={market}
          onCreate={handleCreateAccount}
          error={accountError}
        />
      ) : (
        <div className="space-y-6">
          {/* Simulated Portfolio & Holdings */}
          {portfolio && (
            <PortfolioDashboard portfolio={portfolio} onSelectHolding={handleSelectHolding} />
          )}

          {/* Integrated Chart + Order Ticket */}
          <div className="grid gap-6 xl:grid-cols-12">
            <div className="space-y-3 xl:col-span-8">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <label
                  htmlFor="trade-instrument-select"
                  className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
                >
                  Select {marketMeta.name} Equity to Chart &amp; Trade
                </label>
                <select
                  id="trade-instrument-select"
                  value={selectedInstrument?.id ?? ""}
                  onChange={(e) => {
                    const match = instruments.find((i) => i.id === e.target.value) ?? null;
                    setSelectedInstrument(match);
                  }}
                  className="rounded-lg border border-line bg-surface px-3 py-1.5 font-mono text-xs font-semibold text-ink"
                >
                  {instruments.map((inst) => (
                    <option key={inst.id} value={inst.id}>
                      {inst.symbol} · {inst.exchange} — {inst.name}
                    </option>
                  ))}
                </select>
              </div>

              <InteractiveChart
                instrumentName={selectedInstrument?.name ?? ""}
                candleData={candleData}
                indicators={indicatorSeries}
                enabledIndicators={enabledIndicators}
                onToggleIndicator={(key) =>
                  setEnabledIndicators((prev) =>
                    prev.includes(key) ? prev.filter((item) => item !== key) : [...prev, key],
                  )
                }
                interval={interval}
                onIntervalChange={setInterval}
                range={range}
                onRangeChange={setRange}
                loading={chartLoading}
              />
            </div>

            <div className="xl:col-span-4">
              <OrderTicket
                account={account}
                instrument={selectedInstrument}
                holding={activeHolding}
                prefillQuantity={prefillQtyParam}
                prefillRiskEstimate={prefillRiskEstParam}
                onSubmitOrder={handleSubmitOrder}
              />
            </div>
          </div>

          {/* Order Book, Trade Execution History & Immutable Ledger */}
          <OrderBookAndHistory
            account={account}
            instruments={instruments}
            orders={orders}
            trades={trades}
            ledger={ledger}
            statusFilter={statusFilter}
            onStatusFilterChange={setStatusFilter}
            instrumentFilter={instrumentFilter}
            onInstrumentFilterChange={setInstrumentFilter}
            dateFrom={dateFrom}
            onDateFromChange={setDateFrom}
            dateTo={dateTo}
            onDateToChange={setDateTo}
            onCancelOrder={handleCancelOrder}
            onEvaluatePending={handleEvaluatePending}
          />
        </div>
      )}

      {showResetModal && account && (
        <ResetAccountModal
          account={account}
          onClose={() => setShowResetModal(false)}
          onConfirmReset={handleConfirmReset}
        />
      )}
    </div>
  );
}
