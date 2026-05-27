import React from 'react';
import { useIncidents } from '../context/IncidentContext';
import { AlertTriangle, Navigation, ExternalLink, Calendar } from 'lucide-react';

interface IncidentTableProps {
  isArabic: boolean;
  filterType: string | null;
}

export const IncidentTable: React.FC<IncidentTableProps> = ({ isArabic, filterType }) => {
  const { incidents, setActiveIncident } = useIncidents();

  const filteredIncidents = filterType
    ? incidents.filter((inc) => inc.status === filterType)
    : incidents;

  const t = (key: string) => {
    const translations: Record<string, { ar: string; en: string }> = {
      type: { ar: 'تصنيف الحادث', en: 'Incident Type' },
      severity: { ar: 'الخطورة والت triage', en: 'Severity / Triage' },
      status: { ar: 'الحالة الإجرائية', en: 'Status Badge' },
      location: { ar: 'موقع الحادث (GPS)', en: 'GPS Coordinate' },
      time: { ar: 'التوقيت', en: 'Time' },
      action: { ar: 'إجراءات التوجيه', en: 'Dispatch Action' },
      empty: { ar: 'لا توجد بلاغات نشطة حالياً مطابقة لهذا التصنيف', en: 'No active reports match this category' },
      inspect: { ar: 'فحص البلاغ والتفاصيل', en: 'Inspect details' },
      severe: { ar: 'حرج جداً', en: 'CRITICAL' },
      medium: { ar: 'متوسط الخطورة', en: 'MEDIUM' },
      minor: { ar: 'طفيف / مستقر', en: 'MILD' },
      pending: { ar: 'معلق قيد الفرز', en: 'PENDING' },
      responding: { ar: 'طواقم الاستجابة بالموقع', en: 'RESPONDING' },
      resolved: { ar: 'تم الحل بنجاح', en: 'RESOLVED' },
      dismissed: { ar: 'بلاغ ملغي', en: 'DISMISSED' },
    };
    return isArabic ? translations[key].ar : translations[key].en;
  };

  const getSeverityBadge = (score: number, tier: string) => {
    const isCritical = tier === 'SEVERE';
    const isMedium = tier === 'MEDIUM';

    return (
      <div className="flex items-center gap-2">
        <span className={`w-2 h-2 rounded-full ${
          isCritical ? 'bg-severe animate-ping' : isMedium ? 'bg-severeMedium' : 'bg-[#10B981]'
        }`}></span>
        <div className={`px-2.5 py-1 rounded-lg border text-[10px] font-black tracking-wide ${
          isCritical 
            ? 'bg-severe/10 border-severe/30 text-severe' 
            : isMedium 
              ? 'bg-severeMedium/10 border-severeMedium/30 text-severeMedium' 
              : 'bg-[#10B981]/10 border-[#10B981]/30 text-[#10B981]'
        }`}>
          {isCritical ? t('severe') : isMedium ? t('medium') : t('minor')} ({score}%)
        </div>
      </div>
    );
  };

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'PENDING':
        return (
          <span className="px-2.5 py-1 rounded-lg bg-severe/15 border border-severe/35 text-severe text-[10px] font-black tracking-wide">
            {t('pending')}
          </span>
        );
      case 'RESPONDING':
        return (
          <span className="px-2.5 py-1 rounded-lg bg-severeMedium/15 border border-severeMedium/35 text-severeMedium text-[10px] font-black tracking-wide">
            {t('responding')}
          </span>
        );
      case 'RESOLVED':
        return (
          <span className="px-2.5 py-1 rounded-lg bg-[#10B981]/15 border border-[#10B981]/35 text-[#10B981] text-[10px] font-black tracking-wide">
            {t('resolved')}
          </span>
        );
      default:
        return (
          <span className="px-2.5 py-1 rounded-lg bg-surfaceLight border border-borderGlass text-textSecondary text-[10px] font-black tracking-wide">
            {t('dismissed')}
          </span>
        );
    }
  };

  const formatTimestamp = (ts: string) => {
    try {
      const date = new Date(ts);
      return date.toLocaleTimeString(isArabic ? 'ar-EG' : 'en-US', {
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
      });
    } catch (_) {
      return ts;
    }
  };

  const translateIncidentType = (type: string) => {
    if (!isArabic) return type.replace('_', ' ').toUpperCase();
    const map: Record<string, string> = {
      'fire': 'حريق نشط 🩸',
      'flood': 'سيول / غرق 🌊',
      'collapsed_building': 'انهيار مبنى 🏢',
      'traffic_accident': 'حادث تصادم طريق 🚗',
      'normal': 'طبيعي / آمن ✅',
      'lying': 'ضحية مستلقية (مغمى عليه) 🚨',
      'bent': 'مصاب منحني (يتألم) ⚠️',
      'sitting': 'مصاب جالس 🪑',
      'kneeling': 'مصاب جاثي 🧎',
    };
    return map[type] || type;
  };

  return (
    <div 
      dir={isArabic ? 'rtl' : 'ltr'}
      className="glass-panel rounded-2xl overflow-hidden font-sans relative"
    >
      {filteredIncidents.length === 0 ? (
        <div className="py-16 text-center">
          <AlertTriangle className="w-10 h-10 text-textSecondary/20 mx-auto mb-4" />
          <p className={`text-xs text-textSecondary font-semibold ${isArabic ? 'font-cairo' : ''}`}>
            {t('empty')}
          </p>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-borderGlass bg-black/20">
                <th className={`px-6 py-4 text-[10px] font-bold uppercase tracking-wider text-textSecondary ${isArabic ? 'font-cairo text-right' : ''}`}>
                  {t('type')}
                </th>
                <th className={`px-6 py-4 text-[10px] font-bold uppercase tracking-wider text-textSecondary ${isArabic ? 'font-cairo text-right' : ''}`}>
                  {t('severity')}
                </th>
                <th className={`px-6 py-4 text-[10px] font-bold uppercase tracking-wider text-textSecondary ${isArabic ? 'font-cairo text-right' : ''}`}>
                  {t('status')}
                </th>
                <th className={`px-6 py-4 text-[10px] font-bold uppercase tracking-wider text-textSecondary ${isArabic ? 'font-cairo text-right' : ''}`}>
                  {t('location')}
                </th>
                <th className={`px-6 py-4 text-[10px] font-bold uppercase tracking-wider text-textSecondary ${isArabic ? 'font-cairo text-right' : ''}`}>
                  {t('time')}
                </th>
                <th className={`px-6 py-4 text-[10px] font-bold uppercase tracking-wider text-textSecondary ${isArabic ? 'font-cairo text-right' : ''}`}>
                  {t('action')}
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-borderGlass/50">
              {filteredIncidents.map((inc) => (
                <tr 
                  key={inc.id}
                  className={`hover:bg-surfaceLight/30 transition-colors duration-150 ${
                    inc.severity_tier === 'SEVERE' && inc.status === 'PENDING' 
                      ? 'bg-severe/5 hover:bg-severe/10' 
                      : ''
                  }`}
                >
                  {/* Incident type */}
                  <td className="px-6 py-4 whitespace-nowrap">
                    <span className={`text-xs font-black text-white ${isArabic ? 'font-cairo' : ''}`}>
                      {translateIncidentType(inc.incident_type)}
                    </span>
                  </td>

                  {/* Severity level */}
                  <td className="px-6 py-4 whitespace-nowrap">
                    {getSeverityBadge(inc.severity_score, inc.severity_tier)}
                  </td>

                  {/* Dispatch status */}
                  <td className="px-6 py-4 whitespace-nowrap">
                    {getStatusBadge(inc.status)}
                  </td>

                  {/* GPS coordinate */}
                  <td className="px-6 py-4 whitespace-nowrap">
                    <a
                      href={`https://maps.google.com/?q=${inc.gps_lat},${inc.gps_lon}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1.5 text-xs text-primary font-semibold hover:underline"
                    >
                      <Navigation className="w-3.5 h-3.5" />
                      <span>
                        {inc.gps_lat.toFixed(4)}, {inc.gps_lon.toFixed(4)}
                      </span>
                    </a>
                  </td>

                  {/* Time stamp */}
                  <td className="px-6 py-4 whitespace-nowrap">
                    <div className="flex items-center gap-2 text-xs font-semibold text-textSecondary">
                      <Calendar className="w-3.5 h-3.5 opacity-40" />
                      <span>{formatTimestamp(inc.timestamp)}</span>
                    </div>
                  </td>

                  {/* Inspect Details trigger */}
                  <td className="px-6 py-4 whitespace-nowrap">
                    <button
                      onClick={() => setActiveIncident(inc)}
                      className={`inline-flex items-center gap-2 px-3.5 py-1.5 rounded-lg bg-surfaceLight border border-borderGlass hover:border-primary/50 text-xs font-semibold text-white transition-all duration-200 ${isArabic ? 'font-cairo' : ''}`}
                    >
                      <span>{t('inspect')}</span>
                      <ExternalLink className="w-3 h-3 opacity-60" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
