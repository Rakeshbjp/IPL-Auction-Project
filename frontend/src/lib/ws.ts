"use client";

import { useEffect, useRef } from "react";

export interface AuctionWsEvent {
  event: string;
  data: Record<string, unknown>;
}

export function useAuctionSocket(onEvent: (evt: AuctionWsEvent) => void) {
  const callbackRef = useRef(onEvent);
  callbackRef.current = onEvent;

  useEffect(() => {
    let ws: WebSocket | null = null;
    let pingTimer: ReturnType<typeof setInterval> | null = null;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
    let unmounted = false;

    const connect = () => {
      if (unmounted) return;
      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      const explicitOrigin = process.env.NEXT_PUBLIC_WS_ORIGIN;
      const wsUrl = explicitOrigin
        ? `${explicitOrigin}/ws/v1/auction`
        : `${protocol}//${window.location.hostname}:8000/ws/v1/auction`;

      try {
        ws = new WebSocket(wsUrl);
        ws.onopen = () => {
          pingTimer = setInterval(() => {
            if (ws?.readyState === WebSocket.OPEN) {
              ws.send("ping");
            }
          }, 25000);
        };
        ws.onmessage = (msg) => {
          try {
            const parsed = JSON.parse(msg.data) as AuctionWsEvent;
            if (parsed.event && parsed.event !== "PONG") {
              callbackRef.current(parsed);
            }
          } catch {
            // ignore non-JSON messages
          }
        };
        ws.onclose = () => {
          if (pingTimer) clearInterval(pingTimer);
          if (!unmounted) {
            reconnectTimer = setTimeout(connect, 2500);
          }
        };
      } catch {
        if (!unmounted) {
          reconnectTimer = setTimeout(connect, 3000);
        }
      }
    };

    connect();

    return () => {
      unmounted = true;
      if (pingTimer) clearInterval(pingTimer);
      if (reconnectTimer) clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, []);
}
