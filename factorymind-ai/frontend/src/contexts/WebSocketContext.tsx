import React, { createContext, useContext, useEffect, useRef, useState } from "react";
import { useAuth } from "./AuthContext";

export interface WSMessage {
  event: string;
  timestamp: string;
  data: Record<string, unknown>;
}

interface WebSocketContextValue {
  connected: boolean;
  lastEvent: WSMessage | null;
  events: WSMessage[];
}

const WebSocketContext = createContext<WebSocketContextValue>({
  connected: false,
  lastEvent: null,
  events: [],
});

export const WebSocketProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user } = useAuth();
  const [connected, setConnected] = useState(false);
  const [lastEvent, setLastEvent] = useState<WSMessage | null>(null);
  const [events, setEvents] = useState<WSMessage[]>([]);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    if (!user) return;

    const wsUrl = import.meta.env.VITE_WS_URL || "ws://localhost:8000/ws";
    let closedByUser = false;

    const connect = () => {
      try {
        const ws = new WebSocket(wsUrl);
        wsRef.current = ws;

        ws.onopen = () => setConnected(true);
        ws.onclose = () => {
          setConnected(false);
          if (!closedByUser) {
            setTimeout(connect, 5000);
          }
        };
        ws.onmessage = (evt) => {
          try {
            const parsed = JSON.parse(evt.data) as WSMessage;
            if (parsed.event && parsed.event !== "pong") {
              setLastEvent(parsed);
              setEvents((prev) => [parsed, ...prev].slice(0, 15));
            }
          } catch {
            // ignore non-json frames
          }
        };
      } catch {
        setConnected(false);
      }
    };

    connect();
    const pingTimer = setInterval(() => {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send("ping");
      }
    }, 25000);

    return () => {
      closedByUser = true;
      clearInterval(pingTimer);
      wsRef.current?.close();
    };
  }, [user]);

  return (
    <WebSocketContext.Provider value={{ connected, lastEvent, events }}>
      {children}
    </WebSocketContext.Provider>
  );
};

export const useWebSocket = () => useContext(WebSocketContext);
