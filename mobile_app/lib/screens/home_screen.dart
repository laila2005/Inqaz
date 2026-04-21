import 'package:flutter/material.dart';
import 'package:camera/camera.dart';
import 'package:flutter_animate/flutter_animate.dart';
import '../theme.dart';
import '../widgets/connection_indicator.dart';
import '../services/location_service.dart';
import 'driver_mode_screen.dart';
import 'bystander_mode_screen.dart';

class HomeScreen extends StatefulWidget {
  final List<CameraDescription> cameras;
  const HomeScreen({Key? key, required this.cameras}) : super(key: key);

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  @override
  void initState() {
    super.initState();
    // Pre-warm GPS location in background
    LocationService.updateLocation();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 24),
          child: Column(
            children: [
              const SizedBox(height: 20),

              // Connection status
              const Align(
                alignment: Alignment.centerLeft,
                child: ConnectionIndicator(),
              ),

              const Spacer(flex: 1),

              // Logo & Title
              Container(
                width: 80,
                height: 80,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  gradient: LinearGradient(
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                    colors: [InqazTheme.primary, InqazTheme.primaryDark],
                  ),
                  boxShadow: [
                    BoxShadow(
                      color: InqazTheme.primary.withOpacity(0.4),
                      blurRadius: 20,
                      spreadRadius: 2,
                    ),
                  ],
                ),
                child: const Icon(Icons.health_and_safety, size: 40, color: Colors.white),
              ).animate().scale(duration: 600.ms, curve: Curves.elasticOut),

              const SizedBox(height: 20),

              Text(
                'إنقاذ',
                style: Theme.of(context).textTheme.headlineLarge?.copyWith(
                  fontSize: 38,
                  fontWeight: FontWeight.w800,
                  color: InqazTheme.textPrimary,
                ),
              ).animate().fadeIn(duration: 500.ms).slideY(begin: 0.2),

              const SizedBox(height: 6),

              Text(
                'Emergency AI System',
                style: Theme.of(context).textTheme.bodyLarge?.copyWith(
                  color: InqazTheme.accent,
                  fontWeight: FontWeight.w500,
                ),
              ).animate().fadeIn(delay: 200.ms, duration: 500.ms),

              const SizedBox(height: 8),

              Container(
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
                decoration: BoxDecoration(
                  color: InqazTheme.monitoring.withOpacity(0.1),
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(color: InqazTheme.monitoring.withOpacity(0.3)),
                ),
                child: Text(
                  'Simulation Mode',
                  style: TextStyle(
                    fontSize: 11,
                    color: InqazTheme.monitoring,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ).animate().fadeIn(delay: 400.ms),

              const Spacer(flex: 1),

              // Mode Cards
              _ModeCard(
                title: 'Driver Mode',
                subtitle: 'كشف الحوادث تلقائياً من الـ Dashcam',
                icon: Icons.directions_car_filled,
                color: InqazTheme.accent,
                onTap: () => Navigator.push(
                  context,
                  MaterialPageRoute(builder: (_) => DriverModeScreen(cameras: widget.cameras)),
                ),
              ).animate().fadeIn(delay: 300.ms, duration: 500.ms).slideX(begin: 0.1),

              const SizedBox(height: 16),

              _ModeCard(
                title: 'Bystander Mode',
                subtitle: 'تقييم فوري للإصابات بالكاميرا',
                icon: Icons.person_search,
                color: InqazTheme.primary,
                onTap: () => Navigator.push(
                  context,
                  MaterialPageRoute(builder: (_) => BystanderModeScreen(cameras: widget.cameras)),
                ),
              ).animate().fadeIn(delay: 450.ms, duration: 500.ms).slideX(begin: 0.1),

              const Spacer(flex: 1),

              // Emergency numbers footer
              TextButton.icon(
                onPressed: () => _showEmergencyNumbers(context),
                icon: const Icon(Icons.phone, size: 16, color: InqazTheme.textMuted),
                label: const Text(
                  'أرقام الطوارئ المصرية',
                  style: TextStyle(color: InqazTheme.textMuted, fontSize: 13),
                ),
              ).animate().fadeIn(delay: 600.ms),

              const SizedBox(height: 16),
            ],
          ),
        ),
      ),
    );
  }

  void _showEmergencyNumbers(BuildContext context) {
    showModalBottomSheet(
      context: context,
      backgroundColor: InqazTheme.surface,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (ctx) => Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 40, height: 4,
              decoration: BoxDecoration(
                color: InqazTheme.cardBorder,
                borderRadius: BorderRadius.circular(2),
              ),
            ),
            const SizedBox(height: 20),
            Text(
              'أرقام الطوارئ المصرية',
              style: Theme.of(context).textTheme.headlineMedium,
            ),
            const SizedBox(height: 20),
            _emergencyRow('122', 'الشرطة', Icons.local_police, InqazTheme.accent),
            _emergencyRow('123', 'الإسعاف', Icons.local_hospital, InqazTheme.primary),
            _emergencyRow('128', 'المرور', Icons.traffic, InqazTheme.monitoring),
            _emergencyRow('180', 'الحماية المدنية (الإطفاء)', Icons.local_fire_department, InqazTheme.fireBadge),
            _emergencyRow('126', 'شرطة السياحة', Icons.shield, InqazTheme.textSecondary),
            const SizedBox(height: 16),
          ],
        ),
      ),
    );
  }

  Widget _emergencyRow(String number, String name, IconData icon, Color color) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Row(
        children: [
          Container(
            width: 40,
            height: 40,
            decoration: BoxDecoration(
              color: color.withOpacity(0.1),
              borderRadius: BorderRadius.circular(10),
            ),
            child: Icon(icon, color: color, size: 22),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Text(name, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w500)),
          ),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
            decoration: BoxDecoration(
              color: color.withOpacity(0.1),
              borderRadius: BorderRadius.circular(8),
            ),
            child: Text(
              number,
              style: TextStyle(
                fontSize: 18,
                fontWeight: FontWeight.w800,
                color: color,
                letterSpacing: 2,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Premium mode selection card with glow effect.
class _ModeCard extends StatelessWidget {
  final String title;
  final String subtitle;
  final IconData icon;
  final Color color;
  final VoidCallback onTap;

  const _ModeCard({
    required this.title,
    required this.subtitle,
    required this.icon,
    required this.color,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.all(20),
        decoration: BoxDecoration(
          color: InqazTheme.surface,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: color.withOpacity(0.3), width: 1.5),
          boxShadow: [
            BoxShadow(color: color.withOpacity(0.08), blurRadius: 16, spreadRadius: 1),
          ],
        ),
        child: Row(
          children: [
            Container(
              width: 56,
              height: 56,
              decoration: BoxDecoration(
                color: color.withOpacity(0.1),
                borderRadius: BorderRadius.circular(14),
              ),
              child: Icon(icon, size: 30, color: color),
            ),
            const SizedBox(width: 16),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    title,
                    style: TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.w700,
                      color: color,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    subtitle,
                    style: const TextStyle(
                      fontSize: 13,
                      color: InqazTheme.textSecondary,
                    ),
                  ),
                ],
              ),
            ),
            Icon(Icons.arrow_back_ios_new, color: color.withOpacity(0.5), size: 18),
          ],
        ),
      ),
    );
  }
}
