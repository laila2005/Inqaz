import { useEffect, useRef, useState } from 'react';
import { useIncidents } from '../context/IncidentContext';
import { MapPin } from 'lucide-react';

interface IncidentMapProps {
  isArabic: boolean;
}

export const IncidentMap: React.FC<IncidentMapProps> = ({ isArabic }) => {
  const { incidents, activeIncident, setActiveIncident } = useIncidents();
  
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<any>(null);
  const markersRef = useRef<any[]>([]);
  const circlesRef = useRef<any[]>([]);
  const layersRef = useRef<{ dark: any; esri: any; google: any }>({ dark: null, esri: null, google: null });
  
  const [activeLayer, setActiveLayer] = useState<'dark' | 'esri' | 'google'>('dark');

  // Helper translations
  const t = (key: string) => {
    const translations: Record<string, { ar: string; en: string }> = {
      inspectBtn: { ar: 'فحص البيانات الحيوية 📊', en: 'Inspect Telemetry 📊' },
      severity: { ar: 'مستوى الخطورة', en: 'Severity' },
      type: { ar: 'نوع الحادث', en: 'Incident Type' },
      gmaps: { ar: 'فتح خرائط جوجل 📍', en: 'Open Google Maps 📍' },
      layerDark: { ar: 'تكتيكي معتم 🌌', en: 'Obsidian Dark 🌌' },
      layerEsri: { ar: 'تضاريس Esri 🌍', en: 'HD Terrain (Esri) 🌍' },
      layerGoogle: { ar: 'هجين جوجل 📡', en: 'Tactical Hybrid 📡' },
      mapTitle: { ar: 'خريطة الطوارئ التكتيكية الوطنية', en: 'National Tactical Emergency Map' },
    };
    return isArabic ? translations[key].ar : translations[key].en;
  };

  const getIncidentTypeName = (type: string) => {
    const types: Record<string, { ar: string; en: string }> = {
      fire: { ar: 'حريق طريق 🔥', en: 'Highway Fire 🔥' },
      collapsed_building: { ar: 'انهيار هيكلي 🏢', en: 'Structural Collapse 🏢' },
      traffic_accident: { ar: 'تصادم مركبات 🚗', en: 'Vehicle Collision 🚗' },
      flood: { ar: 'سيول وغمر مائي 🌊', en: 'Flood / Water Logging 🌊' },
      normal: { ar: 'حالة طبيعية 🟢', en: 'Normal Scene 🟢' },
    };
    return isArabic ? (types[type]?.ar || type) : (types[type]?.en || type);
  };

  // 1. Initialize Map Container
  useEffect(() => {
    if (!mapContainerRef.current || mapRef.current) return;

    const L = (window as any).L;
    if (!L) {
      console.error('[IncidentMap] Leaflet L is not loaded on window.');
      return;
    }

    // Default center of the Egypt highway response grid (Cairo coordinates)
    const initialCenter = [30.0500, 31.2400];
    const initialZoom = 8;

    const mapInstance = L.map(mapContainerRef.current, {
      center: initialCenter,
      zoom: initialZoom,
      maxZoom: 22, // Allow zooming in ultra close!
      zoomControl: false, // Customized position below
      attributionControl: false,
    });

    mapRef.current = mapInstance;

    // Add standard Zoom control to the bottom right
    L.control.zoom({ position: 'bottomright' }).addTo(mapInstance);

    // Initialize Tile Layers with upscale support for ultra zoom
    const darkLayer = L.tileLayer(
      'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png',
      { 
        maxZoom: 22,
        maxNativeZoom: 20
      }
    );

    const esriLayer = L.tileLayer(
      'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
      { 
        maxZoom: 22,
        maxNativeZoom: 19
      }
    );

    const googleLayer = L.tileLayer(
      'https://mt{s}.google.com/vt/lyrs=y&x={x}&y={y}&z={z}&scale=2',
      { 
        subdomains: ['0', '1', '2', '3'],
        maxZoom: 22,
        maxNativeZoom: 20
      }
    );

    layersRef.current = { dark: darkLayer, esri: esriLayer, google: googleLayer };

    // Default to Dark layer
    darkLayer.addTo(mapInstance);

    return () => {
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }
    };
  }, []);

  // 2. Handle Layer Switching
  const switchLayer = (type: 'dark' | 'esri' | 'google') => {
    const map = mapRef.current;
    if (!map) return;

    const { dark, esri, google } = layersRef.current;

    if (map.hasLayer(dark)) map.removeLayer(dark);
    if (map.hasLayer(esri)) map.removeLayer(esri);
    if (map.hasLayer(google)) map.removeLayer(google);

    if (type === 'dark') {
      dark.addTo(map);
    } else if (type === 'esri') {
      esri.addTo(map);
    } else {
      google.addTo(map);
    }
    setActiveLayer(type);
  };

  // 3. Render and Synchronize Pins
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const L = (window as any).L;
    if (!L) return;

    // Clear existing markers and circles
    markersRef.current.forEach((m) => map.removeLayer(m));
    markersRef.current = [];
    circlesRef.current.forEach((c) => map.removeLayer(c));
    circlesRef.current = [];

    // Filter out mock incidents if GPS is invalid (0,0)
    const validIncidents = incidents.filter(
      (inc) => inc.gps_lat !== 0 && inc.gps_lon !== 0
    );

    validIncidents.forEach((inc) => {
      // Choose pulsing color indicator based on severity tier
      let pulseClass = 'pulse-marker-green';
      let tierColor = '#10b981';
      if (inc.severity_tier === 'SEVERE') {
        pulseClass = 'pulse-marker-red';
        tierColor = '#ef4444';
      } else if (inc.severity_tier === 'MEDIUM') {
        pulseClass = 'pulse-marker-yellow';
        tierColor = '#f59e0b';
      }

      // Create Custom Pulsing Neon Marker with inner targeting core
      const customIcon = L.divIcon({
        className: 'custom-tactical-marker',
        html: `
          <div class="marker-container" style="color: ${tierColor};">
            <div class="marker-pulse ${pulseClass}"></div>
            <div class="marker-core" style="background: ${tierColor};"></div>
          </div>
        `,
        iconSize: [24, 24],
        iconAnchor: [12, 12],
        popupAnchor: [0, -12],
      });

      const marker = L.marker([inc.gps_lat, inc.gps_lon], { icon: customIcon });

      // Draw beautiful coverage zone circles around all incidents
      const baseCircle = L.circle([inc.gps_lat, inc.gps_lon], {
        color: tierColor,
        weight: 1,
        dashArray: '4, 8',
        fillColor: tierColor,
        fillOpacity: 0.03,
        radius: 600,
        interactive: false,
      }).addTo(map);
      circlesRef.current.push(baseCircle);

      // Draw glowing concentric scientific radar target rings around active emergency
      const isActive = activeIncident && inc.id === activeIncident.id;
      if (isActive) {
        // Core Locking Zone
        const innerRing = L.circle([inc.gps_lat, inc.gps_lon], {
          color: tierColor,
          weight: 1.5,
          fillColor: tierColor,
          fillOpacity: 0.08,
          radius: 300,
          interactive: false,
        }).addTo(map);
        circlesRef.current.push(innerRing);

        // Mid Tactical buffer boundary
        const middleRing = L.circle([inc.gps_lat, inc.gps_lon], {
          color: tierColor,
          weight: 1,
          dashArray: '5, 5',
          fillColor: 'transparent',
          radius: 1000,
          interactive: false,
        }).addTo(map);
        circlesRef.current.push(middleRing);

        // Wide alert coordination perimeter
        const outerRing = L.circle([inc.gps_lat, inc.gps_lon], {
          color: tierColor,
          weight: 0.5,
          dashArray: '3, 15',
          fillColor: 'transparent',
          radius: 2000,
          interactive: false,
        }).addTo(map);
        circlesRef.current.push(outerRing);
      }

      // Build Premium Custom Popup HTML with dynamic Egyptian localization,
      // base64 telemetry photo frame, and interactive inspect dispatch buttons
      const imageFrame = inc.image_base64
        ? `<div style="width:100%; height:120px; overflow:hidden; background:#07080c; border-bottom:1px solid rgba(255,255,255,0.08); display:flex; justify-content:center; align-items:center;">
             <img src="data:image/jpeg;base64,${inc.image_base64}" style="width:100%; height:100%; object-fit:cover;" />
           </div>`
        : `<div style="width:100%; height:75px; background:linear-gradient(135deg, #111322 0%, #161830 100%); border-bottom:1px solid rgba(255,255,255,0.08); display:flex; flex-direction:column; justify-content:center; align-items:center; color:rgba(255,255,255,0.3);">
             <span style="font-size:16px;">📸</span>
             <span style="font-size:9px; font-weight:800; letter-spacing:0.5px; margin-top:2px;">NO PHOTO AVAILABLE</span>
           </div>`;

      const popupContent = `
        <div style="background:#12131c; color:#ffffff; font-family:sans-serif; overflow:hidden; border-radius:18px;">
          ${imageFrame}
          <div style="padding:14px; display:flex; flex-direction:column; gap:8px;">
            <div style="display:flex; justify-content:space-between; align-items:center;">
              <span style="font-size:11px; font-weight:900; background:${tierColor}15; color:${tierColor}; border:1px solid ${tierColor}35; padding:3px 8px; border-radius:8px; text-transform:uppercase;">
                ${inc.severity_tier}
              </span>
              <span style="font-size:10px; color:rgba(255,255,255,0.4); font-weight:600;">
                ${new Date(inc.timestamp).toLocaleTimeString()}
              </span>
            </div>
            
            <div style="margin-top:2px;">
              <div style="font-size:9px; font-weight:800; color:rgba(255,255,255,0.3); text-transform:uppercase; letter-spacing:0.5px;">${t('type')}</div>
              <div style="font-size:13px; font-weight:900; color:#ffffff; margin-top:1px;">${getIncidentTypeName(inc.incident_type)}</div>
            </div>

            <div style="display:flex; flex-direction:column; gap:6px; margin-top:6px; border-top:1px solid rgba(255,255,255,0.06); padding-top:8px;">
              <button id="btn-popup-inspect-${inc.id}" style="width:100%; cursor:pointer; background:#5a43f5; hover:background:#6b56f8; color:#ffffff; border:none; padding:8px 10px; border-radius:10px; font-size:11px; font-weight:800; transition:all 0.15s ease;">
                ${t('inspectBtn')}
              </button>
              
              <a href="https://maps.google.com/?q=${inc.gps_lat},${inc.gps_lon}" target="_blank" style="text-align:center; text-decoration:none; display:inline-block; width:100%; color:rgba(255,255,255,0.6); border:1px solid rgba(255,255,255,0.08); padding:6px 10px; border-radius:10px; font-size:10px; font-weight:700; transition:all 0.15s ease;">
                ${t('gmaps')}
              </a>
            </div>
          </div>
        </div>
      `;

      marker.bindPopup(popupContent, {
        keepInView: true,
        closeButton: false,
      });

      // Hook up interactive telemetry buttons inside Leaflet dynamic popup structures
      marker.on('popupopen', () => {
        const btn = document.getElementById(`btn-popup-inspect-${inc.id}`);
        if (btn) {
          btn.onclick = () => {
            setActiveIncident(inc);
            marker.closePopup();
          };
        }
      });

      marker.addTo(map);
      markersRef.current.push(marker);
    });

  }, [incidents, activeIncident, isArabic]);

  // 4. Auto-Center Viewport on Active Incident Trigger
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !activeIncident) return;

    if (activeIncident.gps_lat !== 0 && activeIncident.gps_lon !== 0) {
      map.setView([activeIncident.gps_lat, activeIncident.gps_lon], 12, {
        animate: true,
        duration: 1.2,
      });
    }
  }, [activeIncident]);

  return (
    <div className="w-full h-full relative flex flex-col">
      {/* ── Layer Toggles Controller ── */}
      <div className="absolute top-4 left-4 z-[1000] flex gap-2">
        {/* Title pill */}
        <div className="hidden sm:flex items-center gap-2 bg-[#0d0e14]/90 backdrop-blur-md border border-borderGlass px-4.5 py-2.5 rounded-2xl">
          <MapPin className="w-4 h-4 text-primary animate-pulse" />
          <span className={`text-[11px] font-black tracking-wider uppercase text-white ${isArabic ? 'font-cairo' : ''}`}>
            {t('mapTitle')}
          </span>
        </div>
        
        {/* Theme layer toggle pills */}
        <div className="flex bg-[#0d0e14]/90 backdrop-blur-md border border-borderGlass p-1 rounded-2xl gap-1">
          <button
            onClick={() => switchLayer('dark')}
            className={`px-3 py-1.5 rounded-xl text-[10px] font-extrabold uppercase transition-all duration-200 cursor-pointer ${
              activeLayer === 'dark'
                ? 'bg-primary text-white shadow-lg shadow-primary/20'
                : 'text-textSecondary hover:text-white'
            }`}
          >
            {t('layerDark')}
          </button>
          <button
            onClick={() => switchLayer('esri')}
            className={`px-3 py-1.5 rounded-xl text-[10px] font-extrabold uppercase transition-all duration-200 cursor-pointer ${
              activeLayer === 'esri'
                ? 'bg-primary text-white shadow-lg shadow-primary/20'
                : 'text-textSecondary hover:text-white'
            }`}
          >
            {t('layerEsri')}
          </button>
          <button
            onClick={() => switchLayer('google')}
            className={`px-3 py-1.5 rounded-xl text-[10px] font-extrabold uppercase transition-all duration-200 cursor-pointer ${
              activeLayer === 'google'
                ? 'bg-primary text-white shadow-lg shadow-primary/20'
                : 'text-textSecondary hover:text-white'
            }`}
          >
            {t('layerGoogle')}
          </button>
        </div>
      </div>

      {/* ── Main Map Canvas div ── */}
      <div 
        ref={mapContainerRef} 
        id="tactical-incident-map"
        className="w-full flex-1 h-full z-10 bg-[#07070b]"
      />
    </div>
  );
};
