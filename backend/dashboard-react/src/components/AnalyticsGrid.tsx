import React from 'react';
import { useIncidents } from '../context/IncidentContext';
import { Activity, ShieldAlert, Clock, Bell, BellOff, CheckCircle } from 'lucide-react';

interface AnalyticsGridProps {
  isArabic: boolean;
}

export const AnalyticsGrid: React.FC<AnalyticsGridProps> = ({ isArabic }) => {
  const { analytics, isMuted, toggleMute } = useIncidents();

  const t = (key: string) => {
    const translations: Record<string, { ar: string; en: string }> = {
      card1Title: { ar: 'إجمالي البلاغات النشطة', en: 'Total Active Incidents' },
      card2Title: { ar: 'الحالات الحرجة والخطيرة', en: 'Critical Severe Incidents' },
      card3Title: { ar: 'بلاغات قيد الفحص والتوجيه', en: 'Pending Dispatch units' },
      card4Title: { ar: 'معدل سرعة الاستجابة', en: 'Avg Response Index' },
      card4Unit: { ar: 'دقيقة', en: 'mins' },
      sirenTitle: { ar: 'جرس الإنذار الصوتي بالـ AI', en: 'AI Telemetry Audio Siren' },
      sirenMuted: { ar: 'الإنذار الصامت مفعل', en: 'Alarm Siren Muted' },
      sirenActive: { ar: 'بث الإنذار الصوتي نشط', en: 'Alarm Siren Active' },
    };
    return isArabic ? translations[key].ar : translations[key].en;
  };

  const formatNumber = (num: number | undefined) => {
    if (num === undefined) return '-';
    return num.toLocaleString(isArabic ? 'ar-EG' : 'en-US');
  };

  return (
    <div 
      dir={isArabic ? 'rtl' : 'ltr'}
      className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-6 font-sans"
    >
      {/* KPI Card 1: Total incidents */}
      <div className="glass-card p-5 rounded-2xl flex items-center gap-4 relative overflow-hidden">
        <div className="absolute top-0 right-0 w-24 h-24 bg-primary/5 rounded-full filter blur-xl"></div>
        <div className="p-3 bg-primary/10 rounded-xl border border-primary/20">
          <Activity className="w-6 h-6 text-primary" />
        </div>
        <div>
          <p className={`text-[10px] font-bold text-textSecondary uppercase tracking-wider ${isArabic ? 'font-cairo' : ''}`}>
            {t('card1Title')}
          </p>
          <h3 className="text-2xl font-black text-white mt-1 leading-tight">
            {formatNumber(analytics?.total_incidents)}
          </h3>
        </div>
      </div>

      {/* KPI Card 2: Severe incidents */}
      <div className="glass-card p-5 rounded-2xl flex items-center gap-4 relative overflow-hidden">
        <div className="absolute top-0 right-0 w-24 h-24 bg-severe/5 rounded-full filter blur-xl"></div>
        <div className={`p-3 bg-severe/10 rounded-xl border border-severe/20 ${(analytics?.severe_count || 0) > 0 ? 'neon-border-red pulse-ripple' : ''}`}>
          <ShieldAlert className="w-6 h-6 text-severe" />
        </div>
        <div>
          <p className={`text-[10px] font-bold text-textSecondary uppercase tracking-wider ${isArabic ? 'font-cairo' : ''}`}>
            {t('card2Title')}
          </p>
          <h3 className={`text-2xl font-black mt-1 leading-tight ${
            (analytics?.severe_count || 0) > 0 ? 'text-severe animate-pulse' : 'text-white'
          }`}>
            {formatNumber(analytics?.severe_count)}
          </h3>
        </div>
      </div>

      {/* KPI Card 3: Pending Dispatches */}
      <div className="glass-card p-5 rounded-2xl flex items-center gap-4 relative overflow-hidden">
        <div className="absolute top-0 right-0 w-24 h-24 bg-severeMedium/5 rounded-full filter blur-xl"></div>
        <div className="p-3 bg-severeMedium/10 rounded-xl border border-severeMedium/20">
          <Clock className="w-6 h-6 text-severeMedium" />
        </div>
        <div>
          <p className={`text-[10px] font-bold text-textSecondary uppercase tracking-wider ${isArabic ? 'font-cairo' : ''}`}>
            {t('card3Title')}
          </p>
          <h3 className="text-2xl font-black text-white mt-1 leading-tight">
            {formatNumber(analytics?.pending_dispatch)}
          </h3>
        </div>
      </div>

      {/* KPI Card 4: Avg Response Index */}
      <div className="glass-card p-5 rounded-2xl flex items-center gap-4 relative overflow-hidden">
        <div className="absolute top-0 right-0 w-24 h-24 bg-[#10B981]/5 rounded-full filter blur-xl"></div>
        <div className="p-3 bg-[#10B981]/10 rounded-xl border border-[#10B981]/20">
          <CheckCircle className="w-6 h-6 text-[#10B981]" />
        </div>
        <div>
          <p className={`text-[10px] font-bold text-textSecondary uppercase tracking-wider ${isArabic ? 'font-cairo' : ''}`}>
            {t('card4Title')}
          </p>
          <h3 className="text-2xl font-black text-white mt-1 leading-tight flex items-baseline gap-1">
            {formatNumber(analytics?.average_response_time_mins)}
            <span className="text-[10px] font-bold text-textSecondary">
              {t('card4Unit')}
            </span>
          </h3>
        </div>
      </div>

      {/* Audio Siren synthesise toggle */}
      <button
        onClick={toggleMute}
        className={`glass-card p-5 rounded-2xl flex items-center gap-4 transition-all duration-200 text-right ${
          isMuted 
            ? 'border-severe/20 hover:border-severe/40' 
            : 'border-primary/25 hover:border-primary/50'
        }`}
      >
        <div className={`p-3 rounded-xl border ${
          isMuted 
            ? 'bg-severe/10 border-severe/25 text-severe animate-pulse' 
            : 'bg-primary/10 border-primary/25 text-primary neon-border-cyan pulse-ripple'
        }`}>
          {isMuted ? <BellOff className="w-6 h-6" /> : <Bell className="w-6 h-6" />}
        </div>
        <div>
          <p className={`text-[9px] font-bold text-textSecondary uppercase tracking-wider ${isArabic ? 'font-cairo' : ''}`}>
            {t('sirenTitle')}
          </p>
          <h4 className={`text-xs font-black mt-1 ${isMuted ? 'text-severe' : 'text-primary animate-pulse'} ${isArabic ? 'font-cairo' : ''}`}>
            {isMuted ? t('sirenMuted') : t('sirenActive')}
          </h4>
        </div>
      </button>
    </div>
  );
};
