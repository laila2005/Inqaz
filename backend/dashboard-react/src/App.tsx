import { useState, useEffect } from 'react';
import { useAuth } from './context/AuthContext';
import { useIncidents } from './context/IncidentContext';
import { Login } from './components/Login';
import { Sidebar } from './components/Sidebar';
import { AnalyticsGrid } from './components/AnalyticsGrid';
import { IncidentTable } from './components/IncidentTable';
import { IncidentMap } from './components/IncidentMap';
import { IncidentDetailModal } from './components/IncidentDetailModal';
import { Clock } from 'lucide-react';

function App() {
  const { isAuthenticated } = useAuth();
  const { incidents, activeIncident, setActiveIncident } = useIncidents();

  // Global Localization state (Egyptian Arabic RTL vs English LTR)
  const [isArabic, setIsArabic] = useState<boolean>(() => {
    const saved = localStorage.getItem('inqaz_lang');
    return saved === 'ar';
  });

  const [currentTime, setCurrentTime] = useState<string>('');
  const [filterType, setFilterType] = useState<string | null>(null);

  // Digital operations clock update loop
  useEffect(() => {
    const updateTime = () => {
      const date = new Date();
      setCurrentTime(
        date.toLocaleTimeString(isArabic ? 'ar-EG' : 'en-US', {
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
        })
      );
    };

    updateTime();
    const interval = setInterval(updateTime, 1000);
    return () => clearInterval(interval);
  }, [isArabic]);

  const toggleLang = () => {
    setIsArabic((prev) => {
      const next = !prev;
      localStorage.setItem('inqaz_lang', next ? 'ar' : 'en');
      return next;
    });
  };

  const t = (key: string) => {
    const translations: Record<string, { ar: string; en: string }> = {
      headerTitle: { ar: 'مركز إدارة الأزمات والعمليات الأمنية', en: 'Crisis Management & Command Center' },
      headerSubtitle: { ar: 'بث الطوارئ الموحد لشبكة الطرق السريعة بمصر', en: 'Egypt Highway Unified Emergency Telemetry Grid' },
      severeAlert: { ar: 'انتباه: تم رصد بلاغ حرج نشط! اتخذ إجراء توجيه فوري.', en: 'ATTENTION: Active severe incident detected! Take immediate dispatch action.' },
    };
    return isArabic ? translations[key].ar : translations[key].en;
  };

  // If operator session is unauthenticated, redirect straight to login portal
  if (!isAuthenticated) {
    return <Login isArabic={isArabic} toggleLang={toggleLang} />;
  }

  const hasSeverePending = incidents.some((i) => i.severity_tier === 'SEVERE' && i.status === 'PENDING');

  return (
    <div 
      className="min-h-screen flex bg-[#060608] text-white font-sans overflow-hidden select-none"
      dir={isArabic ? 'rtl' : 'ltr'}
    >
      {/* ── Left Operational Sidebar ── */}
      <Sidebar
        isArabic={isArabic}
        toggleLang={toggleLang}
        filterType={filterType}
        setFilterType={setFilterType}
      />

      {/* ── Main Command Desk Panel ── */}
      <main className="flex-1 h-screen flex flex-col overflow-hidden p-6 gap-6 relative">
        {/* Decorative Grid effects */}
        <div className="absolute top-0 right-1/4 w-[500px] h-[500px] bg-primary/2 rounded-full filter blur-[120px] pointer-events-none"></div>

        {/* Live Warning banner if severe case is pending */}
        {hasSeverePending && (
          <div className="w-full bg-severe/10 border border-severe/35 text-severe px-5 py-3 rounded-2xl flex items-center gap-3 text-xs font-black pulse-ripple">
            <span className="w-2.5 h-2.5 rounded-full bg-severe animate-ping"></span>
            <span className={isArabic ? 'font-cairo' : ''}>{t('severeAlert')}</span>
          </div>
        )}

        {/* Global Operations Header */}
        <header className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 bg-surfaceLight/5 border border-borderGlass p-6 rounded-3xl">
          <div>
            <h1 className={`font-black text-xl text-textPrimary tracking-tight uppercase ${isArabic ? 'font-cairo' : ''}`}>
              {t('headerTitle')}
            </h1>
            <p className={`text-xs text-textSecondary mt-1 font-medium ${isArabic ? 'font-cairo' : ''}`}>
              {t('headerSubtitle')}
            </p>
          </div>
          
          {/* Digital Clock */}
          <div className="flex items-center gap-3 bg-black/40 border border-borderGlass px-4.5 py-2.5 rounded-2xl">
            <Clock className="w-4 h-4 text-primary opacity-60" />
            <span className="text-sm font-black text-white tracking-widest leading-none">
              {currentTime}
            </span>
          </div>
        </header>

        {/* Live analytics status grid */}
        <AnalyticsGrid isArabic={isArabic} />

        {/* Main Content Grid: Map + Table Split Panel */}
        <div className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-12 gap-6 overflow-hidden">
          {/* Tactical Map Container Card */}
          <div className="lg:col-span-7 bg-[#11131c]/40 border border-borderGlass rounded-3xl overflow-hidden flex flex-col h-full relative shadow-lg shadow-black/40">
            <IncidentMap isArabic={isArabic} />
          </div>

          {/* Incident scrolling table feed Card */}
          <div className="lg:col-span-5 bg-[#11131c]/40 border border-borderGlass rounded-3xl overflow-hidden flex flex-col h-full shadow-lg shadow-black/40">
            <div className="flex-1 min-h-0 overflow-y-auto">
              <IncidentTable isArabic={isArabic} filterType={filterType} />
            </div>
          </div>
        </div>
      </main>

      {/* ── Incident Detail Modal Sheets ── */}
      {activeIncident && (
        <IncidentDetailModal
          isArabic={isArabic}
          onClose={() => setActiveIncident(null)}
        />
      )}
    </div>
  );
}

export default App;
