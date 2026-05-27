import React, { useState, useEffect, useRef } from 'react';
import { useIncidents } from '../context/IncidentContext';
import { X, Navigation, Send, Activity, User, ShieldAlert } from 'lucide-react';

interface IncidentDetailModalProps {
  isArabic: boolean;
  onClose: () => void;
}

interface HospitalDetails {
  hospitalName: string;
  govRegion: string;
  distance: string;
  etaMin: number;
  routingDirections: string;
  hospitalLat: number;
  hospitalLon: number;
}

// ── Egypt University Medical Centers Registry ─────────────────────────────────
const EGYPT_HOSPITALS = [
  {
    name: { en: 'Kasr El Aini University Hospital', ar: 'مستشفى قصر العيني الجامعي' },
    lat: 30.0305,
    lon: 31.2269,
    governorate: { en: 'Cairo / Giza Region', ar: 'إقليم القاهرة الكبرى والجيزة' },
    route: {
      en: 'Head south on Ring Road towards Kasr El Aini branch. ETA holds fast at average speeds.',
      ar: 'اسلك الطريق الدائري جنوباً باتجاه منزل قصر العيني. زمن الوصول متوقع وثابت.'
    }
  },
  {
    name: { en: 'El Demerdash University Hospital', ar: 'مستشفيات عين شمس (الدمرداش)' },
    lat: 30.0718,
    lon: 31.2758,
    governorate: { en: 'East Cairo Region', ar: 'منطقة شرق القاهرة' },
    route: {
      en: 'Take October 6 Bridge eastwards exiting directly into Abbassia. Expect minor urban traffic delays.',
      ar: 'اسلك كوبري 6 أكتوبر شرقاً مخرج العباسية. قد تواجه بعض الكثافات المرورية.'
    }
  },
  {
    name: { en: 'Asyut University Medical Center', ar: 'مستشفى أسيوط الجامعي الرئيسي' },
    lat: 27.1852,
    lon: 31.1714,
    governorate: { en: 'Upper Egypt Region', ar: 'منطقة أسيوط والصعيد' },
    route: {
      en: 'Follow Eastern Desert Highway north directly connecting to Asyut ring intersection.',
      ar: 'اتبع طريق الصعيد الصحراوي الشرقي شمالاً نحو وصلة أسيوط الدائرية.'
    }
  },
  {
    name: { en: 'Alexandria Main University Hospital', ar: 'المستشفى الرئيسي الجامعي بالإسكندرية' },
    lat: 31.2001,
    lon: 29.9149,
    governorate: { en: 'Alexandria & Delta Region', ar: 'إقليم الإسكندرية والوجه البحري' },
    route: {
      en: 'Take Cairo-Alexandria Desert Road heading west entering Alexandria from Smuha axis.',
      ar: 'سير عبر طريق الإسكندرية الصحراوي غرباً والدخول من محور سموحة.'
    }
  }
];

// ── Skeletal Drawing Mappings ────────────────────────────────────────────────
const SKELETON_CONNECTIONS = [
  ['head', 'neck'],
  ['neck', 'pelvis'],
  ['neck', 'r_shoulder'],
  ['r_shoulder', 'r_elbow'],
  ['r_elbow', 'r_wrist'],
  ['neck', 'l_shoulder'],
  ['l_shoulder', 'l_elbow'],
  ['l_elbow', 'l_wrist'],
  ['pelvis', 'r_hip'],
  ['r_hip', 'r_knee'],
  ['r_knee', 'r_ankle'],
  ['pelvis', 'l_hip'],
  ['l_hip', 'l_knee'],
  ['l_knee', 'l_ankle']
];

const POSE_KEYPOINTS_MAP: Record<string, { joints: { name: string; x: number; y: number }[]; box: { xMin: number; yMin: number; width: number; height: number } }> = {
  'lying': {
    joints: [
      { name: 'head', x: 40, y: 112 },
      { name: 'neck', x: 65, y: 112 },
      { name: 'pelvis', x: 130, y: 112 },
      { name: 'r_shoulder', x: 65, y: 95 },
      { name: 'l_shoulder', x: 65, y: 129 },
      { name: 'r_elbow', x: 85, y: 90 },
      { name: 'l_elbow', x: 85, y: 134 },
      { name: 'r_wrist', x: 105, y: 88 },
      { name: 'l_wrist', x: 105, y: 136 },
      { name: 'r_hip', x: 130, y: 98 },
      { name: 'l_hip', x: 130, y: 126 },
      { name: 'r_knee', x: 165, y: 96 },
      { name: 'l_knee', x: 165, y: 128 },
      { name: 'r_ankle', x: 195, y: 98 },
      { name: 'l_ankle', x: 195, y: 126 }
    ],
    box: { xMin: 25, yMin: 75, width: 185, height: 75 }
  },
  'bent': {
    joints: [
      { name: 'head', x: 80, y: 85 },
      { name: 'neck', x: 95, y: 100 },
      { name: 'pelvis', x: 140, y: 125 },
      { name: 'r_shoulder', x: 95, y: 85 },
      { name: 'l_shoulder', x: 95, y: 115 },
      { name: 'r_elbow', x: 90, y: 110 },
      { name: 'l_elbow', x: 100, y: 130 },
      { name: 'r_wrist', x: 85, y: 135 },
      { name: 'l_wrist', x: 105, y: 150 },
      { name: 'r_hip', x: 135, y: 115 },
      { name: 'l_hip', x: 145, y: 135 },
      { name: 'r_knee', x: 135, y: 170 },
      { name: 'l_knee', x: 140, y: 175 },
      { name: 'r_ankle', x: 145, y: 210 },
      { name: 'l_ankle', x: 150, y: 212 }
    ],
    box: { xMin: 65, yMin: 65, width: 100, height: 160 }
  },
  'sitting': {
    joints: [
      { name: 'head', x: 112, y: 55 },
      { name: 'neck', x: 112, y: 75 },
      { name: 'pelvis', x: 112, y: 140 },
      { name: 'r_shoulder', x: 95, y: 80 },
      { name: 'l_shoulder', x: 129, y: 80 },
      { name: 'r_elbow', x: 90, y: 110 },
      { name: 'l_elbow', x: 134, y: 110 },
      { name: 'r_wrist', x: 95, y: 135 },
      { name: 'l_wrist', x: 129, y: 135 },
      { name: 'r_hip', x: 98, y: 140 },
      { name: 'l_hip', x: 126, y: 140 },
      { name: 'r_knee', x: 155, y: 155 },
      { name: 'l_knee', x: 155, y: 170 },
      { name: 'r_ankle', x: 195, y: 165 },
      { name: 'l_ankle', x: 195, y: 185 }
    ],
    box: { xMin: 75, yMin: 40, width: 135, height: 160 }
  },
  'kneeling': {
    joints: [
      { name: 'head', x: 112, y: 80 },
      { name: 'neck', x: 112, y: 100 },
      { name: 'pelvis', x: 112, y: 155 },
      { name: 'r_shoulder', x: 95, y: 105 },
      { name: 'l_shoulder', x: 129, y: 105 },
      { name: 'r_elbow', x: 90, y: 130 },
      { name: 'l_elbow', x: 134, y: 130 },
      { name: 'r_wrist', x: 92, y: 155 },
      { name: 'l_wrist', x: 132, y: 155 },
      { name: 'r_hip', x: 98, y: 155 },
      { name: 'l_hip', x: 126, y: 155 },
      { name: 'r_knee', x: 140, y: 190 },
      { name: 'l_knee', x: 140, y: 190 },
      { name: 'r_ankle', x: 105, y: 200 },
      { name: 'l_ankle', x: 105, y: 200 }
    ],
    box: { xMin: 80, yMin: 65, width: 75, height: 145 }
  },
  'upright': {
    joints: [
      { name: 'head', x: 112, y: 35 },
      { name: 'neck', x: 112, y: 60 },
      { name: 'pelvis', x: 112, y: 125 },
      { name: 'r_shoulder', x: 92, y: 65 },
      { name: 'l_shoulder', x: 132, y: 65 },
      { name: 'r_elbow', x: 85, y: 95 },
      { name: 'l_elbow', x: 139, y: 95 },
      { name: 'r_wrist', x: 80, y: 125 },
      { name: 'l_wrist', x: 144, y: 125 },
      { name: 'r_hip', x: 98, y: 125 },
      { name: 'l_hip', x: 126, y: 125 },
      { name: 'r_knee', x: 98, y: 170 },
      { name: 'l_knee', x: 126, y: 170 },
      { name: 'r_ankle', x: 98, y: 210 },
      { name: 'l_ankle', x: 126, y: 210 }
    ],
    box: { xMin: 70, yMin: 20, width: 85, height: 200 }
  }
};

export const IncidentDetailModal: React.FC<IncidentDetailModalProps> = ({ isArabic, onClose }) => {
  const { activeIncident, updateIncidentStatus, addIncidentNotes } = useIncidents();
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  const [timeline, setTimeline] = useState<any[]>([]);
  const [selectedStatus, setSelectedStatus] = useState(activeIncident?.status || 'PENDING');
  const [noteText, setNoteText] = useState('');
  const [isUpdatingStatus, setIsUpdatingStatus] = useState(false);
  const [isAddingNote, setIsAddingNote] = useState(false);

  // ── Hospital Routing states ────────────────────────────────────────────────
  const [hospitalInfo, setHospitalInfo] = useState<HospitalDetails | null>(null);
  const [isOSRMReady, setIsOSRMReady] = useState(false);

  useEffect(() => {
    if (!activeIncident) return;

    setSelectedStatus(activeIncident.status);
    setNoteText(activeIncident.resolution_notes || '');
    setHospitalInfo(null);
    setIsOSRMReady(false);

    // 1. Fetch Timeline Log from API
    fetchIncidentTimeline();

    // 2. Perform Haversine Hospital Calculation
    const haversineHospital = calculateHaversineHospital(activeIncident.gps_lat, activeIncident.gps_lon);
    if (haversineHospital) {
      setHospitalInfo(haversineHospital);
      // 3. Proactively trigger progressive OSRM Driving upgrade
      triggerOSRMUpgrade(activeIncident.gps_lat, activeIncident.gps_lon, haversineHospital);
    }
  }, [activeIncident]);

  useEffect(() => {
    // 4. Render Skeletal Overlays onto Canvas
    if (canvasRef.current && activeIncident) {
      drawSkeleton();
    }
  }, [activeIncident, canvasRef.current]);

  const fetchIncidentTimeline = async () => {
    try {
      const response = await fetch(`/api/v1/dashboard/incidents/${activeIncident?.id}`);
      if (response.ok) {
        const data = await response.json();
        setTimeline(data.activity_log || []);
      }
    } catch (_) {}
  };

  // ── Distance calculations ──────────────────────────────────────────────────
  const calculateDistance = (lat1: number, lon1: number, lat2: number, lon2: number) => {
    const R = 6371; // Earth radius
    const dLat = (lat2 - lat1) * Math.PI / 180;
    const dLon = (lon2 - lon1) * Math.PI / 180;
    const a =
      Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) *
      Math.sin(dLon / 2) * Math.sin(dLon / 2);
    const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
    return R * c;
  };

  const calculateHaversineHospital = (lat: number, lon: number): HospitalDetails | null => {
    let nearest = null;
    let minDistance = Infinity;

    for (const h of EGYPT_HOSPITALS) {
      const dist = calculateDistance(lat, lon, h.lat, h.lon);
      if (dist < minDistance) {
        minDistance = dist;
        nearest = h;
      }
    }

    if (!nearest) return null;

    const avgSpeedKmh = 60;
    const travelTimeHours = minDistance / avgSpeedKmh;
    const travelTimeMinutes = Math.max(Math.round(travelTimeHours * 60), 4);

    return {
      hospitalName: isArabic ? nearest.name.ar : nearest.name.en,
      govRegion: isArabic ? nearest.governorate.ar : nearest.governorate.en,
      distance: minDistance.toFixed(1),
      etaMin: travelTimeMinutes,
      routingDirections: isArabic ? nearest.route.ar : nearest.route.en,
      hospitalLat: nearest.lat,
      hospitalLon: nearest.lon
    };
  };

  const triggerOSRMUpgrade = async (lat: number, lon: number, initial: HospitalDetails) => {
    try {
      const url = `https://router.project-osrm.org/route/v1/driving/${lon},${lat};${initial.hospitalLon},${initial.hospitalLat}?overview=full&geometries=geojson`;
      const response = await fetch(url);
      if (response.ok) {
        const data = await response.json();
        if (data.code === 'Ok' && data.routes && data.routes.length > 0) {
          const route = data.routes[0];
          const distKm = route.distance / 1000;
          const durationMins = Math.max(Math.round(route.duration / 60), 2);
          
          setHospitalInfo((prev) => {
            if (!prev) return prev;
            return {
              ...prev,
              distance: distKm.toFixed(1),
              etaMin: durationMins,
            };
          });
          setIsOSRMReady(true);
        }
      }
    } catch (_) {}
  };

  // ── Canvas Skeletal Drawer ─────────────────────────────────────────────────
  const drawSkeleton = () => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    canvas.width = 224;
    canvas.height = 224;
    ctx.clearRect(0, 0, 224, 224);

    const poseClass = activeIncident?.incident_type || 'upright';
    const skeletonData = POSE_KEYPOINTS_MAP[poseClass] || POSE_KEYPOINTS_MAP['upright'];

    // 1. Draw Bounding Box (neon red dashed)
    ctx.strokeStyle = '#ef4444';
    ctx.lineWidth = 1.5;
    ctx.setLineDash([4, 4]);
    const box = skeletonData.box;
    ctx.strokeRect(box.xMin, box.yMin, box.width, box.height);

    ctx.fillStyle = '#ef4444';
    ctx.font = '8px monospace';
    ctx.setLineDash([]);
    ctx.fillText(`AI TARGET: ${poseClass.toUpperCase()}`, box.xMin + 4, box.yMin + 12);

    // 2. Draw Bones
    ctx.strokeStyle = '#10b981'; // Glowing Green
    ctx.lineWidth = 3;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';

    SKELETON_CONNECTIONS.forEach(([j1, j2]) => {
      const joint1 = skeletonData.joints.find((j) => j.name === j1);
      const joint2 = skeletonData.joints.find((j) => j.name === j2);
      if (joint1 && joint2) {
        ctx.beginPath();
        ctx.moveTo(joint1.x, joint1.y);
        ctx.lineTo(joint2.x, joint2.y);
        ctx.stroke();
      }
    });

    // 3. Draw Joints
    skeletonData.joints.forEach((joint) => {
      ctx.beginPath();
      ctx.arc(joint.x, joint.y, 4, 0, 2 * Math.PI);
      ctx.fillStyle = '#22d3ee'; // Glowing Cyan
      ctx.fill();
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 1;
      ctx.stroke();
    });
  };

  // ── Dispatch Actions ───────────────────────────────────────────────────────
  const handleStatusChange = async (status: string) => {
    if (!activeIncident) return;
    setIsUpdatingStatus(true);
    const success = await updateIncidentStatus(activeIncident.id, status);
    setIsUpdatingStatus(false);
    if (success) {
      setSelectedStatus(status);
      fetchIncidentTimeline();
    }
  };

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeIncident || !noteText) return;
    setIsAddingNote(true);
    const success = await addIncidentNotes(activeIncident.id, noteText);
    setIsAddingNote(false);
    if (success) {
      fetchIncidentTimeline();
    }
  };

  if (!activeIncident) return null;

  const t = (key: string) => {
    const translations: Record<string, { ar: string; en: string }> = {
      close: { ar: 'إغلاق نافذة المعاينة', en: 'Close Details Window' },
      detailsTitle: { ar: 'معاينة البلاغ النشط', en: 'Live Dispatch Summary' },
      triTitle: { ar: 'فرز حالات الطوارئ (MCI Triage)', en: 'MCI Triage Distribution' },
      routingTitle: { ar: 'محاكاة توجيه سيارات الإسعاف', en: 'GPS Hospital ETA Router' },
      hospLabel: { ar: 'المستشفى الأقرب:', en: 'Nearest Medical Hub:' },
      distLabel: { ar: 'مسافة القيادة:', en: 'Driving Distance:' },
      etaLabel: { ar: 'زمن الطوارئ المتوقع:', en: 'Estimated Transit ETA:' },
      dirLabel: { ar: 'المسار والتوجيهات:', en: 'Operational Highway Route:' },
      actionTitle: { ar: 'لوحة التحكم والفرز', en: 'Dispatch Decision Center' },
      notesLabel: { ar: 'ملاحظات وتفاصيل التصفية', en: 'Operator Resolution Notes' },
      notesPlaceholder: { ar: 'اكتب ملاحظات التوجيه أو الاستجابة بالموقع هنا...', en: 'Record dispatch details or on-site logs here...' },
      saveNote: { ar: 'حفظ الملاحظة الآمنة', en: 'Record Note' },
      timelineTitle: { ar: 'جدول الأنشطة والتدخل التشغيلي', en: 'Operational Activity Timeline' },
      noLogs: { ar: 'لا توجد أنشطة مسجلة بعد لهذا البلاغ.', en: 'No operations timeline records logged yet.' }
    };
    return isArabic ? translations[key].ar : translations[key].en;
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
      <div 
        dir={isArabic ? 'rtl' : 'ltr'}
        className="w-full max-w-5xl h-[85vh] glass-panel border border-borderGlass rounded-3xl flex flex-col overflow-hidden font-sans relative"
      >
        {/* Header bar */}
        <div className="px-6 py-4 border-b border-borderGlass flex items-center justify-between bg-black/20">
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-severe/10 rounded-xl border border-severe/20 pulse-ripple">
              <ShieldAlert className="w-5 h-5 text-severe" />
            </div>
            <div>
              <h2 className={`font-black text-sm text-textPrimary tracking-tight ${isArabic ? 'font-cairo' : ''}`}>
                {t('detailsTitle')} — {activeIncident.id.substring(0, 8)}
              </h2>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-xl bg-surfaceLight hover:bg-severe/10 border border-borderGlass hover:border-severe/40 text-textSecondary hover:text-severe transition-all duration-200"
          >
            <X className="w-4.5 h-4.5" />
          </button>
        </div>

        {/* Modal body */}
        <div className="flex-1 flex flex-col lg:flex-row overflow-hidden divide-y lg:divide-y-0 lg:divide-x lg:divide-borderGlass">
          
          {/* Left panel: Snapshot image and Triage cards */}
          <div className="lg:w-1/2 p-6 flex flex-col gap-6 overflow-y-auto">
            {/* Snapshot image container */}
            <div className="relative aspect-video bg-black/40 rounded-2xl border border-borderGlass overflow-hidden flex items-center justify-center">
              {activeIncident.image_base64 ? (
                <>
                  <img
                    src={`data:image/jpeg;base64,${activeIncident.image_base64}`}
                    alt="Telemetry snapshot"
                    className="w-full h-full object-cover"
                  />
                  {/* Canvas skeletal overlay */}
                  <canvas
                    ref={canvasRef}
                    className="absolute inset-0 w-full h-full object-contain pointer-events-none"
                  />
                </>
              ) : (
                <div className="text-center p-8">
                  <Activity className="w-12 h-12 text-textSecondary/20 mx-auto mb-4" />
                  <p className="text-xs text-textSecondary font-semibold">
                    No image snapshot uploaded. Resilient coordinate telemetry.
                  </p>
                </div>
              )}
            </div>

            {/* MCI Triage Breakdown cards */}
            <div className="space-y-3">
              <h3 className={`text-[10px] font-bold uppercase tracking-wider text-textSecondary/40 ${isArabic ? 'font-cairo' : ''}`}>
                {t('triTitle')}
              </h3>
              <div className="grid grid-cols-4 gap-4">
                <div className="glass-card p-3 rounded-xl border border-severe/10 text-center">
                  <span className="text-[10px] text-severe font-bold block uppercase tracking-wider">RED</span>
                  <span className="text-xl font-black text-white mt-1 block">
                    {activeIncident.mci_triage?.red || 0}
                  </span>
                </div>
                <div className="glass-card p-3 rounded-xl border border-severeMedium/10 text-center">
                  <span className="text-[10px] text-severeMedium font-bold block uppercase tracking-wider">YELLOW</span>
                  <span className="text-xl font-black text-white mt-1 block">
                    {activeIncident.mci_triage?.yellow || 0}
                  </span>
                </div>
                <div className="glass-card p-3 rounded-xl border border-[#10B981]/10 text-center">
                  <span className="text-[10px] text-[#10B981] font-bold block uppercase tracking-wider">GREEN</span>
                  <span className="text-xl font-black text-white mt-1 block">
                    {activeIncident.mci_triage?.green || 0}
                  </span>
                </div>
                <div className="glass-card p-3 rounded-xl border border-white/5 text-center">
                  <span className="text-[10px] text-textSecondary font-bold block uppercase tracking-wider">BLACK</span>
                  <span className="text-xl font-black text-white mt-1 block">
                    {activeIncident.mci_triage?.black || 0}
                  </span>
                </div>
              </div>
            </div>

            {/* GPS Hospital Routing */}
            {hospitalInfo && (
              <div className="glass-card p-5 rounded-2xl border border-borderGlass relative overflow-hidden">
                <div className="flex items-center gap-2 mb-4">
                  <Navigation className="w-4 h-4 text-primary" />
                  <h4 className={`text-xs font-bold text-textPrimary uppercase tracking-wider ${isArabic ? 'font-cairo' : ''}`}>
                    {t('routingTitle')}
                  </h4>
                </div>
                <div className="space-y-3.5 text-xs">
                  <div className="flex justify-between items-baseline py-1 border-b border-borderGlass/30">
                    <span className="text-textSecondary font-semibold">{t('hospLabel')}</span>
                    <span className="text-white font-extrabold">{hospitalInfo.hospitalName}</span>
                  </div>
                  <div className="flex justify-between items-baseline py-1 border-b border-borderGlass/30">
                    <span className="text-textSecondary font-semibold">{t('distLabel')}</span>
                    <span className="text-white font-extrabold">{hospitalInfo.distance} km</span>
                  </div>
                  <div className="flex justify-between items-center py-1 border-b border-borderGlass/30">
                    <span className="text-textSecondary font-semibold">{t('etaLabel')}</span>
                    <div className="flex items-center gap-2">
                      <span className="text-severeMedium font-black">⏱️ {hospitalInfo.etaMin} mins</span>
                      {isOSRMReady && (
                        <span className="bg-[#10B981]/15 text-[#10B981] border border-[#10B981]/35 px-1.5 py-0.5 rounded text-[8px] font-bold uppercase">
                          Real Road (OSRM)
                        </span>
                      )}
                    </div>
                  </div>
                  <div className="pt-1.5">
                    <span className="text-textSecondary font-semibold block mb-1">{t('dirLabel')}</span>
                    <p className="text-[10px] text-white leading-relaxed bg-black/30 p-3 rounded-lg border border-borderGlass/30">
                      {hospitalInfo.routingDirections}
                    </p>
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* Right panel: Controls and Timeline */}
          <div className="lg:w-1/2 p-6 flex flex-col gap-6 overflow-y-auto">
            {/* Status change actions */}
            <div className="space-y-3">
              <h3 className={`text-[10px] font-bold uppercase tracking-wider text-textSecondary/40 ${isArabic ? 'font-cairo' : ''}`}>
                {t('actionTitle')}
              </h3>
              <div className="grid grid-cols-3 gap-3">
                {['RESPONDING', 'RESOLVED', 'DISMISSED'].map((status) => (
                  <button
                    key={status}
                    onClick={() => handleStatusChange(status)}
                    disabled={isUpdatingStatus}
                    className={`py-3.5 rounded-xl text-[10px] font-black tracking-wide uppercase transition-all duration-200 border ${
                      selectedStatus === status
                        ? status === 'RESPONDING'
                          ? 'bg-severeMedium/10 border-severeMedium/40 text-severeMedium neon-border-amber'
                          : status === 'RESOLVED'
                            ? 'bg-[#10B981]/10 border-[#10B981]/40 text-[#10B981] neon-border-cyan'
                            : 'bg-surfaceLight border-borderGlass hover:bg-surfaceLight/50 text-textSecondary'
                        : 'bg-transparent border-borderGlass hover:bg-surfaceLight text-textSecondary'
                    }`}
                  >
                    {status}
                  </button>
                ))}
              </div>
            </div>

            {/* Note submit form */}
            <form onSubmit={handleAddNote} className="space-y-3">
              <label className={`text-[10px] font-bold uppercase tracking-wider text-textSecondary/40 ${isArabic ? 'font-cairo' : ''}`}>
                {t('notesLabel')}
              </label>
              <div className="relative">
                <textarea
                  value={noteText}
                  onChange={(e) => setNoteText(e.target.value)}
                  placeholder={t('notesPlaceholder')}
                  disabled={isAddingNote}
                  className="w-full bg-black/40 border border-borderGlass hover:border-primary/40 focus:border-primary focus:ring-1 focus:ring-primary rounded-2xl p-4 text-xs text-white placeholder-textSecondary/50 outline-none min-h-[90px] transition-all duration-200"
                />
                <button
                  type="submit"
                  disabled={isAddingNote}
                  className="absolute bottom-4 right-4 p-2.5 rounded-xl bg-primary text-black hover:bg-primary/90 transition-colors duration-150 border border-primary/20"
                >
                  <Send className="w-3.5 h-3.5" />
                </button>
              </div>
            </form>

            {/* Operational timelines */}
            <div className="space-y-4 flex-1">
              <h3 className={`text-[10px] font-bold uppercase tracking-wider text-textSecondary/40 ${isArabic ? 'font-cairo' : ''}`}>
                {t('timelineTitle')}
              </h3>
              {timeline.length === 0 ? (
                <div className="py-8 text-center border border-dashed border-borderGlass rounded-2xl bg-black/10">
                  <p className="text-[10px] text-textSecondary font-semibold">
                    {t('noLogs')}
                  </p>
                </div>
              ) : (
                <div className="space-y-3 pl-3 border-l border-borderGlass/50">
                  {timeline.map((log) => (
                    <div key={log.id} className="relative pl-6">
                      {/* Timeline dot */}
                      <span className="absolute -left-[27.5px] top-1.5 w-2.5 h-2.5 rounded-full bg-primary border-2 border-background"></span>
                      <div className="bg-surfaceLight/5 p-3 rounded-xl border border-borderGlass/20">
                        <div className="flex justify-between items-center mb-1">
                          <span className="text-[10px] text-primary font-bold tracking-wide uppercase flex items-center gap-1">
                            <User className="w-3 h-3" />
                            {log.operator}
                          </span>
                          <span className="text-[9px] text-textSecondary/40 font-bold">
                            {new Date(log.timestamp).toLocaleTimeString()}
                          </span>
                        </div>
                        <p className="text-[11px] text-textSecondary leading-normal">
                          {log.action}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
