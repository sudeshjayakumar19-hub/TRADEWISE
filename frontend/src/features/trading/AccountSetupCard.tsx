import { useState, type FormEvent } from "react";
import { Wallet } from "lucide-react";
import { MARKETS, type MarketCode } from "@/config/markets";
import { cn } from "@/lib/cn";
import { formatCurrency } from "@/lib/formatters";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

const CAPITAL_PRESETS: Record<MarketCode, string[]> = {
  IN: ["100000", "500000", "1000000"],
  US: ["10000", "50000", "100000"],
};

const DEFAULT_COSTS: Record<MarketCode, { feeBps: string; flatFee: string; slippageBps: string }> =
  {
    IN: { feeBps: "10", flatFee: "20", slippageBps: "5" },
    US: { feeBps: "0", flatFee: "0", slippageBps: "5" },
  };

interface AccountSetupCardProps {
  market: MarketCode;
  onCreate: (payload: {
    market: MarketCode;
    name?: string;
    initial_capital: string;
    simulated_fee_bps: string;
    simulated_flat_fee: string;
    simulated_slippage_bps: string;
  }) => Promise<void>;
  error: string | null;
}

export function AccountSetupCard({ market, onCreate, error }: AccountSetupCardProps) {
  const info = MARKETS[market];
  const presets = CAPITAL_PRESETS[market];
  const defaults = DEFAULT_COSTS[market];

  const [capital, setCapital] = useState(presets[1]);
  const [feeBps, setFeeBps] = useState(defaults.feeBps);
  const [flatFee, setFlatFee] = useState(defaults.flatFee);
  const [slippageBps, setSlippageBps] = useState(defaults.slippageBps);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSubmitting(true);
    try {
      await onCreate({
        market,
        initial_capital: capital,
        simulated_fee_bps: feeBps,
        simulated_flat_fee: flatFee,
        simulated_slippage_bps: slippageBps,
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Card className="mx-auto max-w-2xl space-y-6 p-6 sm:p-8">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1.5">
          <div className="inline-flex h-10 w-10 items-center justify-center rounded-lg bg-brand/10 text-brand">
            <Wallet className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="text-xl font-bold text-ink">
            Initialize Your {info.name} Paper Trading Account
          </h2>
          <p className="text-sm text-ink-muted">
            Configure your starting virtual capital in{" "}
            <strong className="font-mono text-ink">{info.currency}</strong>. Indian (INR) and US
            (USD) accounts remain strictly separated.
          </p>
        </div>
        <Badge variant="warning">Virtual Capital · Not Real Money</Badge>
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      <form onSubmit={handleSubmit} className="space-y-5">
        <div className="space-y-2">
          <label htmlFor="setup-capital" className="block text-sm font-medium text-ink">
            Starting virtual capital ({info.currency} {info.currencySymbol})
          </label>
          <div className="flex flex-wrap gap-2">
            {presets.map((preset) => (
              <button
                key={preset}
                type="button"
                onClick={() => setCapital(preset)}
                className={cn(
                  "rounded-lg border px-3 py-1.5 font-mono text-xs font-semibold transition-colors",
                  capital === preset
                    ? "border-brand bg-brand/15 text-brand"
                    : "border-line bg-surface-muted text-ink-muted hover:text-ink",
                )}
              >
                {formatCurrency(preset, info.currency)}
              </button>
            ))}
          </div>
          <input
            id="setup-capital"
            type="number"
            min={1000}
            max={100000000}
            step="any"
            required
            value={capital}
            onChange={(e) => setCapital(e.target.value)}
            className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-sm text-ink focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
          />
          <p className="text-xs text-ink-muted">
            Allowed range: {formatCurrency(1000, info.currency)} to{" "}
            {formatCurrency(100000000, info.currency)}.
          </p>
        </div>

        <div className="grid gap-4 rounded-xl border border-line bg-surface-muted/60 p-4 sm:grid-cols-3">
          <div className="space-y-1">
            <label htmlFor="setup-fee-bps" className="block text-xs font-medium text-ink">
              Simulated brokerage (bps)
            </label>
            <input
              id="setup-fee-bps"
              type="number"
              min={0}
              max={500}
              step="0.5"
              value={feeBps}
              onChange={(e) => setFeeBps(e.target.value)}
              className="w-full rounded-lg border border-line bg-canvas px-2.5 py-1.5 font-mono text-xs text-ink"
            />
            <p className="text-[11px] text-ink-muted">10 bps = 0.10%</p>
          </div>

          <div className="space-y-1">
            <label htmlFor="setup-flat-fee" className="block text-xs font-medium text-ink">
              Flat fee / order ({info.currencySymbol})
            </label>
            <input
              id="setup-flat-fee"
              type="number"
              min={0}
              max={1000}
              step="0.5"
              value={flatFee}
              onChange={(e) => setFlatFee(e.target.value)}
              className="w-full rounded-lg border border-line bg-canvas px-2.5 py-1.5 font-mono text-xs text-ink"
            />
            <p className="text-[11px] text-ink-muted">Per filled order</p>
          </div>

          <div className="space-y-1">
            <label htmlFor="setup-slippage-bps" className="block text-xs font-medium text-ink">
              Market slippage (bps)
            </label>
            <input
              id="setup-slippage-bps"
              type="number"
              min={0}
              max={500}
              step="0.5"
              value={slippageBps}
              onChange={(e) => setSlippageBps(e.target.value)}
              className="w-full rounded-lg border border-line bg-canvas px-2.5 py-1.5 font-mono text-xs text-ink"
            />
            <p className="text-[11px] text-ink-muted">Applied on Market fills</p>
          </div>
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="w-full rounded-lg bg-brand px-4 py-2.5 text-sm font-semibold text-brand-foreground transition-opacity hover:opacity-90 disabled:opacity-60"
        >
          {submitting
            ? "Creating virtual account…"
            : `Create ${info.name} Paper Account (${formatCurrency(capital, info.currency)})`}
        </button>
      </form>
    </Card>
  );
}
