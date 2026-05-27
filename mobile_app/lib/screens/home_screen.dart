import 'package:flutter/material.dart';
import 'package:camera/camera.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../theme.dart';
import 'package:google_fonts/google_fonts.dart';
import '../widgets/connection_indicator.dart';
import '../services/state_providers.dart';
import 'driver_mode_screen.dart';
import 'bystander_mode_screen.dart';


class HomeScreen extends ConsumerStatefulWidget {
  final List<CameraDescription> cameras;
  const HomeScreen({Key? key, required this.cameras}) : super(key: key);

  @override
  ConsumerState<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends ConsumerState<HomeScreen> {
  @override
  void initState() {
    super.initState();
    // Pre-warm GPS location in background via Riverpod after build frame completes
    WidgetsBinding.instance.addPostFrameCallback((_) {
      ref.read(locationProvider.notifier).refreshLocation();
    });
    // Pre-warm background AI Isolate
    ref.read(isolateInferenceProvider.notifier);
  }


  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Container(
        decoration: const BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: [
              Color(0xFF070B15),
              Color(0xFF0F152D),
            ],
          ),
        ),
        child: Stack(
          children: [
            // Ambient Neon background glow blobs
            Positioned(
              top: -100,
              left: -50,
              child: Container(
                width: 250,
                height: 250,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: InqazTheme.primary.withOpacity(0.06),
                ),
              ).animate().fadeIn(duration: 1.seconds),
            ),
            Positioned(
              bottom: -50,
              right: -50,
              child: Container(
                width: 300,
                height: 300,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: InqazTheme.accent.withOpacity(0.04),
                ),
              ).animate().fadeIn(duration: 1.2.seconds),
            ),
            
            // Subtle tech grid background pattern
            Opacity(
              opacity: 0.04,
              child: CustomPaint(
                size: Size.infinite,
                painter: _GridBackgroundPainter(),
              ),
            ),

            SafeArea(
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 24),
                child: Column(
                  children: [
                    const SizedBox(height: 24),

                    // Connection status with slide in animation
                    const Align(
                      alignment: Alignment.centerLeft,
                      child: ConnectionIndicator(),
                    ).animate().fadeIn(duration: 400.ms).slideX(begin: -0.1),

                    const Spacer(flex: 1),

                    // Premium Custom High-Tech Brand Logo Crest (Authentic & Custom)
                    const _InqazBrandCrest()
                        .animate()
                        .scale(duration: 700.ms, curve: Curves.elasticOut),

                    const SizedBox(height: 24),

                    // Unified Title Logo
                    Text(
                      'إنقاذ',
                      style: Theme.of(context).textTheme.headlineLarge?.copyWith(
                        fontSize: 44,
                        fontWeight: FontWeight.w900,
                        color: InqazTheme.textPrimary,
                        shadows: [
                          Shadow(
                            color: InqazTheme.primary.withOpacity(0.4),
                            blurRadius: 20,
                          ),
                        ],
                      ),
                    ).animate().fadeIn(duration: 500.ms).slideY(begin: 0.15),

                    const SizedBox(height: 4),

                    Text(
                      'Egypt Highway Emergency AI',
                      style: Theme.of(context).textTheme.titleMedium?.copyWith(
                        color: InqazTheme.textSecondary,
                        fontWeight: FontWeight.w800,
                        letterSpacing: 0.8,
                      ),
                    ).animate().fadeIn(delay: 200.ms, duration: 500.ms),

                    const SizedBox(height: 2),

                    Text(
                      'شبكة الاستجابة الوطنية للطوارئ',
                      style: GoogleFonts.cairo(
                        color: InqazTheme.textSecondary.withOpacity(0.5),
                        fontSize: 11,
                        fontWeight: FontWeight.w800,
                        letterSpacing: 0.5,
                      ),
                    ).animate().fadeIn(delay: 300.ms, duration: 500.ms),

                    const SizedBox(height: 12),

                    // High-End Simulation Indicator Pill
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
                      decoration: BoxDecoration(
                        color: InqazTheme.severeMedium.withOpacity(0.08),
                        borderRadius: BorderRadius.circular(20),
                        border: Border.all(
                          color: InqazTheme.severeMedium.withOpacity(0.3),
                          width: 1.5,
                        ),
                      ),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Container(
                            width: 6,
                            height: 6,
                            decoration: const BoxDecoration(
                              shape: BoxShape.circle,
                              color: InqazTheme.severeMedium,
                            ),
                          ).animate(onPlay: (c) => c.repeat()).fadeOut(duration: 1.seconds),
                          const SizedBox(width: 8),
                          const Text(
                            'Simulation Active',
                            style: TextStyle(
                              fontSize: 11,
                              color: InqazTheme.severeMedium,
                              fontWeight: FontWeight.w800,
                              letterSpacing: 0.5,
                            ),
                          ),
                        ],
                      ),
                    ).animate().fadeIn(delay: 350.ms),

                    const Spacer(flex: 1),

                    // Unified Panic Trigger Button (One-Tap Trauma Trigger)
                    _PanicButton(
                      cameras: widget.cameras,
                    ).animate().scale(duration: 800.ms, curve: Curves.elasticOut),

                    const SizedBox(height: 24),

                    // Quick Mode Selection Row
                    Row(
                      children: [
                        Expanded(
                          child: _MiniModeCard(
                            title: 'Driver Dashcam',
                            icon: Icons.directions_car_filled_rounded,
                            color: InqazTheme.accent,
                            onTap: () => Navigator.push(
                              context,
                              MaterialPageRoute(builder: (_) => DriverModeScreen(cameras: widget.cameras)),
                            ),
                          ),
                        ),
                        const SizedBox(width: 16),
                        Expanded(
                          child: _MiniModeCard(
                            title: 'Bystander Triage',
                            icon: Icons.person_search_rounded,
                            color: InqazTheme.primary,
                            onTap: () => Navigator.push(
                              context,
                              MaterialPageRoute(builder: (_) => BystanderModeScreen(cameras: widget.cameras)),
                            ),
                          ),
                        ),
                      ],
                    ).animate().fadeIn(delay: 400.ms, duration: 600.ms).slideY(begin: 0.1),

                    const Spacer(flex: 1),

                    // Interactive Emergency Hotline Sheet launcher
                    InkWell(
                      onTap: () => _showEmergencyNumbers(context),
                      borderRadius: BorderRadius.circular(12),
                      child: Padding(
                        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            const Icon(
                              Icons.phone_in_talk_rounded,
                              size: 16,
                              color: InqazTheme.textSecondary,
                            ),
                            const SizedBox(width: 8),
                            Text(
                              'أرقام الطوارئ المصرية',
                              style: TextStyle(
                                color: InqazTheme.textSecondary.withOpacity(0.8),
                                fontSize: 13,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ).animate().fadeIn(delay: 550.ms),

                    const SizedBox(height: 16),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  void _showEmergencyNumbers(BuildContext context) {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: InqazTheme.background,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      barrierColor: Colors.black.withOpacity(0.6),
      builder: (ctx) => Container(
        decoration: BoxDecoration(
          color: InqazTheme.surface,
          borderRadius: const BorderRadius.vertical(top: Radius.circular(24)),
          border: Border.all(color: InqazTheme.cardBorder, width: 1.5),
        ),
        padding: const EdgeInsets.fromLTRB(24, 24, 24, 8),
        child: SafeArea(
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  width: 50,
                  height: 5,
                  decoration: BoxDecoration(
                    color: InqazTheme.cardBorder,
                    borderRadius: BorderRadius.circular(3),
                  ),
                ),
                const SizedBox(height: 20),
                Text(
                  'أرقام الطوارئ المصرية',
                  style: Theme.of(context).textTheme.headlineMedium?.copyWith(
                    fontWeight: FontWeight.w900,
                  ),
                ),
                const SizedBox(height: 20),
                _emergencyRow('123', 'الإسعاف', Icons.local_hospital_rounded, InqazTheme.primary),
                _emergencyRow('122', 'الشرطة', Icons.local_police_rounded, InqazTheme.accent),
                _emergencyRow('180', 'المطافئ (الحماية المدنية)', Icons.local_fire_department_rounded, InqazTheme.fireBadge),
                _emergencyRow('128', 'شرطة المرور', Icons.traffic_rounded, InqazTheme.severeMedium),
                const SizedBox(height: 16),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _emergencyRow(String number, String name, IconData icon, Color color) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Container(
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color: color.withOpacity(0.04),
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: color.withOpacity(0.15), width: 1),
        ),
        child: Row(
          children: [
            Container(
              width: 44,
              height: 44,
              decoration: BoxDecoration(
                color: color.withOpacity(0.08),
                borderRadius: BorderRadius.circular(12),
              ),
              child: Icon(icon, color: color, size: 24),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Text(
                name,
                style: const TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w700,
                  color: InqazTheme.textPrimary,
                ),
              ),
            ),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              decoration: BoxDecoration(
                color: color.withOpacity(0.08),
                borderRadius: BorderRadius.circular(10),
                border: Border.all(color: color.withOpacity(0.2), width: 1.5),
              ),
              child: Text(
                number,
                style: TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.w900,
                  color: color,
                  letterSpacing: 2,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Premium selection card with glowing borders.
class _MiniModeCard extends StatelessWidget {
  final String title;
  final IconData icon;
  final Color color;
  final VoidCallback onTap;

  const _MiniModeCard({
    required this.title,
    required this.icon,
    required this.color,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(16),
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 16),
        decoration: BoxDecoration(
          color: InqazTheme.surface,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(
            color: color.withOpacity(0.2),
            width: 1.5,
          ),
        ),
        child: FittedBox(
          fit: BoxFit.scaleDown,
          child: Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(icon, color: color, size: 20),
              const SizedBox(width: 8),
              Text(
                title,
                style: TextStyle(
                  color: color,
                  fontSize: 12,
                  fontWeight: FontWeight.w800,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Unified custom giant circular Panic Button widget with neon rings and pulsing ripples.
class _PanicButton extends StatelessWidget {
  final List<CameraDescription> cameras;
  const _PanicButton({Key? key, required this.cameras}) : super(key: key);

  @override
  Widget build(BuildContext context) {
    return Center(
      child: GestureDetector(
        onTap: () => _showEmergencyChoice(context),
        child: SizedBox(
          width: 170,
          height: 170,
          child: Stack(
            alignment: Alignment.center,
            children: [
              // Outer Ripple 2
              Container(
                width: 170,
                height: 170,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: InqazTheme.primary.withOpacity(0.04),
                  border: Border.all(
                    color: InqazTheme.primary.withOpacity(0.1),
                    width: 1.5,
                  ),
                ),
              ).animate(onPlay: (c) => c.repeat()).scale(
                    duration: 1800.ms,
                    begin: const Offset(0.7, 0.7),
                    end: const Offset(1.15, 1.15),
                    curve: Curves.easeOut,
                  ).fadeOut(duration: 1800.ms),

              // Outer Ripple 1
              Container(
                width: 140,
                height: 140,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: InqazTheme.primary.withOpacity(0.06),
                  border: Border.all(
                    color: InqazTheme.primary.withOpacity(0.2),
                    width: 1.5,
                  ),
                ),
              ).animate(onPlay: (c) => c.repeat()).scale(
                    duration: 1400.ms,
                    begin: const Offset(0.8, 0.8),
                    end: const Offset(1.1, 1.1),
                    curve: Curves.easeOut,
                  ).fadeOut(duration: 1400.ms),

              // Inner Glowing Pulse
              Container(
                width: 115,
                height: 115,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  gradient: const LinearGradient(
                    colors: [
                      InqazTheme.primary,
                      Color(0xFFFF0055),
                    ],
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                  ),
                  boxShadow: [
                    BoxShadow(
                      color: InqazTheme.primary.withOpacity(0.45),
                      blurRadius: 24,
                      spreadRadius: 2,
                    ),
                  ],
                ),
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    const Icon(
                      Icons.emergency_share_rounded,
                      color: Colors.white,
                      size: 36,
                    ).animate(onPlay: (c) => c.repeat(reverse: true))
                     .scale(duration: 800.ms, begin: const Offset(0.9, 0.9), end: const Offset(1.1, 1.1)),
                    const SizedBox(height: 6),
                    Text(
                      'استجابة فورية',
                      style: GoogleFonts.cairo(
                        color: Colors.white,
                        fontSize: 11,
                        fontWeight: FontWeight.w900,
                      ),
                    ),
                    const Text(
                      'PANIC TRIGGER',
                      style: TextStyle(
                        color: Colors.white70,
                        fontSize: 8,
                        fontWeight: FontWeight.w900,
                        letterSpacing: 0.5,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  void _showEmergencyChoice(BuildContext context) {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: InqazTheme.background,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(30)),
      ),
      barrierColor: Colors.black.withOpacity(0.75),
      builder: (ctx) => Container(
        decoration: BoxDecoration(
          color: InqazTheme.surface,
          borderRadius: const BorderRadius.vertical(top: Radius.circular(30)),
          border: Border.all(color: InqazTheme.cardBorder, width: 1.5),
        ),
        padding: const EdgeInsets.fromLTRB(24, 30, 24, 8),
        child: SafeArea(
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  width: 50,
                  height: 5,
                  decoration: BoxDecoration(
                    color: InqazTheme.cardBorder,
                    borderRadius: BorderRadius.circular(3),
                  ),
                ),
                const SizedBox(height: 24),
                Text(
                  'اختر نوع الطوارئ لبدء فحص الـ AI',
                  style: GoogleFonts.cairo(
                    fontSize: 18,
                    fontWeight: FontWeight.w900,
                    color: InqazTheme.textPrimary,
                  ),
                ),
                const Text(
                  'SELECT MODE TO DEPLOY EDGE-AI INFERENCE',
                  style: TextStyle(
                    fontSize: 10,
                    fontWeight: FontWeight.w800,
                    color: InqazTheme.textSecondary,
                    letterSpacing: 1.0,
                  ),
                ),
                const SizedBox(height: 24),
                
                // Bystander emergency button (Massive & Red)
                GestureDetector(
                  onTap: () {
                    Navigator.pop(ctx);
                    Navigator.push(
                      context,
                      MaterialPageRoute(builder: (_) => BystanderModeScreen(cameras: cameras)),
                    );
                  },
                  child: Container(
                    width: double.infinity,
                    padding: const EdgeInsets.symmetric(vertical: 20, horizontal: 24),
                    decoration: BoxDecoration(
                      gradient: const LinearGradient(
                        colors: [InqazTheme.primary, Color(0xFFC084FC)],
                        begin: Alignment.topLeft,
                        end: Alignment.bottomRight,
                      ),
                      borderRadius: BorderRadius.circular(20),
                      boxShadow: [
                        BoxShadow(
                          color: InqazTheme.primary.withOpacity(0.2),
                          blurRadius: 12,
                          spreadRadius: 1,
                        ),
                      ],
                    ),
                    child: Row(
                      children: [
                        const Icon(Icons.person_search_rounded, color: Colors.white, size: 36),
                        const SizedBox(width: 16),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                'إصابة شخص أو حادث مشاة',
                                style: GoogleFonts.cairo(
                                  color: Colors.white,
                                  fontSize: 16,
                                  fontWeight: FontWeight.w900,
                                ),
                              ),
                              const Text(
                                'Bystander Injury & Triage Scan',
                                style: TextStyle(
                                  color: Colors.white70,
                                  fontSize: 11,
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                            ],
                          ),
                        ),
                        const Icon(Icons.arrow_forward_ios_rounded, color: Colors.white, size: 20),
                      ],
                    ),
                  ),
                ),
                
                const SizedBox(height: 16),
                
                // Driver emergency button (Blue & indigo)
                GestureDetector(
                  onTap: () {
                    Navigator.pop(ctx);
                    Navigator.push(
                      context,
                      MaterialPageRoute(builder: (_) => DriverModeScreen(cameras: cameras)),
                    );
                  },
                  child: Container(
                    width: double.infinity,
                    padding: const EdgeInsets.symmetric(vertical: 20, horizontal: 24),
                    decoration: BoxDecoration(
                      color: InqazTheme.surfaceLight,
                      borderRadius: BorderRadius.circular(20),
                      border: Border.all(
                        color: InqazTheme.accent.withOpacity(0.4),
                        width: 1.5,
                      ),
                    ),
                    child: Row(
                      children: [
                        const Icon(Icons.directions_car_filled_rounded, color: InqazTheme.accent, size: 36),
                        const SizedBox(width: 16),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                'تصادم سيارة أو حريق طريق',
                                style: GoogleFonts.cairo(
                                  color: InqazTheme.textPrimary,
                                  fontSize: 16,
                                  fontWeight: FontWeight.w900,
                                ),
                              ),
                              const Text(
                                'Driver Accident & Dashcam Scan',
                                style: TextStyle(
                                  color: InqazTheme.textSecondary,
                                  fontSize: 11,
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                            ],
                          ),
                        ),
                        const Icon(Icons.arrow_forward_ios_rounded, color: InqazTheme.textSecondary, size: 20),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 16),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

// ── 15. Custom High-Fidelity Branding & Identity Components ─────────────────

class _GridBackgroundPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = const Color(0xFFC7D2FE).withOpacity(0.2)
      ..strokeWidth = 0.5;
    
    const double step = 25.0;
    for (double x = 0; x < size.width; x += step) {
      canvas.drawLine(Offset(x, 0), Offset(x, size.height), paint);
    }
    for (double y = 0; y < size.height; y += step) {
      canvas.drawLine(Offset(0, y), Offset(size.width, y), paint);
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

class _InqazBrandCrest extends StatelessWidget {
  const _InqazBrandCrest({Key? key}) : super(key: key);

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 120,
      height: 120,
      child: Stack(
        alignment: Alignment.center,
        children: [
          // 1. External Pulse Ring (Radar Micro-animation)
          Container(
            width: 120,
            height: 120,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              border: Border.all(
                color: InqazTheme.primary.withOpacity(0.12),
                width: 1.5,
              ),
            ),
          ).animate(onPlay: (c) => c.repeat()).scale(
                duration: 2200.ms,
                begin: const Offset(0.75, 0.75),
                end: const Offset(1.18, 1.18),
                curve: Curves.easeOut,
              ).fadeOut(duration: 2200.ms),

          // 2. Middle Cyan Cyber-Ring with Glow
          Container(
            width: 92,
            height: 92,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              border: Border.all(
                color: InqazTheme.accent.withOpacity(0.3),
                width: 2,
              ),
              boxShadow: [
                BoxShadow(
                  color: InqazTheme.accent.withOpacity(0.15),
                  blurRadius: 16,
                  spreadRadius: 2,
                ),
              ],
            ),
          ),

          // 3. Central Gradient Circle
          Container(
            width: 74,
            height: 74,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              gradient: const LinearGradient(
                colors: [
                  InqazTheme.primary,
                  Color(0xFF8B5CF6), // Glowing purple
                ],
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
              ),
              boxShadow: [
                BoxShadow(
                  color: InqazTheme.primary.withOpacity(0.35),
                  blurRadius: 18,
                  spreadRadius: 1,
                ),
              ],
            ),
            child: CustomPaint(
              painter: _CrestLogoPainter(),
            ),
          ),
        ],
      ),
    );
  }
}

class _CrestLogoPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = Colors.white
      ..style = PaintingStyle.stroke
      ..strokeWidth = 3
      ..strokeCap = StrokeCap.round;

    final path = Path();
    final w = size.width;
    final h = size.height;

    // Draw stylized Egyptian emergency crescent
    path.moveTo(w * 0.35, h * 0.3);
    path.cubicTo(w * 0.15, h * 0.45, w * 0.15, h * 0.75, w * 0.45, h * 0.85);
    path.cubicTo(w * 0.32, h * 0.8, w * 0.3, h * 0.5, w * 0.35, h * 0.3);

    // Draw integrated life-saving lifepulse wave
    path.moveTo(w * 0.4, h * 0.56);
    path.lineTo(w * 0.5, h * 0.56);
    path.lineTo(w * 0.56, h * 0.4);
    path.lineTo(w * 0.63, h * 0.72);
    path.lineTo(w * 0.7, h * 0.56);
    path.lineTo(w * 0.8, h * 0.56);

    canvas.drawPath(path, paint);

    // Draw cybernetic glowing dots
    final dotPaint = Paint()
      ..color = const Color(0xFF22D3EE)
      ..style = PaintingStyle.fill;
    
    canvas.drawCircle(Offset(w * 0.48, h * 0.22), 2.5, dotPaint);
    canvas.drawCircle(Offset(w * 0.64, h * 0.26), 2, dotPaint);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

