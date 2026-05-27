import React from 'react';
import { useAuth } from '../context/AuthContext';
import { useIncidents } from '../context/IncidentContext';
import { LogOut, Radio, Globe, AlertCircle, ShieldCheck } from 'lucide-react';

interface SidebarProps {
  isArabic: boolean;
  toggleLang: () => void;
  filterType: string | null;
  setFilterType: (type: string | null) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  isArabic,
  toggleLang,
  filterType,
  setFilterType,
}) => {
  const { username, logout } = useAuth();
  const { wsConnected, incidents } = useIncidents();

  const totalPending = incidents.filter((i) => i.status === 'PENDING').length;
  const totalResponding = incidents.filter((i) => i.status === 'RESPONDING').length;

  const t = (key: string) => {
    const translations: Record<string, { ar: string; en: string }> = {
      title: { ar: 'مراقب إنقاذ', en: 'Inqaz Dispatcher' },
      status: { ar: 'الوضع التشغيلي', en: 'OPERATIONAL' },
      wsConnected: { ar: 'متصل بالشبكة الحية', en: 'Live Feed Connected' },
      wsDisconnected: { ar: 'غير متصل بالبث', en: 'Feed Disconnected' },
      filterTitle: { ar: 'التحكم والتصفية', en: 'Dispatch Filters' },
      allIncidents: { ar: 'جميع البلاغات حية', en: 'All Incident Feeds' },
      pendingLabel: { ar: 'بلاغات معلقة', en: 'Pending Triage' },
      respondingLabel: { ar: 'قيد الاستجابة حالياً', en: 'Active Responders' },
      operatorBadge: { ar: 'ملازم أول', en: 'First Officer' },
      logout: { ar: 'تسجيل الخروج', en: 'Logout System' },
    };
    return isArabic ? translations[key].ar : translations[key].en;
  };

  return (
    <aside 
      dir={isArabic ? 'rtl' : 'ltr'}
      className="w-80 h-screen bg-[#07070a] border-r border-borderGlass flex flex-col justify-between p-6 shrink-0 relative font-sans"
    >
      <div className="space-y-8">
        {/* Header Title */}
        <div className="flex items-center gap-3">
          <div className="p-2.5 bg-primary/10 rounded-xl border border-primary/20 neon-border-cyan pulse-ripple">
            <Radio className="w-5 h-5 text-primary" />
          </div>
          <div>
            <h2 className={`font-black text-lg text-textPrimary tracking-tight uppercase ${isArabic ? 'font-cairo' : ''}`}>
              {t('title')}
            </h2>
            <div className="flex items-center gap-1.5 mt-0.5">
              <span className="w-1.5 h-1.5 rounded-full bg-[#10B981]"></span>
              <span className={`text-[10px] font-bold text-[#10B981] uppercase tracking-wider ${isArabic ? 'font-cairo' : ''}`}>
                {t('status')}
              </span>
            </div>
          </div>
        </div>

        {/* WebSocket Connection indicator */}
        <div 
          id="ws-indicator"
          className={`px-4 py-3 rounded-xl border text-[11px] font-bold tracking-wide flex items-center gap-3 ${
            wsConnected 
              ? 'bg-[#10B981]/5 border-[#10B981]/25 text-[#10B981]' 
              : 'bg-severe/5 border-severe/25 text-severe'
          }`}
        >

          <span className={`w-2 h-2 rounded-full ${wsConnected ? 'bg-[#10B981] animate-pulse' : 'bg-severe animate-ping'}`}></span>
          <span className={isArabic ? 'font-cairo' : ''}>
            {wsConnected ? t('wsConnected') : t('wsDisconnected')}
          </span>
        </div>

        {/* Filter Navigation list */}
        <div className="space-y-4">
          <h3 className={`text-[10px] font-bold uppercase tracking-wider text-textSecondary/40 px-2 ${isArabic ? 'font-cairo' : ''}`}>
            {t('filterTitle')}
          </h3>
          <nav className="space-y-2">
            <button
              onClick={() => setFilterType(null)}
              className={`w-full px-4 py-3 rounded-xl text-xs font-semibold flex items-center justify-between transition-all duration-200 ${
                filterType === null 
                  ? 'bg-primary/10 border border-primary/30 text-primary neon-border-cyan' 
                  : 'bg-transparent border border-transparent hover:bg-surfaceLight hover:border-borderGlass text-textSecondary'
              }`}
            >
              <span className={isArabic ? 'font-cairo' : ''}>{t('allIncidents')}</span>
              <span className="bg-surfaceLight text-textSecondary border border-borderGlass px-2 py-0.5 rounded-md text-[10px] font-bold">
                {incidents.length}
              </span>
            </button>

            <button
              onClick={() => setFilterType('PENDING')}
              className={`w-full px-4 py-3 rounded-xl text-xs font-semibold flex items-center justify-between transition-all duration-200 ${
                filterType === 'PENDING'
                  ? 'bg-severe/10 border border-severe/30 text-severe neon-border-red' 
                  : 'bg-transparent border border-transparent hover:bg-surfaceLight hover:border-borderGlass text-textSecondary'
              }`}
            >
              <div className="flex items-center gap-2">
                <AlertCircle className="w-3.5 h-3.5" />
                <span className={isArabic ? 'font-cairo' : ''}>{t('pendingLabel')}</span>
              </div>
              <span className="bg-severe/15 text-severe border border-severe/35 px-2 py-0.5 rounded-md text-[10px] font-bold">
                {totalPending}
              </span>
            </button>

            <button
              onClick={() => setFilterType('RESPONDING')}
              className={`w-full px-4 py-3 rounded-xl text-xs font-semibold flex items-center justify-between transition-all duration-200 ${
                filterType === 'RESPONDING'
                  ? 'bg-severeMedium/10 border border-severeMedium/30 text-severeMedium neon-border-amber' 
                  : 'bg-transparent border border-transparent hover:bg-surfaceLight hover:border-borderGlass text-textSecondary'
              }`}
            >
              <div className="flex items-center gap-2">
                <ShieldCheck className="w-3.5 h-3.5" />
                <span className={isArabic ? 'font-cairo' : ''}>{t('respondingLabel')}</span>
              </div>
              <span className="bg-severeMedium/15 text-severeMedium border border-severeMedium/35 px-2 py-0.5 rounded-md text-[10px] font-bold">
                {totalResponding}
              </span>
            </button>
          </nav>
        </div>
      </div>

      <div className="space-y-6 pt-6 border-t border-borderGlass">
        {/* Localization language toggle */}
        <button
          onClick={toggleLang}
          className="w-full bg-surfaceLight border border-borderGlass hover:border-primary/50 text-textSecondary hover:text-white px-4 py-3 rounded-xl text-xs font-semibold flex items-center justify-center gap-3 transition-colors duration-200"
        >
          <Globe className="w-4 h-4 text-primary" />
          <span className={isArabic ? 'font-cairo font-black' : ''}>
            {isArabic ? 'Switch to English' : 'تفعيل اللغة العربية'}
          </span>
        </button>

        {/* Profile Card and Logout */}
        <div className="flex items-center justify-between bg-surfaceLight border border-borderGlass px-4 py-3.5 rounded-xl">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-full bg-primary/20 border border-primary/30 flex items-center justify-center font-black text-primary text-sm uppercase">
              {username ? username.substring(0, 2) : 'OP'}
            </div>
            <div>
              <h4 className="text-xs font-bold text-textPrimary leading-tight">
                {username || 'Dispatcher'}
              </h4>
              <p className={`text-[9px] font-bold text-textSecondary mt-0.5 tracking-wider ${isArabic ? 'font-cairo' : ''}`}>
                {t('operatorBadge')}
              </p>
            </div>
          </div>
          <button
            onClick={logout}
            title={t('logout')}
            className="p-2 rounded-lg bg-black/40 hover:bg-severe/10 border border-borderGlass hover:border-severe/40 text-textSecondary hover:text-severe transition-all duration-200"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>
    </aside>
  );
};
