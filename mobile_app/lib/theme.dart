import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

class InqazTheme {
  // ── Core Palette ──────────────────────────────────────────────────────
  static const Color background = Color(0xFF0A0E1A);
  static const Color surface = Color(0xFF141B2D);
  static const Color surfaceLight = Color(0xFF1E293B);
  static const Color cardBorder = Color(0xFF2A3550);

  // Emergency Colors
  static const Color primary = Color(0xFFE11D48);       // Rose red — emergency
  static const Color primaryDark = Color(0xFFBE123C);
  static const Color accent = Color(0xFF38BDF8);         // Sky blue — info
  static const Color accentDark = Color(0xFF0EA5E9);

  // Severity Colors
  static const Color severeMild = Color(0xFF22C55E);     // Green
  static const Color severeMedium = Color(0xFFF59E0B);   // Amber
  static const Color severeCritical = Color(0xFFEF4444); // Red
  static const Color fireBadge = Color(0xFFF97316);      // Orange for fire

  // Status Colors
  static const Color online = Color(0xFF22C55E);
  static const Color offline = Color(0xFFEF4444);
  static const Color monitoring = Color(0xFFF59E0B);

  // Text
  static const Color textPrimary = Color(0xFFF1F5F9);
  static const Color textSecondary = Color(0xFF94A3B8);
  static const Color textMuted = Color(0xFF64748B);

  /// Get color for a severity score (0-100)
  static Color severityColor(int score) {
    if (score >= 71) return severeCritical;
    if (score >= 41) return severeMedium;
    return severeMild;
  }

  /// Get color for a prediction category
  static Color predictionColor(String prediction) {
    switch (prediction) {
      case 'SEVERE_CRASH':
        return severeCritical;
      case 'MODERATE_CRASH':
        return severeMedium;
      case 'MILD_CRASH':
        return severeMild;
      case 'VEHICLE_FIRE':
        return fireBadge;
      case 'SEVERE_INJURY':
        return severeCritical;
      case 'MILD_INJURY':
        return severeMedium;
      case 'SAFE':
        return severeMild;
      default:
        return textSecondary;
    }
  }

  /// Arabic label for prediction
  static String predictionArabic(String prediction) {
    switch (prediction) {
      case 'SEVERE_CRASH':
        return 'حادث شديد';
      case 'MODERATE_CRASH':
        return 'حادث متوسط';
      case 'MILD_CRASH':
        return 'حادث بسيط';
      case 'VEHICLE_FIRE':
        return 'حريق مركبة';
      case 'SEVERE_INJURY':
        return 'إصابة بالغة';
      case 'MILD_INJURY':
        return 'إصابة بسيطة';
      case 'SAFE':
        return 'الوضع آمن';
      default:
        return 'جاري التحليل...';
    }
  }

  /// Arabic label for tier
  static String tierArabic(String tier) {
    switch (tier) {
      case 'SEVERE':
        return 'خطير';
      case 'MEDIUM':
        return 'متوسط';
      case 'MILD':
        return 'بسيط';
      default:
        return '';
    }
  }

  // ── Theme Data ────────────────────────────────────────────────────────
  static ThemeData get darkTheme {
    return ThemeData(
      brightness: Brightness.dark,
      scaffoldBackgroundColor: background,
      colorScheme: const ColorScheme.dark(
        primary: primary,
        secondary: accent,
        surface: surface,
      ),
      textTheme: GoogleFonts.cairoTextTheme(ThemeData.dark().textTheme).copyWith(
        headlineLarge: GoogleFonts.cairo(
          fontSize: 28,
          fontWeight: FontWeight.w800,
          color: textPrimary,
        ),
        headlineMedium: GoogleFonts.cairo(
          fontSize: 22,
          fontWeight: FontWeight.bold,
          color: textPrimary,
        ),
        titleLarge: GoogleFonts.cairo(
          fontSize: 18,
          fontWeight: FontWeight.w600,
          color: textPrimary,
        ),
        titleMedium: GoogleFonts.cairo(
          fontSize: 16,
          fontWeight: FontWeight.w600,
          color: textPrimary,
        ),
        bodyLarge: GoogleFonts.cairo(
          fontSize: 16,
          color: textSecondary,
        ),
        bodyMedium: GoogleFonts.cairo(
          fontSize: 14,
          color: textSecondary,
        ),
        bodySmall: GoogleFonts.cairo(
          fontSize: 12,
          color: textMuted,
        ),
        labelLarge: GoogleFonts.cairo(
          fontSize: 14,
          fontWeight: FontWeight.w600,
          color: textPrimary,
        ),
      ),
      appBarTheme: AppBarTheme(
        backgroundColor: background,
        elevation: 0,
        centerTitle: true,
        titleTextStyle: GoogleFonts.cairo(
          fontSize: 20,
          fontWeight: FontWeight.bold,
          color: textPrimary,
        ),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          backgroundColor: primary,
          foregroundColor: Colors.white,
          padding: const EdgeInsets.symmetric(horizontal: 32, vertical: 16),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
          textStyle: GoogleFonts.cairo(fontSize: 16, fontWeight: FontWeight.bold),
        ),
      ),
      cardTheme: CardThemeData(
        color: surface,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: const BorderSide(color: cardBorder, width: 1),
        ),
      ),
    );
  }
}
