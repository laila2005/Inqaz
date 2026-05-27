import React, { useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { Shield, Key, Eye, EyeOff, Loader2 } from 'lucide-react';

interface LoginProps {
  isArabic: boolean;
  toggleLang: () => void;
}

export const Login: React.FC<LoginProps> = ({ isArabic, toggleLang }) => {
  const { login } = useAuth();
  const [usernameInput, setUsernameInput] = useState('');
  const [passwordInput, setPasswordInput] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!usernameInput || !passwordInput) {
      setError(isArabic ? 'الرجاء إدخال اسم المستخدم وكلمة المرور' : 'Please fill in all fields');
      return;
    }

    setIsLoading(true);
    setError(null);

    const formData = new FormData();
    formData.append('username', usernameInput);
    formData.append('password', passwordInput);

    const success = await login(formData);
    setIsLoading(false);
    if (!success) {
      setError(isArabic ? 'اسم المستخدم أو كلمة المرور غير صحيحة' : 'Invalid secure username or credentials');
    }
  };

  const t = (key: string) => {
    const translations: Record<string, { ar: string; en: string }> = {
      title: { ar: 'بوابة الطوارئ الوطنية', en: 'National Emergency Portal' },
      subtitle: { ar: 'غرفة العمليات والمتابعة والتحكم — إنقاذ', en: 'Operations Command & Control — Inqaz' },
      userLabel: { ar: 'اسم المستخدم', en: 'Username' },
      userPlaceholder: { ar: 'أدخل اسم المستخدم المعتمد', en: 'Enter your operational username' },
      passLabel: { ar: 'كلمة المرور', en: 'Password' },
      passPlaceholder: { ar: 'أدخل كلمة المرور الأمنية', en: 'Enter your secure password' },
      submit: { ar: 'تسجيل الدخول الآمن', en: 'Secure Login' },
      warning: { ar: 'هذا النظام محمي ومخصص للموظفين المصرح لهم فقط. يتم تسجيل جميع الأنشطة.', en: 'This is a secure system restricted to authorized personnel. All activities are audited.' },
    };
    return isArabic ? translations[key].ar : translations[key].en;
  };

  return (
    <div id="login-overlay" className="min-h-screen flex items-center justify-center bg-[#060608] relative overflow-hidden font-sans">
      {/* Background Neon Grid effects */}
      <div className="absolute top-1/4 left-1/4 w-96 h-96 bg-primary/5 rounded-full filter blur-[100px] pointer-events-none"></div>
      <div className="absolute bottom-1/4 right-1/4 w-96 h-96 bg-severe/5 rounded-full filter blur-[100px] pointer-events-none"></div>

      <div className="absolute top-6 right-6 z-50">
        <button
          onClick={toggleLang}
          className="px-4 py-2 rounded-lg bg-surfaceLight border border-borderGlass hover:border-primary/50 text-xs font-semibold uppercase tracking-wider transition-colors duration-200"
        >
          {isArabic ? 'English' : 'العربية'}
        </button>
      </div>

      <div 
        dir={isArabic ? 'rtl' : 'ltr'}
        className="w-full max-w-md p-8 glass-panel neon-border-cyan rounded-2xl relative z-10 m-4"
      >
        <div className="flex flex-col items-center mb-8">
          <div className="p-4 bg-primary/10 rounded-full border border-primary/20 mb-4 pulse-ripple">
            <Shield className="w-10 h-10 text-primary" />
          </div>
          <h1 className={`font-black text-2xl text-center text-textPrimary tracking-tight ${isArabic ? 'font-cairo' : ''}`}>
            {t('title')}
          </h1>
          <p className={`text-xs text-center text-textSecondary mt-2 tracking-wide font-medium ${isArabic ? 'font-cairo' : ''}`}>
            {t('subtitle')}
          </p>
        </div>

        {error && (
          <div id="login-error" className="mb-6 p-4 rounded-xl bg-severe/10 border border-severe/30 text-xs font-semibold text-severe flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-severe animate-ping"></span>
            <span className={isArabic ? 'font-cairo' : ''}>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-6">
          <div className="space-y-2">
            <label className={`text-xs font-bold uppercase tracking-wider text-textSecondary ${isArabic ? 'font-cairo' : ''}`}>
              {t('userLabel')}
            </label>
            <div className="relative">
              <input
                id="login-user"
                type="text"
                value={usernameInput}
                onChange={(e) => setUsernameInput(e.target.value)}
                placeholder={t('userPlaceholder')}
                disabled={isLoading}
                className={`w-full bg-black/40 border border-borderGlass hover:border-primary/40 focus:border-primary focus:ring-1 focus:ring-primary rounded-xl px-4 py-3.5 text-sm text-white placeholder-textSecondary/50 outline-none transition-all duration-200 ${isArabic ? 'font-cairo text-right pl-10' : 'pl-10'}`}
              />
              <Shield className={`absolute top-1/2 -translate-y-1/2 w-4 h-4 text-textSecondary/40 ${isArabic ? 'left-4' : 'left-4'}`} />
            </div>
          </div>

          <div className="space-y-2">
            <label className={`text-xs font-bold uppercase tracking-wider text-textSecondary ${isArabic ? 'font-cairo' : ''}`}>
              {t('passLabel')}
            </label>
            <div className="relative">
              <input
                id="login-pass"
                type={showPassword ? 'text' : 'password'}
                value={passwordInput}
                onChange={(e) => setPasswordInput(e.target.value)}
                placeholder={t('passPlaceholder')}
                disabled={isLoading}
                className={`w-full bg-black/40 border border-borderGlass hover:border-primary/40 focus:border-primary focus:ring-1 focus:ring-primary rounded-xl px-4 py-3.5 text-sm text-white placeholder-textSecondary/50 outline-none transition-all duration-200 ${isArabic ? 'font-cairo text-right pl-12' : 'pl-12'}`}
              />

              <Key className={`absolute top-1/2 -translate-y-1/2 w-4 h-4 text-textSecondary/40 ${isArabic ? 'left-4' : 'left-4'}`} />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className={`absolute top-1/2 -translate-y-1/2 text-textSecondary/40 hover:text-white transition-colors duration-150 ${isArabic ? 'left-10' : 'right-4'}`}
              >
                {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={isLoading}
            className={`w-full bg-primary text-black hover:bg-primary/90 disabled:bg-primary/50 py-3.5 rounded-xl font-bold uppercase tracking-wider text-xs transition-all duration-200 flex items-center justify-center gap-2 border border-primary/20 ${isArabic ? 'font-cairo' : ''}`}
          >
            {isLoading ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              t('submit')
            )}
          </button>
        </form>

        <div className="mt-8 pt-6 border-t border-borderGlass text-center">
          <p className={`text-[10px] leading-relaxed text-textSecondary/40 font-medium ${isArabic ? 'font-cairo' : ''}`}>
            {t('warning')}
          </p>
        </div>
      </div>
    </div>
  );
};
