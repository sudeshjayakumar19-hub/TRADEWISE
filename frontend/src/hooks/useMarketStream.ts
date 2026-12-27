import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { env } from "@/config/env";
import { fetchBatchQuotes } from "@/lib/api-client";
import type { QuoteSnapshotResponse } from "@/types/market";

export type StreamTransportMode = "websocket" | "polling" | "sample" | "idle";

export type WebSocketLifecycleState =
  | "idle"
  | "connecting"
  | "connected"
  | "reconnecting"
  | "polling_fallback"
  | "disconnected";

export interface UseMarketStreamOptions {
  instrumentIds: string[];
  enabled?: boolean;
  isAuthenticated: boolean;
  supportsStreaming?: boolean;
  isSampleMode?: boolean;
  pollIntervalMs?: number;
  heartbeatIntervalMs?: number;
  heartbeatTimeoutMs?: number;
  reconnectBaseDelayMs?: number;
  reconnectMaxDelayMs?: number;
  maxReconnectAttempts?: number;
  webSocketFactory?: (url: string) => WebSocket;
}

export interface UseMarketStreamResult {
  quotesById: Record<string, QuoteSnapshotResponse>;
  connectionState: WebSocketLifecycleState;
  transportMode: StreamTransportMode;
  allowedProviders: string[];
  reconnectAttempt: number;
  lastHeartbeatAt: string | null;
  lastUpdatedAt: string | null;
  error: string | null;
  refreshNow: () => Promise<void>;
}

/**
 * Derive the authenticated backend WebSocket URL (/api/v1/ws/markets) strictly from
 * env.apiBaseUrl without ever touching or embedding API credentials in frontend code.
 */
export function buildMarketWebSocketUrl(apiBaseUrl: string = env.apiBaseUrl): string {
  const trimmed = apiBaseUrl.replace(/\/+$/, "");
  if (trimmed.startsWith("https://")) {
    return `wss://${trimmed.slice("https://".length)}/ws/markets`;
  }
  if (trimmed.startsWith("http://")) {
    return `ws://${trimmed.slice("http://".length)}/ws/markets`;
  }
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const prefix = trimmed.startsWith("/") ? trimmed : `/${trimmed}`;
  return `${protocol}//${window.location.host}${prefix}/ws/markets`;
}

export function computeReconnectDelayMs(
  attempt: number,
  baseDelayMs: number,
  maxDelayMs: number,
  randValue: number = Math.random(),
): number {
  const exponent = Math.max(0, attempt - 1);
  const raw = Math.min(maxDelayMs, baseDelayMs * 2 ** exponent);
  const jitter = 0.75 + randValue * 0.25;
  return Math.max(50, Math.round(raw * jitter));
}

export function useMarketStream({
  instrumentIds,
  enabled = true,
  isAuthenticated,
  supportsStreaming = false,
  isSampleMode = true,
  pollIntervalMs = 15000,
  heartbeatIntervalMs = 20000,
  heartbeatTimeoutMs = 8000,
  reconnectBaseDelayMs = 1000,
  reconnectMaxDelayMs = 30000,
  maxReconnectAttempts = 3,
  webSocketFactory,
}: UseMarketStreamOptions): UseMarketStreamResult {
  // Stable deduplicated subscription list (max 50 instruments matching backend contract)
  const normalizedIds = useMemo(
    () => Array.from(new Set(instrumentIds.filter(Boolean))).sort().slice(0, 50),
    [instrumentIds],
  );
  const idsKey = normalizedIds.join(",");

  const [quotesById, setQuotesById] = useState<Record<string, QuoteSnapshotResponse>>({});
  const [connectionState, setConnectionState] = useState<WebSocketLifecycleState>("idle");
  const [transportMode, setTransportMode] = useState<StreamTransportMode>("idle");
  const [allowedProviders, setAllowedProviders] = useState<string[]>([]);
  const [reconnectAttempt, setReconnectAttempt] = useState(0);
  const [lastHeartbeatAt, setLastHeartbeatAt] = useState<string | null>(null);
  const [lastUpdatedAt, setLastUpdatedAt] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [wsFallbackActive, setWsFallbackActive] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);
  const subscribedIdsRef = useRef<Set<string>>(new Set());
  const pollAbortRef = useRef<AbortController | null>(null);
  const mountedRef = useRef(true);
  const normalizedIdsRef = useRef<string[]>(normalizedIds);
  normalizedIdsRef.current = normalizedIds;

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  // Reset fallback flag when streaming capability or auth state flips back on
  useEffect(() => {
    setWsFallbackActive(false);
  }, [isAuthenticated, supportsStreaming, enabled]);

  const fetchQuotesViaRest = useCallback(async () => {
    const ids = normalizedIdsRef.current;
    if (ids.length === 0) return;

    pollAbortRef.current?.abort();
    const controller = new AbortController();
    pollAbortRef.current = controller;

    try {
      const response = await fetchBatchQuotes(ids, controller.signal);
      if (!mountedRef.current || controller.signal.aborted) return;

      if (Array.isArray(response?.quotes) && response.quotes.length > 0) {
        setQuotesById((prev) => {
          const next = { ...prev };
          for (const q of response.quotes) {
            next[q.instrument_id] = q;
          }
          return next;
        });
        setLastUpdatedAt(new Date().toISOString());
      }
      setError(null);
    } catch (err) {
      if (controller.signal.aborted || !mountedRef.current) return;
      setError(
        err instanceof Error ? err.message : "Unable to refresh market quotes via REST polling.",
      );
    }
  }, []);

  const shouldUseWebSocket =
    enabled &&
    normalizedIds.length > 0 &&
    isAuthenticated &&
    supportsStreaming &&
    !wsFallbackActive &&
    (typeof webSocketFactory === "function" || typeof WebSocket !== "undefined");

  // 1. Authenticated WebSocket lifecycle with heartbeat watchdog & exponential-backoff reconnect
  useEffect(() => {
    if (!shouldUseWebSocket) {
      return;
    }

    let cancelled = false;
    let attempts = 0;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
    let heartbeatTimer: ReturnType<typeof setInterval> | null = null;
    let pongTimeoutTimer: ReturnType<typeof setTimeout> | null = null;

    const clearTimers = () => {
      if (reconnectTimer !== null) {
        clearTimeout(reconnectTimer);
        reconnectTimer = null;
      }
      if (heartbeatTimer !== null) {
        clearInterval(heartbeatTimer);
        heartbeatTimer = null;
      }
      if (pongTimeoutTimer !== null) {
        clearTimeout(pongTimeoutTimer);
        pongTimeoutTimer = null;
      }
    };

    const closeSocket = (code = 1000, reason = "cleanup") => {
      const current = wsRef.current;
      wsRef.current = null;
      subscribedIdsRef.current.clear();
      if (current && (current.readyState === WebSocket.OPEN || current.readyState === WebSocket.CONNECTING)) {
        try {
          current.close(code, reason);
        } catch {
          // Ignore close errors on already-closing sockets.
        }
      }
    };

    const connect = () => {
      if (cancelled || !mountedRef.current) return;

      setConnectionState(attempts === 0 ? "connecting" : "reconnecting");
      setTransportMode("websocket");

      const wsUrl = buildMarketWebSocketUrl();
      let socket: WebSocket;
      try {
        socket = webSocketFactory ? webSocketFactory(wsUrl) : new WebSocket(wsUrl);
      } catch {
        if (!cancelled && mountedRef.current) {
          setError("WebSocket unavailable in browser; falling back to REST polling.");
          setConnectionState("polling_fallback");
          setTransportMode("polling");
          setWsFallbackActive(true);
        }
        return;
      }

      wsRef.current = socket;

      socket.onopen = () => {
        if (cancelled || !mountedRef.current || wsRef.current !== socket) return;
        attempts = 0;
        setReconnectAttempt(0);
        setConnectionState("connected");
        setTransportMode("websocket");
        setError(null);

        const initialIds = normalizedIdsRef.current;
        if (initialIds.length > 0) {
          socket.send(JSON.stringify({ action: "subscribe", instrument_ids: initialIds }));
          subscribedIdsRef.current = new Set(initialIds);
        }

        // Start heartbeat ping/pong watchdog
        heartbeatTimer = setInterval(() => {
          if (cancelled || wsRef.current !== socket || socket.readyState !== WebSocket.OPEN) {
            return;
          }
          try {
            socket.send(JSON.stringify({ action: "ping" }));
          } catch {
            return;
          }
          if (pongTimeoutTimer !== null) {
            clearTimeout(pongTimeoutTimer);
          }
          pongTimeoutTimer = setTimeout(() => {
            if (!cancelled && wsRef.current === socket) {
              setError("WebSocket heartbeat timed out; reconnecting…");
              try {
                socket.close(4000, "heartbeat_timeout");
              } catch {
                // Ignore close error
              }
            }
          }, heartbeatTimeoutMs);
        }, heartbeatIntervalMs);
      };

      socket.onmessage = (event: MessageEvent) => {
        if (cancelled || !mountedRef.current || wsRef.current !== socket) return;
        let payload: Record<string, unknown>;
        try {
          payload = JSON.parse(String(event.data)) as Record<string, unknown>;
        } catch {
          return;
        }

        if (payload.type === "connected") {
          if (Array.isArray(payload.allowed_providers)) {
            setAllowedProviders(payload.allowed_providers.map(String));
          }
          return;
        }

        if (payload.type === "pong") {
          if (pongTimeoutTimer !== null) {
            clearTimeout(pongTimeoutTimer);
            pongTimeoutTimer = null;
          }
          setLastHeartbeatAt(new Date().toISOString());
          return;
        }

        if (payload.type === "quote" && payload.data && typeof payload.data === "object") {
          const quote = payload.data as QuoteSnapshotResponse;
          if (quote.instrument_id) {
            setQuotesById((prev) => ({
              ...prev,
              [quote.instrument_id]: quote,
            }));
            setLastUpdatedAt(quote.provenance?.last_updated_at ?? new Date().toISOString());
          }
        }
      };

      socket.onerror = () => {
        if (cancelled || !mountedRef.current || wsRef.current !== socket) return;
        setError("WebSocket stream connection interrupted.");
      };

      socket.onclose = () => {
        if (cancelled || !mountedRef.current) return;
        if (wsRef.current !== socket) return;
        wsRef.current = null;
        subscribedIdsRef.current.clear();
        clearTimers();

        attempts += 1;
        setReconnectAttempt(attempts);

        if (attempts > maxReconnectAttempts) {
          setConnectionState("polling_fallback");
          setTransportMode("polling");
          setError("WebSocket unavailable after retries; switched to REST polling fallback.");
          setWsFallbackActive(true);
          return;
        }

        setConnectionState("reconnecting");
        const delayMs = computeReconnectDelayMs(
          attempts,
          reconnectBaseDelayMs,
          reconnectMaxDelayMs,
        );
        reconnectTimer = setTimeout(() => {
          connect();
        }, delayMs);
      };
    };

    connect();

    return () => {
      cancelled = true;
      clearTimers();
      closeSocket(1000, "component_unmount");
    };
  }, [
    shouldUseWebSocket,
    heartbeatIntervalMs,
    heartbeatTimeoutMs,
    reconnectBaseDelayMs,
    reconnectMaxDelayMs,
    maxReconnectAttempts,
    webSocketFactory,
  ]);

  // 2. Dynamic diff-based subscribe / unsubscribe when instrumentIds change on an open WS
  useEffect(() => {
    const socket = wsRef.current;
    if (!socket || socket.readyState !== WebSocket.OPEN) {
      return;
    }

    const desired = new Set(normalizedIds);
    const prev = subscribedIdsRef.current;
    const toAdd = normalizedIds.filter((id) => !prev.has(id));
    const toRemove = Array.from(prev).filter((id) => !desired.has(id));

    if (toRemove.length > 0) {
      socket.send(JSON.stringify({ action: "unsubscribe", instrument_ids: toRemove }));
    }
    if (toAdd.length > 0) {
      socket.send(JSON.stringify({ action: "subscribe", instrument_ids: toAdd }));
    }
    subscribedIdsRef.current = desired;
  }, [idsKey, normalizedIds]);

  // 3. Automatic REST Polling Fallback (or single REST snapshot in sample mode)
  useEffect(() => {
    if (!enabled || normalizedIds.length === 0) {
      setConnectionState("idle");
      setTransportMode("idle");
      return;
    }
    if (shouldUseWebSocket) {
      return;
    }

    // In sample mode, fetch once cleanly without excessive periodic polling of static history.
    if (isSampleMode && !wsFallbackActive) {
      setConnectionState("disconnected");
      setTransportMode("sample");
      void fetchQuotesViaRest();
      return () => {
        pollAbortRef.current?.abort();
      };
    }

    // Active REST polling fallback (pauses when browser tab is hidden)
    setConnectionState("polling_fallback");
    setTransportMode("polling");
    void fetchQuotesViaRest();

    let intervalId: ReturnType<typeof setInterval> | null = null;
    const startPolling = () => {
      if (intervalId !== null) return;
      intervalId = setInterval(() => {
        if (typeof document !== "undefined" && document.hidden) {
          return;
        }
        void fetchQuotesViaRest();
      }, Math.max(2000, pollIntervalMs));
    };

    const handleVisibilityChange = () => {
      if (typeof document !== "undefined" && !document.hidden) {
        void fetchQuotesViaRest();
      }
    };

    startPolling();
    if (typeof document !== "undefined") {
      document.addEventListener("visibilitychange", handleVisibilityChange);
    }

    return () => {
      if (intervalId !== null) {
        clearInterval(intervalId);
      }
      if (typeof document !== "undefined") {
        document.removeEventListener("visibilitychange", handleVisibilityChange);
      }
      pollAbortRef.current?.abort();
    };
  }, [
    enabled,
    idsKey,
    normalizedIds.length,
    shouldUseWebSocket,
    isSampleMode,
    wsFallbackActive,
    pollIntervalMs,
    fetchQuotesViaRest,
  ]);

  return {
    quotesById,
    connectionState,
    transportMode,
    allowedProviders,
    reconnectAttempt,
    lastHeartbeatAt,
    lastUpdatedAt,
    error,
    refreshNow: fetchQuotesViaRest,
  };
}
