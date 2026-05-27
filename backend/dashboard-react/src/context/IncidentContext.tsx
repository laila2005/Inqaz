import React, { createContext, useContext, useState, useEffect, useRef } from 'react';
import { useAuth } from './AuthContext';
import { useSirenSynth } from '../hooks/useSirenSynth';

export interface Incident {
  id: string;
  incident_type: string;
  severity_score: number;
  severity_tier: string;
  status: string;
  gps_lat: number;
  gps_lon: number;
  timestamp: string;
  image_base64?: string;
  mci_triage?: { red: number; yellow: number; green: number; black: number };
  resolution_notes?: string;
}

export interface Analytics {
  total_incidents: number;
  severe_count: number;
  medium_count: number;
  mild_count: number;
  pending_dispatch: number;
  average_response_time_mins: number;
}

interface IncidentContextType {
  incidents: Incident[];
  analytics: Analytics | null;
  wsConnected: boolean;
  activeIncident: Incident | null;
  setActiveIncident: (incident: Incident | null) => void;
  loadIncidents: () => Promise<void>;
  loadAnalytics: () => Promise<void>;
  updateIncidentStatus: (id: string, status: string) => Promise<boolean>;
  addIncidentNotes: (id: string, notes: string) => Promise<boolean>;
  isMuted: boolean;
  toggleMute: () => void;
}

const IncidentContext = createContext<IncidentContextType | undefined>(undefined);

export const IncidentProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { secureFetch, token, isAuthenticated } = useAuth();
  const { isMuted, toggleMute, playAlert } = useSirenSynth();

  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [wsConnected, setWsConnected] = useState(false);
  const [activeIncident, setActiveIncident] = useState<Incident | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<number | null>(null);

  const loadIncidents = async () => {
    try {
      const response = await secureFetch('/api/v1/dashboard/incidents?limit=100');
      if (response.ok) {
        const data = await response.json();
        setIncidents(data);
      }
    } catch (e) {
      console.error('[IncidentContext] Failed to load incidents history:', e);
    }
  };

  const loadAnalytics = async () => {
    try {
      const response = await secureFetch('/api/v1/dashboard/analytics');
      if (response.ok) {
        const data = await response.json();
        setAnalytics(data);
      }
    } catch (e) {
      console.error('[IncidentContext] Failed to load analytics metrics:', e);
    }
  };

  const updateIncidentStatus = async (id: string, status: string): Promise<boolean> => {
    try {
      const response = await secureFetch(`/api/v1/dashboard/incidents/${id}/status`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status }),
      });
      if (response.ok) {
        setIncidents((prev) =>
          prev.map((inc) => (inc.id === id ? { ...inc, status } : inc))
        );
        loadAnalytics();
        return true;
      }
    } catch (e) {
      console.error('[IncidentContext] Failed to update status:', e);
    }
    return false;
  };

  const addIncidentNotes = async (id: string, notes: string): Promise<boolean> => {
    try {
      const response = await secureFetch(`/api/v1/dashboard/incidents/${id}/notes`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ notes }),
      });
      if (response.ok) {
        setIncidents((prev) =>
          prev.map((inc) => (inc.id === id ? { ...inc, resolution_notes: notes } : inc))
        );
        return true;
      }
    } catch (e) {
      console.error('[IncidentContext] Failed to add notes:', e);
    }
    return false;
  };

  useEffect(() => {
    if (isAuthenticated) {
      loadIncidents();
      loadAnalytics();
    } else {
      setIncidents([]);
      setAnalytics(null);
      if (wsRef.current) {
        wsRef.current.close();
      }
    }
  }, [isAuthenticated]);

  useEffect(() => {
    if (!isAuthenticated || !token) return;

    const connectWS = () => {
      if (wsRef.current) {
        try { wsRef.current.close(); } catch (_) {}
      }

      // Automatically construct correct local ws address
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const host = window.location.hostname ? `${window.location.hostname}:8000` : 'localhost:8000';
      const wsUrl = `${protocol}//${host}/ws/incidents?token=${token}`;

      console.log(`[IncidentWS] Connecting to operations grid feed at ${wsUrl}`);
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        setWsConnected(true);
        console.log('[IncidentWS] Real-Time operations feed connected!');
      };

      ws.onmessage = (event) => {
        try {
          const newIncident: Incident = JSON.parse(event.data);
          console.log('[IncidentWS] Real-time emergency incoming:', newIncident);
          
          // Prepend new incident to feed
          setIncidents((prev) => {
            if (prev.some((i) => i.id === newIncident.id)) return prev;
            return [newIncident, ...prev];
          });
          
          // Trigger dual-tone siren/sine chime alert
          const isCritical = newIncident.severity_tier === 'SEVERE';
          playAlert(isCritical);

          // Refresh dashboard aggregates
          loadAnalytics();
        } catch (e) {
          console.error('[IncidentWS] Failed to parse message body:', e);
        }
      };

      ws.onclose = () => {
        setWsConnected(false);
        console.log('[IncidentWS] WebSockets disconnected. Retrying in 3s...');
        reconnectTimeoutRef.current = window.setTimeout(connectWS, 3000);
      };

      ws.onerror = (e) => {
        console.error('[IncidentWS] WebSocket error:', e);
        ws.close();
      };
    };

    connectWS();

    return () => {
      if (wsRef.current) {
        wsRef.current.close();
      }
      if (reconnectTimeoutRef.current) {
        window.clearTimeout(reconnectTimeoutRef.current);
      }
    };
  }, [isAuthenticated, token]);

  return (
    <IncidentContext.Provider
      value={{
        incidents,
        analytics,
        wsConnected,
        activeIncident,
        setActiveIncident,
        loadIncidents,
        loadAnalytics,
        updateIncidentStatus,
        addIncidentNotes,
        isMuted,
        toggleMute,
      }}
    >
      {children}
    </IncidentContext.Provider>
  );
};

export const useIncidents = () => {
  const context = useContext(IncidentContext);
  if (!context) throw new Error('useIncidents must be used within an IncidentProvider');
  return context;
};
