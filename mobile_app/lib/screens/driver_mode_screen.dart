import 'dart:async';
import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:camera/camera.dart';
import 'package:flutter_animate/flutter_animate.dart';
import '../theme.dart';
import '../services/api_service.dart';
import '../services/location_service.dart';
import '../services/image_compression_service.dart';
import '../services/offline_storage_service.dart';
import '../models/analysis_result.dart';
import '../widgets/severity_gauge.dart';
import '../widgets/ai_breakdown_card.dart';
import 'dispatch_screen.dart';

class DriverModeScreen extends StatefulWidget {
  final List<CameraDescription> cameras;
  const DriverModeScreen({Key? key, required this.cameras}) : super(key: key);

  @override
  State<DriverModeScreen> createState() => _DriverModeScreenState();
}

class _DriverModeScreenState extends State<DriverModeScreen> {
  late CameraController _camera;
  bool _isInit = false;
  bool _isProcessing = false;
  Timer? _timer;
  AnalysisResult _result = AnalysisResult.empty();
  String? _error;
  int _framesSent = 0;

  @override
  void initState() {
    super.initState();
    _initCamera();
    LocationService.updateLocation();
  }

  Future<void> _initCamera() async {
    if (widget.cameras.isEmpty) return;
    _camera = CameraController(
      widget.cameras[0],
      ResolutionPreset.medium,
      enableAudio: false,
    );

    try {
      await _camera.initialize();
      if (mounted) {
        setState(() => _isInit = true);
        // 3 second interval — safer and more accurate as user requested
        _timer = Timer.periodic(const Duration(seconds: 3), (_) => _analyzeFrame());
      }
    } catch (e) {
      setState(() => _error = 'خطأ في الكاميرا: $e');
    }
  }

  Future<void> _analyzeFrame() async {
    if (!_isInit || _isProcessing || !mounted) return;
    setState(() => _isProcessing = true);

    try {
      final image = await _camera.takePicture();
      final bytes = await image.readAsBytes();
      
      // Bandwidth Optimization: Pre-scale and compress image locally
      final compressedBase64 = await ImageCompressionService.scaleAndCompressFrame(bytes);

      final response = await ApiService.analyzeCrash(
        compressedBase64,
        gpsLat: LocationService.lastLat,
        gpsLon: LocationService.lastLon,
      );

      if (mounted) {
        if (response.hasError) {
          // Offline Incident Triage: Cache locally when internet fails
          await OfflineStorageService.queueIncident(
            mode: 'crash',
            base64Image: compressedBase64,
            lat: LocationService.lastLat,
            lon: LocationService.lastLon,
          );
          
          setState(() {
            _framesSent++;
            _error = 'تم حفظ لقطة الحادث محلياً لعدم توفر شبكة. سيتم الإرسال تلقائياً فور عودة الاتصال.';
          });
        } else {
          setState(() {
            _framesSent++;
            _error = null;
            _result = response.analysis;
          });

          // Trigger auto-sync for any pending queued reports in background
          OfflineStorageService.triggerSync();

          // If emergency confirmed, navigate to dispatch screen
          if (response.hasDispatch && response.analysis.confirmedEmergency) {
            _timer?.cancel();
            if (mounted) {
              Navigator.push(
                context,
                MaterialPageRoute(
                  builder: (_) => DispatchScreen(dispatch: response.dispatch!),
                ),
              );
            }
          }
        }
      }
    } catch (e) {
      if (mounted) setState(() => _error = 'خطأ: $e');
    } finally {
      if (mounted) setState(() => _isProcessing = false);
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    _camera.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (!_isInit) {
      return Scaffold(
        backgroundColor: InqazTheme.background,
        appBar: AppBar(title: const Text('Driver Mode')),
        body: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const CircularProgressIndicator(color: InqazTheme.accent),
              const SizedBox(height: 20),
              Text(
                _error ?? 'جاري تشغيل الكاميرا...',
                style: TextStyle(
                  color: _error != null ? InqazTheme.severeCritical : InqazTheme.textSecondary,
                ),
              ),
            ],
          ),
        ),
      );
    }

    final color = InqazTheme.severityColor(_result.severityScore);

    return Scaffold(
      extendBodyBehindAppBar: true,
      appBar: AppBar(
        backgroundColor: Colors.transparent,
        leading: IconButton(
          icon: const Icon(Icons.arrow_forward_ios, color: Colors.white),
          onPressed: () => Navigator.pop(context),
        ),
        title: const Text('Driver Mode', style: TextStyle(color: Colors.white)),
      ),
      body: Stack(
        fit: StackFit.expand,
        children: [
          // Camera feed
          CameraPreview(_camera),

          // Dark gradient overlay
          Container(
            decoration: BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topCenter,
                end: Alignment.bottomCenter,
                colors: [
                  Colors.black.withOpacity(0.5),
                  Colors.transparent,
                  Colors.transparent,
                  Colors.black.withOpacity(0.85),
                ],
                stops: const [0.0, 0.2, 0.5, 1.0],
              ),
            ),
          ),

          // Top: AI Prediction Label
          Positioned(
            top: 90,
            right: 20,
            left: 20,
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
              decoration: BoxDecoration(
                color: color.withOpacity(0.15),
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: color.withOpacity(0.4)),
              ),
              child: Row(
                children: [
                  Icon(
                    _result.topPrediction.contains('FIRE')
                        ? Icons.local_fire_department
                        : _result.topPrediction.contains('CRASH')
                            ? Icons.car_crash
                            : Icons.check_circle,
                    color: color,
                    size: 22,
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          InqazTheme.predictionArabic(_result.topPrediction),
                          style: TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.w700,
                            color: color,
                          ),
                        ),
                        Text(
                          'الثقة: ${_result.topConfidence.toStringAsFixed(1)}%',
                          style: TextStyle(fontSize: 12, color: color.withOpacity(0.8)),
                        ),
                      ],
                    ),
                  ),
                  if (_isProcessing)
                    SizedBox(
                      width: 16,
                      height: 16,
                      child: CircularProgressIndicator(
                        strokeWidth: 2,
                        color: color,
                      ),
                    ),
                ],
              ),
            ).animate(target: _framesSent > 0 ? 1 : 0).fadeIn(duration: 300.ms),
          ),

          // Bottom: Full analysis panel
          Positioned(
            bottom: 0,
            right: 0,
            left: 0,
            child: Container(
              padding: const EdgeInsets.fromLTRB(20, 20, 20, 30),
              decoration: BoxDecoration(
                color: InqazTheme.background.withOpacity(0.95),
                borderRadius: const BorderRadius.vertical(top: Radius.circular(24)),
                border: Border(top: BorderSide(color: color.withOpacity(0.3), width: 1)),
              ),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  // Severity gauge + multi-frame status
                  Row(
                    children: [
                      SeverityGauge(
                        score: _result.severityScore,
                        tier: _result.tier,
                        size: 100,
                      ),
                      const SizedBox(width: 20),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'Crash Detection',
                              style: TextStyle(
                                fontSize: 16,
                                fontWeight: FontWeight.w700,
                                color: InqazTheme.textPrimary,
                              ),
                            ),
                            const SizedBox(height: 6),
                            _StatusRow(
                              icon: Icons.videocam,
                              label: 'Frames',
                              value: '$_framesSent',
                            ),
                            const SizedBox(height: 4),
                            _StatusRow(
                              icon: Icons.shield,
                              label: 'Status',
                              value: _multiFrameArabic(_result.multiFrameStatus),
                              color: _result.confirmedEmergency
                                  ? InqazTheme.severeCritical
                                  : InqazTheme.textSecondary,
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),

                  // Error display
                  if (_error != null) ...[
                    const SizedBox(height: 12),
                    Container(
                      padding: const EdgeInsets.all(10),
                      decoration: BoxDecoration(
                        color: InqazTheme.severeCritical.withOpacity(0.1),
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: Row(
                        children: [
                          const Icon(Icons.warning_amber, color: InqazTheme.severeCritical, size: 18),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              _error!,
                              style: const TextStyle(fontSize: 12, color: InqazTheme.severeCritical),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],

                  // AI Breakdown
                  if (_result.allScores.isNotEmpty) ...[
                    const SizedBox(height: 16),
                    AiBreakdownCard(scores: _result.allScores),
                  ],
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  String _multiFrameArabic(String status) {
    switch (status) {
      case 'COLLECTING_DATA':
        return 'جمع البيانات';
      case 'MONITORING':
        return 'مراقبة';
      case 'EMERGENCY_CONFIRMED':
        return 'حالة طوارئ مؤكدة!';
      default:
        return 'جاري التهيئة...';
    }
  }
}

class _StatusRow extends StatelessWidget {
  final IconData icon;
  final String label;
  final String value;
  final Color? color;

  const _StatusRow({
    required this.icon,
    required this.label,
    required this.value,
    this.color,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Icon(icon, size: 14, color: InqazTheme.textMuted),
        const SizedBox(width: 6),
        Text(
          '$label: ',
          style: const TextStyle(fontSize: 12, color: InqazTheme.textMuted),
        ),
        Text(
          value,
          style: TextStyle(
            fontSize: 12,
            fontWeight: FontWeight.w600,
            color: color ?? InqazTheme.textSecondary,
          ),
        ),
      ],
    );
  }
}
