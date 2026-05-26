import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

class InqazTheme {
  // ── Core Premium HSL Palette ──────────────────────────────────────────
  static const Color background = Color(0xFF070B15);
  static const Color surface = Color(0xFF0E1326);
  static const Color surfaceLight = Color(0xFF161E38);
  static const Color cardBorder = Color(0xFF1E284A);
  static const Color cardBorderGlow = Color(0xFF2E3D6E);

  // High-Tech Emergency Accent Colors
  static const Color primary = Color(0xFFEF4444);       // Crimson emergency
  static const Color primaryDark = Color(0xFFB91C1C);
  static const Color accent = Color(0xFF6366F1);        // Indigo neon info
  static const Color accentDark = Color(0xFF4F46E5);

  // Severity Accents
  static const Color severeMild = Color(0xFF10B981);     // Emerald green
  static const Color severeMedium = Color(0xFFF59E0B);   // Amber orange
  static const Color severeCritical = Color(0xFFEF4444); // Crimson red
  static const Color fireBadge = Color(0xFFF97316);      // Safety orange

  // System Statuses
  static const Color online = Color(0xFF10B981);
  static const Color offline = Color(0xFFEF4444);
  static const Color monitoring = Color(0xFF6366F1);

  // Font Typography Colors
  static const Color textPrimary = Color(0xFFF8FAFC);
  static const Color textSecondary = Color(0xFFC7D2FE);
  static const Color textMuted = Color(0xFF6366F1);
  static const Color textDark = Color(0xFF475569);

  // Premium Linear Gradients
  static const LinearGradient primaryGradient = LinearGradient(
    colors: [primary, Color(0xFFC084FC)], // Purple crimson glow
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
  );

  static const LinearGradient accentGradient = LinearGradient(
    colors: [accent, Color(0xFF38BDF8)], // Cyan indigo glow
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
  );

  static const LinearGradient glassGradient = LinearGradient(
    colors: [rgbaSurface, rgbaSurfaceLight],
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
  );

  static const Color rgbaSurface = Color(0x990E1326);
  static const Color rgbaSurfaceLight = Color(0x66161E38);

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

  // ── Theme Data Setup ──────────────────────────────────────────────────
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
          fontSize: 30,
          fontWeight: FontWeight.w900,
          color: textPrimary,
          letterSpacing: -0.5,
        ),
        headlineMedium: GoogleFonts.cairo(
          fontSize: 24,
          fontWeight: FontWeight.w800,
          color: textPrimary,
        ),
        titleLarge: GoogleFonts.cairo(
          fontSize: 20,
          fontWeight: FontWeight.w700,
          color: textPrimary,
        ),
        titleMedium: GoogleFonts.cairo(
          fontSize: 16,
          fontWeight: FontWeight.w600,
          color: textSecondary,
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
          color: textDark,
        ),
        labelLarge: GoogleFonts.cairo(
          fontSize: 14,
          fontWeight: FontWeight.w700,
          color: textPrimary,
        ),
      ),
      appBarTheme: AppBarTheme(
        backgroundColor: Colors.transparent,
        elevation: 0,
        centerTitle: true,
        titleTextStyle: GoogleFonts.cairo(
          fontSize: 20,
          fontWeight: FontWeight.w900,
          color: textPrimary,
        ),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          backgroundColor: primary,
          foregroundColor: Colors.white,
          padding: const EdgeInsets.symmetric(horizontal: 32, vertical: 16),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
          textStyle: GoogleFonts.cairo(fontSize: 16, fontWeight: FontWeight.w800),
          elevation: 4,
          shadowColor: primary.withOpacity(0.3),
        ),
      ),
      cardTheme: CardThemeData(
        color: surface,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(20),
          side: const BorderSide(color: cardBorder, width: 1.5),
        ),
      ),
    );
  }
}
