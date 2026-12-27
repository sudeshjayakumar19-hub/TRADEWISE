import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  buildMarketWebSocketUrl,
  computeReconnectDelayMs,
  useMarketStream,
} from "@/hooks/useMarketStream";
import type { QuoteSnapshotResponse } from "@/types/market";

class FakeWebSocket {
  static readonly CONNECTING = 0;
  static readonly OPEN = 1;
  static readonly CLOSING = 2;
  static readonly CLOSED = 3;

  readonly url: string;
  readyState: number = FakeWebSocket.CONNECTING;
  sent: string[] = [];
  closeCode: number | null = null;
  closeReason: string | null = null;

  onopen: ((ev: Event) => void) | null = null;
  onmessage: ((ev: MessageEvent) => void) | null = null;
  onerror: ((ev: Event) => void) | null = null;
  onclose: ((ev: CloseEvent) => void) | null = null;

  constructor(url: string) {
    this.url = url;
  }

  send(data: string) {
    this.sent.push(data);
  }

  close(code = 1000, reason = "") {
    this.closeCode = code;
    this.closeReason = reason;
    this.readyState = FakeWebSocket.CLOSED;
    this.onclose?.({ code, reason } as CloseEvent);
  }

  emitOpen() {
    this.readyState = FakeWebSocket.OPEN;
    this.onopen?.(new Event("open"));
  }

  emitMessage(payload: unknown) {
    this.onmessage?.({ data: JSON.stringify(payload) } as MessageEvent);
  }

  emitErrorAndClose(code = 1006) {
    this.onerror?.(new Event("error"));
    this.readyState = FakeWebSocket.CLOSED;
    this.onclose?.({ code, reason: "network_drop" } as CloseEvent);
  }
}

function makeQuote(id: string, symbol: string, price: string): QuoteSnapshotResponse {
  return {
    instrument_id: id,
    symbol,
    exchange: "NASDAQ",
    market: "US",
    currency: "USD",
    last_price: price,
    previous_close: "200.0000",
    open_price: "201.0000",
    high_price: "205.0000",
    low_price: "199.5000",
    bid_price: "202.9500",
    ask_price: "203.0500",
    change: "3.0000",
    change_percent: "1.50",
    volume: 1200000,
    provenance: {
      provider: "Alpaca Market Data (IEX · Personal)",
      provider_key: "alpaca_personal",
      data_mode: "REALTIME",
      is_sample: false,
      as_of: "2026-04-15T15:00:00Z",
      last_updated_at: "2026-04-15T15:00:00Z",
      market_status: "OPEN",
      is_cached: false,
      is_stale: false,
      redistribution_scope: "PERSONAL_ONLY",
      dataset_version: "alpaca-v2-iex",
      disclaimer: "Personal-use feed.",
    },
  };
}

describe("useMarketStream", () => {
  const originalWebSocket = globalThis.WebSocket;
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    vi.useFakeTimers();
    // Ensure WebSocket constants (OPEN, CONNECTING) exist in jsdom
    (globalThis as unknown as { WebSocket: typeof FakeWebSocket }).WebSocket = FakeWebSocket;
  });

  afterEach(() => {
    vi.useRealTimers();
    globalThis.WebSocket = originalWebSocket;
    globalThis.fetch = originalFetch;
    vi.restoreAllMocks();
  });

  it("builds WebSocket URL without credentials and computes bounded exponential backoff", () => {
    const wsUrl = buildMarketWebSocketUrl("http://127.0.0.1:8000/api/v1");
    expect(wsUrl).toBe("ws://127.0.0.1:8000/api/v1/ws/markets");
    expect(wsUrl).not.toMatch(/key|secret|token/i);

    expect(computeReconnectDelayMs(1, 1000, 30000, 1.0)).toBe(1000);
    expect(computeReconnectDelayMs(2, 1000, 30000, 1.0)).toBe(2000);
    expect(computeReconnectDelayMs(3, 1000, 30000, 1.0)).toBe(4000);
    expect(computeReconnectDelayMs(10, 1000, 8000, 1.0)).toBe(8000);
  });

  it("connects via WebSocket, handles multi-instrument subscribe diffs, heartbeat, and unmount cleanup", () => {
    const sockets: FakeWebSocket[] = [];
    const factory = (url: string) => {
      const ws = new FakeWebSocket(url);
      sockets.push(ws);
      return ws as unknown as WebSocket;
    };

    const { result, rerender, unmount } = renderHook(
      ({ ids }: { ids: string[] }) =>
        useMarketStream({
          instrumentIds: ids,
          isAuthenticated: true,
          supportsStreaming: true,
          isSampleMode: false,
          heartbeatIntervalMs: 5000,
          heartbeatTimeoutMs: 2000,
          webSocketFactory: factory,
        }),
      { initialProps: { ids: ["inst-1", "inst-2"] } },
    );

    expect(sockets).toHaveLength(1);
    expect(result.current.connectionState).toBe("connecting");

    act(() => {
      sockets[0].emitOpen();
      sockets[0].emitMessage({
        type: "connected",
        data_license_mode: "personal_single_user",
        allowed_providers: ["alpaca_personal", "sample"],
      });
    });

    expect(result.current.connectionState).toBe("connected");
    expect(result.current.transportMode).toBe("websocket");
    expect(result.current.allowedProviders).toEqual(["alpaca_personal", "sample"]);
    expect(JSON.parse(sockets[0].sent[0])).toEqual({
      action: "subscribe",
      instrument_ids: ["inst-1", "inst-2"],
    });

    // Live quote tick updates state cleanly
    act(() => {
      sockets[0].emitMessage({
        type: "quote",
        data: makeQuote("inst-1", "AAPL", "203.0000"),
      });
    });
    expect(result.current.quotesById["inst-1"]?.last_price).toBe("203.0000");

    // Heartbeat ping -> pong updates lastHeartbeatAt
    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(sockets[0].sent.some((m) => JSON.parse(m).action === "ping")).toBe(true);
    act(() => {
      sockets[0].emitMessage({ type: "pong" });
    });
    expect(result.current.lastHeartbeatAt).not.toBeNull();

    // Dynamic subscription change sends diff unsubscribe/subscribe without reconnecting
    rerender({ ids: ["inst-2", "inst-3"] });
    const parsedSent = sockets[0].sent.map((m) => JSON.parse(m));
    expect(parsedSent).toContainEqual({ action: "unsubscribe", instrument_ids: ["inst-1"] });
    expect(parsedSent).toContainEqual({ action: "subscribe", instrument_ids: ["inst-3"] });
    expect(sockets).toHaveLength(1);

    // Unmount cleanly closes socket
    unmount();
    expect(sockets[0].closeCode).toBe(1000);
    expect(sockets[0].closeReason).toBe("component_unmount");
  });

  it("reconnects with backoff and automatically falls back to REST polling when WebSocket fails", async () => {
    const sockets: FakeWebSocket[] = [];
    const factory = (url: string) => {
      const ws = new FakeWebSocket(url);
      sockets.push(ws);
      return ws as unknown as WebSocket;
    };

    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ quotes: [makeQuote("inst-1", "AAPL", "204.5000")] }),
    });
    globalThis.fetch = fetchMock as unknown as typeof fetch;

    const { result, unmount } = renderHook(() =>
      useMarketStream({
        instrumentIds: ["inst-1"],
        isAuthenticated: true,
        supportsStreaming: true,
        isSampleMode: false,
        reconnectBaseDelayMs: 500,
        reconnectMaxDelayMs: 2000,
        maxReconnectAttempts: 1,
        pollIntervalMs: 5000,
        webSocketFactory: factory,
      }),
    );

    // Attempt 1 drops -> enters reconnecting state
    act(() => {
      sockets[0].emitErrorAndClose();
    });
    expect(result.current.connectionState).toBe("reconnecting");
    expect(result.current.reconnectAttempt).toBe(1);

    // After backoff delay, reconnects with a second socket
    act(() => {
      vi.advanceTimersByTime(600);
    });
    expect(sockets).toHaveLength(2);

    // Second failure exceeds maxReconnectAttempts -> switches to REST polling fallback
    await act(async () => {
      sockets[1].emitErrorAndClose();
      await Promise.resolve();
    });

    expect(result.current.connectionState).toBe("polling_fallback");
    expect(result.current.transportMode).toBe("polling");
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(result.current.quotesById["inst-1"]?.last_price).toBe("204.5000");

    // Advances poll timer -> triggers next REST batch poll
    await act(async () => {
      vi.advanceTimersByTime(5000);
      await Promise.resolve();
    });
    expect(fetchMock).toHaveBeenCalledTimes(2);

    unmount();
    // After unmount, advancing timers must NOT trigger further polling
    await act(async () => {
      vi.advanceTimersByTime(10000);
      await Promise.resolve();
    });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});
