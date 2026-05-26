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

class BystanderModeScreen extends StatefulWidget {
  final List<CameraDescription> cameras;
  const BystanderModeScreen({Key? key, required this.cameras}) : super(key: key);

  @override
  State<BystanderModeScreen> createState() => _BystanderModeScreenState();
}

class _BystanderModeScreenState extends State<BystanderModeScreen> {
  late CameraController _camera;
  bool _isInit = false;
  bool _isProcessing = false;
  AnalysisResult? _result;
  String? _error;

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
      ResolutionPreset.high,
      enableAudio: false,
    );

    try {
      await _camera.initialize();
      if (mounted) setState(() => _isInit = true);
    } catch (e) {
      setState(() => _error = 'خطأ في الكاميرا: $e');
    }
  }

  Future<void> _captureAndAnalyze() async {
    if (!_isInit || _isProcessing) return;
    setState(() {
      _isProcessing = true;
      _error = null;
    });

    try {
      final image = await _camera.takePicture();
      final bytes = await image.readAsBytes();
      
      // Bandwidth Optimization: Scale and compress frame locally
      final compressedBase64 = await ImageCompressionService.scaleAndCompressFrame(bytes);

      final response = await ApiService.analyzeInjury(
        compressedBase64,
        gpsLat: LocationService.lastLat,
        gpsLon: LocationService.lastLon,
      );

      if (mounted) {
        if (response.hasError) {
          // Offline Triage Sync: Queue incident locally when offline
          await OfflineStorageService.queueIncident(
            mode: 'injury',
            base64Image: compressedBase64,
            lat: LocationService.lastLat,
            lon: LocationService.lastLon,
          );
          
          setState(() {
            _error = 'تم حفظ البلاغ محلياً لعدم توفر شبكة. سيتم الإرسال تلقائياً فور عودة الاتصال.';
          });
        } else {
          setState(() {
            _result = response.analysis;
            _error = null;
          });

          // Trigger background sync loop in case any previous requests are queued
          OfflineStorageService.triggerSync();

          // If dispatch was triggered, show dispatch screen
          if (response.hasDispatch) {
            Navigator.push(
              context,
              MaterialPageRoute(
                builder: (_) => DispatchScreen(dispatch: response.dispatch!),
              ),
            );
          }
        }
      }
    } catch (e) {
      if (mounted) setState(() => _error = 'خطأ: $e');
    } finally {
      if (mounted) setState(() => _isProcessing = false);
    }
  }

  void _resetScan() {
    setState(() {
      _result = null;
      _error = null;
    });
  }

  @override
  void dispose() {
    _camera.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (!_isInit) {
      return Scaffold(
        backgroundColor: InqazTheme.background,
        appBar: AppBar(title: const Text('Bystander Mode')),
        body: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const CircularProgressIndicator(color: InqazTheme.primary),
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

    return Scaffold(
      extendBodyBehindAppBar: true,
      appBar: AppBar(
        backgroundColor: Colors.transparent,
        leading: IconButton(
          icon: const Icon(Icons.arrow_forward_ios, color: Colors.white),
          onPressed: () => Navigator.pop(context),
        ),
        title: const Text('Bystander Mode', style: TextStyle(color: Colors.white)),
      ),
      body: Stack(
        fit: StackFit.expand,
        children: [
          // Camera
          CameraPreview(_camera),

          // Processing overlay
          if (_isProcessing)
            Container(
              color: Colors.black.withOpacity(0.7),
              child: Center(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const CircularProgressIndicator(color: InqazTheme.primary, strokeWidth: 3),
                    const SizedBox(height: 24),
                    Text(
                      'جاري التحليل بالـ AI...',
                      style: TextStyle(
                        fontSize: 16,
                        color: InqazTheme.textPrimary,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    const SizedBox(height: 8),
                    Text(
                      'CLIP ViT-B/32',
                      style: TextStyle(
                        fontSize: 12,
                        color: InqazTheme.textMuted,
                      ),
                    ),
                  ],
                ),
              ),
            ),

          // Results overlay
          if (_result != null && !_isProcessing)
            _buildResultsOverlay(),

          // Error banner
          if (_error != null && !_isProcessing)
            Positioned(
              top: 100,
              right: 20,
              left: 20,
              child: Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: InqazTheme.severeCritical.withOpacity(0.15),
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: InqazTheme.severeCritical.withOpacity(0.4)),
                ),
                child: Row(
                  children: [
                    const Icon(Icons.warning_amber, color: InqazTheme.severeCritical, size: 20),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        _error!,
                        style: const TextStyle(fontSize: 13, color: InqazTheme.severeCritical),
                      ),
                    ),
                  ],
                ),
              ),
            ),

          // Capture button (hide when results are showing)
          if (_result == null && !_isProcessing)
            Positioned(
              bottom: 40,
              right: 0,
              left: 0,
              child: Center(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(
                      'وجّه الكاميرا ناحية المصاب واضغط Scan',
                      style: TextStyle(
                        fontSize: 14,
                        color: Colors.white.withOpacity(0.8),
                        fontWeight: FontWeight.w500,
                      ),
                    ),
                    const SizedBox(height: 16),
                    GestureDetector(
                      onTap: _captureAndAnalyze,
                      child: Container(
                        width: 80,
                        height: 80,
                        decoration: BoxDecoration(
                          shape: BoxShape.circle,
                          color: InqazTheme.primary,
                          boxShadow: [
                            BoxShadow(
                              color: InqazTheme.primary.withOpacity(0.5),
                              blurRadius: 20,
                              spreadRadius: 2,
                            ),
                          ],
                        ),
                        child: const Icon(Icons.camera_alt, size: 36, color: Colors.white),
                      ),
                    ).animate().scale(duration: 400.ms, curve: Curves.elasticOut),
                  ],
                ),
              ),
            ),
        ],
      ),
    );
  }

  Widget _buildResultsOverlay() {
    final result = _result!;
    final color = InqazTheme.severityColor(result.severityScore);

    return Container(
      color: InqazTheme.background.withOpacity(0.95),
      child: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Column(
            children: [
              const SizedBox(height: 60),

              // Prediction badge
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 10),
                decoration: BoxDecoration(
                  color: color.withOpacity(0.15),
                  borderRadius: BorderRadius.circular(30),
                  border: Border.all(color: color.withOpacity(0.4)),
                ),
                child: Text(
                  InqazTheme.predictionArabic(result.topPrediction),
                  style: TextStyle(
                    fontSize: 20,
                    fontWeight: FontWeight.w700,
                    color: color,
                  ),
                ),
              ).animate().fadeIn(duration: 400.ms).scale(begin: const Offset(0.8, 0.8)),

              const SizedBox(height: 24),

              // Severity gauge
              SeverityGauge(
                score: result.severityScore,
                tier: result.tier,
                size: 180,
              ).animate().fadeIn(delay: 200.ms, duration: 500.ms),

              const SizedBox(height: 12),

              Text(
                'الثقة: ${result.topConfidence.toStringAsFixed(1)}%',
                style: TextStyle(
                  fontSize: 14,
                  color: InqazTheme.textSecondary,
                ),
              ),

              const SizedBox(height: 24),

              // AI Breakdown
              AiBreakdownCard(scores: result.allScores)
                  .animate()
                  .fadeIn(delay: 400.ms, duration: 500.ms)
                  .slideY(begin: 0.1),

              // Dispatch indicator
              if (result.requiresDispatch) ...[
                const SizedBox(height: 20),
                Container(
                  padding: const EdgeInsets.all(16),
                  decoration: BoxDecoration(
                    color: InqazTheme.severeCritical.withOpacity(0.1),
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(color: InqazTheme.severeCritical.withOpacity(0.4)),
                  ),
                  child: Row(
                    children: [
                      Icon(Icons.notification_important, color: InqazTheme.severeCritical, size: 24),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Text(
                          'تم إرسال إنذار لخدمات الطوارئ',
                          style: TextStyle(
                            fontSize: 14,
                            fontWeight: FontWeight.w600,
                            color: InqazTheme.severeCritical,
                          ),
                        ),
                      ),
                    ],
                  ),
                ).animate().fadeIn(delay: 600.ms),
              ],

              const SizedBox(height: 30),

              // Action buttons
              Row(
                children: [
                  Expanded(
                    child: ElevatedButton.icon(
                      onPressed: _resetScan,
                      icon: const Icon(Icons.refresh),
                      label: const Text('Rescan'),
                      style: ElevatedButton.styleFrom(
                        backgroundColor: InqazTheme.surfaceLight,
                        foregroundColor: InqazTheme.textPrimary,
                      ),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: ElevatedButton.icon(
                      onPressed: () => Navigator.pop(context),
                      icon: const Icon(Icons.home),
                      label: const Text('Home'),
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
