import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:url_launcher/url_launcher.dart';
import '../theme.dart';
import '../models/dispatch_report.dart';

/// Emergency Dispatch Timeline Screen.
/// Shows the full dispatch report with service details, GPS, Arabic summaries,
/// and an interactive first-aid assist panel with CPR metronome and hazard strobe.
class DispatchScreen extends StatefulWidget {
  final DispatchReport dispatch;

  const DispatchScreen({Key? key, required this.dispatch}) : super(key: key);

  @override
  State<DispatchScreen> createState() => _DispatchScreenState();
}

class _DispatchScreenState extends State<DispatchScreen> {
  bool _isCprActive = false;
  Timer? _cprTimer;

  bool _isStrobeActive = false;
  Timer? _strobeTimer;
  bool _isStrobeFlashColor = false;

  @override
  void dispose() {
    _cprTimer?.cancel();
    _strobeTimer?.cancel();
    super.dispose();
  }

  void _toggleCprMetronome() {
    if (_isCprActive) {
      _cprTimer?.cancel();
      setState(() {
        _isCprActive = false;
      });
    } else {
      setState(() {
        _isCprActive = true;
      });
      _cprTimer = Timer.periodic(const Duration(milliseconds: 571), (timer) {
        HapticFeedback.vibrate();
        SystemSound.play(SystemSoundType.click);
      });
    }
  }

  void _toggleStrobeBeacon() {
    if (_isStrobeActive) {
      _strobeTimer?.cancel();
      setState(() {
        _isStrobeActive = false;
      });
    } else {
      setState(() {
        _isStrobeActive = true;
        _isStrobeFlashColor = false;
      });
      _strobeTimer = Timer.periodic(const Duration(milliseconds: 200), (timer) {
        setState(() {
          _isStrobeFlashColor = !_isStrobeFlashColor;
        });
      });
    }
  }

  List<String> _getFirstAidSteps(String sceneClass, String priority) {
    if (sceneClass.contains('lying') || priority.contains('P1')) {
      return [
        '١. تأمين مجرى الهواء (Airway): تأكد من أن المصاب يتنفس، ارفع الذقن قليلاً لفتح مجرى الهواء.',
        '٢. التحكم في النزيف (Bleeding): اضغط بقوة باستخدام قطيفة أو شاش نظيف على موضع النزيف الشديد.',
        '٣. تجنب تحريك الرقبة/العمود الفقري (Spine): لا تحرك المصاب إطلاقاً إلا في حالة وجود خطر مباشر (كحريق أو انفجار).',
        '٤. دليل الإنعاش القلبي الرئوي (CPR): إذا كان المصاب غير واعي ولا يتنفس، استخدم زر مساعد الإنعاش بالأسفل فوراً.',
      ];
    } else if (sceneClass.contains('bent') || sceneClass.contains('sitting') || sceneClass.contains('kneeling') || priority.contains('P2')) {
      return [
        '١. تثبيت وضعية المصاب (Stabilization): ساعد المصاب على البقاء هادئاً وفي وضع مريح لا يسبب ألماً إضافياً.',
        '٢. تخفيف الصدمة (Shock Relief): غطّ المصاب للحفاظ على حرارة جسمه وتحدث معه بطمأنينة لتخفيف التوتر.',
        '٣. مراقبة الوعي والتنفس (Monitoring): راقب مستوى الوعي والتنفس باستمرار حتى وصول سيارة الإسعاف.',
      ];
    } else if (sceneClass.contains('fire')) {
      return [
        '١. الابتعاد الفوري عن الدخان (Evacuate): انقل جميع المتواجدين إلى منطقة آمنة عكس اتجاه الرياح.',
        '٢. التعامل مع الحروق (Burns Treatment): اسكب مياه باردة جارية (ليست مثلجة) على الحروق الطفيفة لمدة ١٠-١٥ دقيقة.',
        '٣. حماية الحروق (Cover Burns): قم بتغطية الحروق بلطف بشاش نظيف أو غلاف معقم غير لاصق لحمايتها من التلوث.',
      ];
    } else {
      return [
        '١. الحفاظ على الهدوء (Stay Calm): تحدث مع المتواجدين بطمأنينة وحافظ على هدوء ساحة الحادث.',
        '٢. إبعاد المتجمهرين (Clear the Scene): تأكد من خلو موقع الحادث لتسهيل وصول سيارات الإسعاف أو النجدة.',
      ];
    }
  }

  @override
  Widget build(BuildContext context) {
    final dispatch = widget.dispatch;
    final priorityColor = dispatch.priority.contains('P1')
        ? InqazTheme.severeCritical
        : dispatch.priority.contains('P2')
            ? InqazTheme.severeMedium
            : InqazTheme.severeMild;

    final firstAidSteps = _getFirstAidSteps(dispatch.sceneClassification, dispatch.priority);

    return Scaffold(
      backgroundColor: InqazTheme.background,
      appBar: AppBar(
        title: const Text('Dispatch Report'),
        leading: IconButton(
          icon: const Icon(Icons.arrow_forward_ios),
          onPressed: () => Navigator.popUntil(context, (route) => route.isFirst),
        ),
      ),
      body: Stack(
        fit: StackFit.expand,
        children: [
          SingleChildScrollView(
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

                // Dynamic Cairo First-Aid Guidance Card
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(20),
                  decoration: BoxDecoration(
                    gradient: LinearGradient(
                      begin: Alignment.topLeft,
                      end: Alignment.bottomRight,
                      colors: [
                        InqazTheme.surface,
                        InqazTheme.surface.withOpacity(0.8),
                      ],
                    ),
                    borderRadius: BorderRadius.circular(20),
                    border: Border.all(
                      color: priorityColor.withOpacity(0.25),
                      width: 1.5,
                    ),
                    boxShadow: [
                      BoxShadow(
                        color: priorityColor.withOpacity(0.04),
                        blurRadius: 16,
                        spreadRadius: 1,
                      ),
                    ],
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          const Icon(Icons.health_and_safety_rounded, color: InqazTheme.primary, size: 24),
                          const SizedBox(width: 10),
                          Expanded(
                            child: Text(
                              'إرشادات الإسعافات الأولية الذهبية',
                              style: TextStyle(
                                fontSize: 16,
                                fontWeight: FontWeight.w900,
                                color: InqazTheme.primary,
                              ),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 4),
                      Text(
                        'Golden-Hour Life Support Instructions',
                        style: TextStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.w700,
                          color: InqazTheme.textMuted,
                        ),
                      ),
                      const Divider(height: 24, color: Colors.white10),
                      ...firstAidSteps.map((step) => Padding(
                            padding: const EdgeInsets.only(bottom: 10.0),
                            child: Text(
                              step,
                              textDirection: TextDirection.rtl,
                              style: const TextStyle(
                                fontSize: 14,
                                fontWeight: FontWeight.w700,
                                color: InqazTheme.textPrimary,
                                height: 1.6,
                              ),
                            ),
                          )),
                    ],
                  ),
                ).animate().fadeIn(delay: 250.ms, duration: 500.ms).slideY(begin: 0.1),

                const SizedBox(height: 24),

                // First-Responder Assist Control Panel
                Container(
                  padding: const EdgeInsets.all(20),
                  decoration: BoxDecoration(
                    color: InqazTheme.surface,
                    borderRadius: BorderRadius.circular(20),
                    border: Border.all(color: Colors.white.withOpacity(0.08), width: 1.5),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      const Row(
                        children: [
                          Icon(Icons.first_page_rounded, color: InqazTheme.accent, size: 24),
                          SizedBox(width: 10),
                          Text(
                            'أدوات إنقاذ موقع الحادث',
                            style: TextStyle(
                              fontSize: 16,
                              fontWeight: FontWeight.w900,
                              color: InqazTheme.textPrimary,
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 16),
                      ElevatedButton.icon(
                        onPressed: _toggleCprMetronome,
                        icon: Icon(
                          _isCprActive ? Icons.stop_circle_rounded : Icons.favorite_rounded,
                          color: Colors.white,
                        ),
                        label: Text(
                          _isCprActive 
                              ? 'إيقاف دليل إنعاش القلب' 
                              : 'ابدأ مساعد إنعاش القلب (105 BPM)',
                          style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 13),
                        ),
                        style: ElevatedButton.styleFrom(
                          backgroundColor: _isCprActive ? InqazTheme.severeCritical : InqazTheme.primary,
                          padding: const EdgeInsets.symmetric(vertical: 14),
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                          elevation: 4,
                        ),
                      ),
                      if (_isCprActive) ...[
                        const SizedBox(height: 10),
                        Text(
                          'اتبع الاهتزاز والنقرات: اضغط بقوة وبسرعة في منتصف الصدر.',
                          textAlign: TextAlign.center,
                          style: TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.bold,
                            color: InqazTheme.severeCritical.withOpacity(0.9),
                          ),
                        ).animate(onPlay: (c) => c.repeat(reverse: true))
                         .fadeIn(duration: 500.ms),
                      ],
                      const SizedBox(height: 12),
                      ElevatedButton.icon(
                        onPressed: _toggleStrobeBeacon,
                        icon: const Icon(Icons.warning_amber_rounded, color: Colors.white),
                        label: const Text(
                          'تفعيل كشاف التحذير على الطريق',
                          style: TextStyle(fontWeight: FontWeight.w800, fontSize: 13),
                        ),
                        style: ElevatedButton.styleFrom(
                          backgroundColor: InqazTheme.warningModerate,
                          padding: const EdgeInsets.symmetric(vertical: 14),
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                          elevation: 4,
                        ),
                      ),
                    ],
                  ),
                ).animate().fadeIn(delay: 280.ms, duration: 500.ms),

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

          // Highway Hazard Strobe Overlay Layer
          if (_isStrobeActive)
            GestureDetector(
              onTap: _toggleStrobeBeacon,
              child: Container(
                color: _isStrobeFlashColor 
                    ? const Color(0xFFEF4444) // Neon Red
                    : const Color(0xFFF59E0B) // Neon Amber
                ,
                child: SafeArea(
                  child: Center(
                    child: Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 24.0),
                      child: Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          const Icon(
                            Icons.warning_rounded,
                            size: 100,
                            color: Colors.white,
                          ).animate(onPlay: (c) => c.repeat(reverse: true))
                           .scale(begin: const Offset(0.9, 0.9), end: const Offset(1.1, 1.1), duration: 500.ms),
                          const SizedBox(height: 30),
                          const Text(
                            '🚨 أمامك حادث - خفف السرعة 🚨',
                            textAlign: TextAlign.center,
                            style: TextStyle(
                              fontSize: 28,
                              fontWeight: FontWeight.w900,
                              color: Colors.white,
                              letterSpacing: 1.2,
                            ),
                          ),
                          const SizedBox(height: 12),
                          const Text(
                            '🚨 ACCIDENT AHEAD - SLOW DOWN 🚨',
                            textAlign: TextAlign.center,
                            style: TextStyle(
                              fontSize: 22,
                              fontWeight: FontWeight.w900,
                              color: Colors.white,
                              letterSpacing: 1.0,
                            ),
                          ),
                          const SizedBox(height: 50),
                          Container(
                            padding: const EdgeInsets.all(16),
                            decoration: BoxDecoration(
                              color: Colors.black.withOpacity(0.6),
                              borderRadius: BorderRadius.circular(16),
                              border: Border.all(color: Colors.white.withOpacity(0.2), width: 1),
                            ),
                            child: const Column(
                              children: [
                                Text(
                                  'ضع الهاتف على لوحة القيادة (التابلوه) على بعد ٥٠ متراً خلف الحادث لتنبيه السيارات القادمة.',
                                  textAlign: TextAlign.center,
                                  style: TextStyle(
                                    fontSize: 14,
                                    fontWeight: FontWeight.w700,
                                    color: Colors.white,
                                  ),
                                ),
                                SizedBox(height: 10),
                                Text(
                                  'Place phone on dashboard 50m behind the crash scene to warn oncoming traffic. Stand off the asphalt on the shoulder.',
                                  textAlign: TextAlign.center,
                                  style: TextStyle(
                                    fontSize: 13,
                                    fontWeight: FontWeight.w600,
                                    color: Colors.white70,
                                  ),
                                ),
                              ],
                            ),
                          ),
                          const SizedBox(height: 40),
                          Text(
                            'انقر على الشاشة للإغلاق / Tap screen to close',
                            style: TextStyle(
                              fontSize: 13,
                              fontWeight: FontWeight.w700,
                              color: Colors.white.withOpacity(0.8),
                            ),
                          ).animate(onPlay: (c) => c.repeat(reverse: true))
                           .fadeIn(duration: 800.ms),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
            ),
        ],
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
