import { useState, useRef } from 'react';

/// Custom hook encapsulating the Web Audio API synthesizer for emergency sirens and chimes.
export function useSirenSynth() {
  const [isMuted, setIsMuted] = useState<boolean>(() => {
    const saved = localStorage.getItem('inqaz_muted');
    return saved === 'true';
  });

  const audioCtxRef = useRef<AudioContext | null>(null);

  const toggleMute = () => {
    setIsMuted((prev) => {
      const next = !prev;
      localStorage.setItem('inqaz_muted', String(next));
      return next;
    });
  };

  const playAlert = (isCritical: boolean) => {
    if (isMuted) return;

    try {
      if (!audioCtxRef.current) {
        audioCtxRef.current = new (window.AudioContext || (window as any).webkitAudioContext)();
      }
      
      const ctx = audioCtxRef.current;
      if (ctx.state === 'suspended') {
        ctx.resume();
      }

      const osc = ctx.createOscillator();
      const gain = ctx.createGain();

      osc.connect(gain);
      gain.connect(ctx.destination);

      const now = ctx.currentTime;

      if (isCritical) {
        // High-low dual-tone square wave siren
        osc.type = 'square';
        osc.frequency.setValueAtTime(800, now);
        osc.frequency.setValueAtTime(600, now + 0.25);
        osc.frequency.setValueAtTime(800, now + 0.5);
        osc.frequency.setValueAtTime(600, now + 0.75);

        gain.gain.setValueAtTime(0.04, now);
        gain.gain.linearRampToValueAtTime(0.04, now + 0.9);
        gain.gain.linearRampToValueAtTime(0, now + 1.0);

        osc.start(now);
        osc.stop(now + 1.0);
      } else {
        // Soft glowing sine-wave tech chime
        osc.type = 'sine';
        osc.frequency.setValueAtTime(987.77, now); // B5 note
        osc.frequency.exponentialRampToValueAtTime(1318.51, now + 0.15); // E6 note

        gain.gain.setValueAtTime(0.08, now);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.8);

        osc.start(now);
        osc.stop(now + 0.8);
      }
    } catch (e) {
      console.warn('Web Audio API was blocked or not supported on this device:', e);
    }
  };

  return { isMuted, toggleMute, playAlert };
}
