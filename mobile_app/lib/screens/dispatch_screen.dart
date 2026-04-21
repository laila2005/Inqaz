import 'package:flutter/material.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:url_launcher/url_launcher.dart';
import '../theme.dart';
import '../models/dispatch_report.dart';

/// Emergency Dispatch Timeline Screen.
/// Shows the full dispatch report with service details, GPS, and Arabic summaries.
class DispatchScreen extends StatelessWidget {
  final DispatchReport dispatch;

  const DispatchScreen({Key? key, required this.dispatch}) : super(key: key);

  @override
  Widget build(BuildContext context) {
    final priorityColor = dispatch.priority.contains('P1')
        ? InqazTheme.severeCritical
        : dispatch.priority.contains('P2')
            ? InqazTheme.severeMedium
            : InqazTheme.severeMild;

    return Scaffold(
      backgroundColor: InqazTheme.background,
      appBar: AppBar(
        title: const Text('Dispatch Report'),
        leading: IconButton(
          icon: const Icon(Icons.arrow_forward_ios),
          onPressed: () => Navigator.popUntil(context, (route) => route.isFirst),
        ),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Priority badge
            Center(
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 12),
                decoration: BoxDecoration(
                  color: priorityColor.withOpacity(0.15),
                  borderRadius: BorderRadius.circular(30),
                  border: Border.all(color: priorityColor.withOpacity(0.5), width: 2),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(Icons.warning_amber, color: priorityColor, size: 22),
                    const SizedBox(width: 10),
                    Text(
                      dispatch.priority,
                      style: TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.w800,
                        color: priorityColor,
                        letterSpacing: 1,
                      ),
                    ),
                  ],
                ),
              ).animate().scale(duration: 500.ms, curve: Curves.elasticOut),
            ),

            const SizedBox(height: 24),

            // Arabic summary
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(20),
              decoration: BoxDecoration(
                color: InqazTheme.surface,
                borderRadius: BorderRadius.circular(16),
                border: Border.all(color: priorityColor.withOpacity(0.3)),
              ),
              child: Column(
                children: [
                  Text(
                    dispatch.arabicSummary,
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.w700,
                      color: InqazTheme.textPrimary,
                      height: 1.6,
                    ),
                  ),
                  const SizedBox(height: 12),
                  Text(
                    '${dispatch.sceneClassification} • ${dispatch.aiConfidence}',
                    style: TextStyle(
                      fontSize: 13,
                      color: InqazTheme.textMuted,
                    ),
                  ),
                ],
              ),
            ).animate().fadeIn(delay: 200.ms, duration: 400.ms),

            const SizedBox(height: 24),

            // GPS Location Card
            GestureDetector(
              onTap: () => _openMaps(dispatch.googleMapsLink),
              child: Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: InqazTheme.surface,
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: InqazTheme.cardBorder),
                ),
                child: Row(
                  children: [
                    Container(
                      width: 44,
                      height: 44,
                      decoration: BoxDecoration(
                        color: InqazTheme.accent.withOpacity(0.1),
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: const Icon(Icons.location_on, color: InqazTheme.accent),
                    ),
                    const SizedBox(width: 14),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text(
                            'الموقع',
                            style: TextStyle(
                              fontSize: 14,
                              fontWeight: FontWeight.w600,
                              color: InqazTheme.textPrimary,
                            ),
                          ),
                          Text(
                            '${dispatch.gpsLat.toStringAsFixed(4)}, ${dispatch.gpsLon.toStringAsFixed(4)}',
                            style: const TextStyle(fontSize: 12, color: InqazTheme.textMuted),
                          ),
                        ],
                      ),
                    ),
                    Icon(Icons.open_in_new, color: InqazTheme.accent.withOpacity(0.6), size: 18),
                  ],
                ),
              ).animate().fadeIn(delay: 300.ms, duration: 400.ms),
            ),

            const SizedBox(height: 24),

            // Dispatched Services Timeline
            Text(
              'Dispatched Services',
              style: TextStyle(
                fontSize: 16,
                fontWeight: FontWeight.w700,
                color: InqazTheme.textPrimary,
              ),
            ),
            const SizedBox(height: 12),

            ...dispatch.services.asMap().entries.map((entry) {
              final idx = entry.key;
              final svc = entry.value;
              return _buildServiceCard(svc, idx);
            }),

            const SizedBox(height: 24),

            // Mode badge
            Center(
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                decoration: BoxDecoration(
                  color: InqazTheme.monitoring.withOpacity(0.1),
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(color: InqazTheme.monitoring.withOpacity(0.3)),
                ),
                child: Text(
                  dispatch.mode == 'SIMULATION' ? 'Simulation Mode' : 'Live Mode',
                  style: TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w600,
                    color: InqazTheme.monitoring,
                  ),
                ),
              ),
            ),

            const SizedBox(height: 30),

            // Return button
            SizedBox(
              width: double.infinity,
              child: ElevatedButton.icon(
                onPressed: () => Navigator.popUntil(context, (route) => route.isFirst),
                icon: const Icon(Icons.home),
                label: const Text('Back to Home'),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildServiceCard(DispatchedService svc, int index) {
    IconData icon;
    Color color;

    if (svc.emergencyNumber == '123') {
      icon = Icons.local_hospital;
      color = InqazTheme.primary;
    } else if (svc.emergencyNumber == '180') {
      icon = Icons.local_fire_department;
      color = InqazTheme.fireBadge;
    } else if (svc.emergencyNumber == '128') {
      icon = Icons.traffic;
      color = InqazTheme.monitoring;
    } else {
      icon = Icons.local_police;
      color = InqazTheme.accent;
    }

    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: InqazTheme.surface,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: color.withOpacity(0.3)),
        ),
        child: Row(
          children: [
            // Icon
            Container(
              width: 48,
              height: 48,
              decoration: BoxDecoration(
                color: color.withOpacity(0.1),
                borderRadius: BorderRadius.circular(12),
              ),
              child: Icon(icon, color: color, size: 26),
            ),
            const SizedBox(width: 14),

            // Details
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    svc.serviceName,
                    style: TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.w600,
                      color: InqazTheme.textPrimary,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    '${svc.unitsDeployed} وحدة',
                    style: const TextStyle(fontSize: 12, color: InqazTheme.textMuted),
                  ),
                ],
              ),
            ),

            // Number badge
            Column(
              children: [
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
                  decoration: BoxDecoration(
                    color: color.withOpacity(0.15),
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Text(
                    svc.emergencyNumber,
                    style: TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.w800,
                      color: color,
                      letterSpacing: 2,
                    ),
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  svc.status == 'SIMULATED' ? 'محاكاة' : 'تم الإرسال',
                  style: TextStyle(fontSize: 10, color: InqazTheme.textMuted),
                ),
              ],
            ),
          ],
        ),
      ).animate().fadeIn(delay: Duration(milliseconds: 400 + (index * 150)), duration: 400.ms)
          .slideX(begin: 0.05),
    );
  }

  Future<void> _openMaps(String url) async {
    final uri = Uri.parse(url);
    if (await canLaunchUrl(uri)) {
      await launchUrl(uri, mode: LaunchMode.externalApplication);
    }
  }
}
