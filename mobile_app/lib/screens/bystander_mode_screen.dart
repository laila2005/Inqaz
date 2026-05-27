import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:camera/camera.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../theme.dart';
import '../services/api_service.dart';
import '../services/location_service.dart';
import '../services/state_providers.dart';
import '../services/isolate_inference_service.dart';
import '../services/image_compression_service.dart';
import '../services/offline_storage_service.dart';
import '../models/analysis_result.dart';
import '../widgets/severity_gauge.dart';
import '../widgets/ai_breakdown_card.dart';
import 'dispatch_screen.dart';
import '../services/local_inference_service.dart';
import 'package:google_mlkit_pose_detection/google_mlkit_pose_detection.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:flutter_tts/flutter_tts.dart';

class BystanderModeScreen extends ConsumerStatefulWidget {
  final List<CameraDescription> cameras;
  const BystanderModeScreen({Key? key, required this.cameras}) : super(key: key);

  @override
  ConsumerState<BystanderModeScreen> createState() => _BystanderModeScreenState();
}

class _BystanderModeScreenState extends ConsumerState<BystanderModeScreen> {

  late CameraController _camera;
  bool _isInit = false;
  bool _isProcessing = false;
  AnalysisResult? _result;
  String? _error;

  bool _isCprActive = false;
  Timer? _cprTimer;

  bool _isStrobeActive = false;
  Timer? _strobeTimer;
  bool _isStrobeFlashColor = false;

  String _ameenaText = 'أهلاً بك، أنا مساعدتك الصوتية أمينا. كيف يمكنني مساعدتك؟';
  String _ameenaEnText = 'Welcome, I am Ameena, your voice coach. How can I help you?';

  late FlutterTts _flutterTts;
  late PoseDetector _poseDetector;

  @override
  void initState() {
    super.initState();
    _initCamera();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      ref.read(locationProvider.notifier).refreshLocation();
    });
    
    // Warm up Google ML Kit Pose Detector instance to prevent on-the-fly allocation lag
    _poseDetector = PoseDetector(options: PoseDetectorOptions());
    
    // Initialize TTS engine
    _flutterTts = FlutterTts();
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

      final currentLoc = ref.read(locationProvider);
      final response = await ApiService.analyzeInjury(
        compressedBase64,
        gpsLat: currentLoc.latitude,
        gpsLon: currentLoc.longitude,
      );

      if (mounted) {
        if (response.hasError) {
          // ── Local Edge-AI Pose Triage Fallback & Coordinates Resilient Upload ─
          try {
            final inputImage = InputImage.fromFilePath(image.path);
            final List<Pose> poses = await _poseDetector.processImage(inputImage);

            // Format keypoint coordinates for all detected skeletons
            List<List<List<double>>> skeletons = [];
            for (final pose in poses) {
              List<List<double>> skeleton = [];
              for (int i = 0; i < 17; i++) {
                final type = LocalInferenceService.cocoToMlKitMap[i]!;
                final lm = pose.landmarks[type];
                if (lm != null) {
                  skeleton.add([lm.x, lm.y]);
                } else {
                  skeleton.add([0.0, 0.0]);
                }
              }
              skeletons.add(skeleton);
            }

            ApiResponse? keypointsResponse;
            if (skeletons.isNotEmpty) {
              try {
                // Try sending lightweight coordinate telemetry to save highway bandwidth
                keypointsResponse = await ApiService.analyzeInjuryKeypoints(
                  skeletons,
                  gpsLat: currentLoc.latitude,
                  gpsLon: currentLoc.longitude,
                );
              } catch (_) {
                // Ignore and fall back to pure offline local ML
              }
            }

            if (keypointsResponse != null && !keypointsResponse.hasError) {
              // Tier 2: Resilient coordinates upload succeeded!
              setState(() {
                _result = keypointsResponse!.analysis;
                _error = 'تم إرسال إحداثيات الهيكل العظمي للمصابين بنجاح لتخفيف البث.';
              });

              // Trigger background sync loop in case any previous requests are queued
              OfflineStorageService.triggerSync();

              if (keypointsResponse.hasDispatch) {
                Navigator.push(
                  context,
                  MaterialPageRoute(
                    builder: (_) => DispatchScreen(dispatch: keypointsResponse!.dispatch!),
                  ),
                );
              }
            } else {
              // Tier 3: Completely offline -> execute background Isolate inference!
              Map<String, dynamic> localResult;
              if (skeletons.isNotEmpty) {
                localResult = await IsolateInferenceService().classifyPoseBg(skeletons.first);
              } else {
                localResult = {
                  'pose_class': 'upright',
                  'pose_confidence': 1.0,
                  'urgency': 'SAFE',
                  'immobility_score': 0.0,
                  'pose_angle': 0.0,
                  'requires_dispatch': false,
                  'mci_triage': {'red': 0, 'yellow': 0, 'green': 1, 'black': 0},
                  'local_inference': true,
                };
              }

              // Translate posture strings to standard emergency tags
              String topPred = 'SAFE';
              if (localResult['pose_class'] == 'lying') {
                topPred = 'SEVERE_INJURY';
              } else if (localResult['pose_class'] == 'bent' || localResult['pose_class'] == 'sitting' || localResult['pose_class'] == 'kneeling') {
                topPred = 'MILD_INJURY';
              }

              final double confidence = (localResult['pose_confidence'] as num).toDouble() * 100.0;

              final localAnalysis = AnalysisResult(
                topPrediction: topPred,
                topConfidence: confidence,
                allScores: {
                  'SEVERE_INJURY': localResult['pose_class'] == 'lying' ? confidence : 0.0,
                  'MILD_INJURY': (localResult['pose_class'] == 'bent' || localResult['pose_class'] == 'sitting' || localResult['pose_class'] == 'kneeling') ? confidence : 0.0,
                  'SAFE': localResult['pose_class'] == 'upright' ? confidence : 0.0,
                },
                severityScore: localResult['pose_class'] == 'lying' ? 85 : (localResult['pose_class'] == 'bent' ? 45 : 20),
                tier: localResult['pose_class'] == 'lying' ? 'SEVERE' : (localResult['pose_class'] == 'bent' ? 'MEDIUM' : 'MILD'),
                requiresDispatch: localResult['requires_dispatch'],
                multiFrameStatus: localResult['requires_dispatch'] ? 'EMERGENCY_CONFIRMED' : 'MONITORING',
                confirmedEmergency: localResult['requires_dispatch'],
              );

              // Cache locally when offline for automatic background sync
              await OfflineStorageService.queueIncident(
                mode: 'injury',
                base64Image: compressedBase64,
                lat: currentLoc.latitude,
                lon: currentLoc.longitude,
              );

              setState(() {
                _result = localAnalysis;
                _error = 'تم حفظ البلاغ محلياً لعدم توفر شبكة. تم إجراء التقييم الموضعي بالـ AI بنجاح.';
              });
            }
          } catch (localError) {
            // Securely queue incident locally even on preprocessor failure
            await OfflineStorageService.queueIncident(
              mode: 'injury',
              base64Image: compressedBase64,
              lat: currentLoc.latitude,
              lon: currentLoc.longitude,
            );

            setState(() {
              _error = 'تم حفظ البلاغ محلياً لعدم توفر شبكة. خطأ في الفحص الموضعي: $localError';
            });
          }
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

  void _resetScan() {
    _cprTimer?.cancel();
    _strobeTimer?.cancel();
    setState(() {
      _result = null;
      _error = null;
      _isCprActive = false;
      _isStrobeActive = false;
      _ameenaText = 'أهلاً بك، أنا مساعدتك الصوتية أمينا. كيف يمكنني مساعدتك؟';
      _ameenaEnText = 'Welcome, I am Ameena, your voice coach. How can I help you?';
    });
  }

  void _triggerAmeenaVoice(String query) async {
    final q = query.toLowerCase();
    String replyAr = "";
    String replyEn = "";

    if (q.contains("نزيف") || q.contains("دم") || q.contains("bleed") || q.contains("blood")) {
      replyAr = "حافظ على هدوئك. اضغط بقوة بقماش نظيف على الجرح مباشرة. لو النزيف مستمر، اربط حزام فوق الجرح بـ ٥ سم لمنع تدفق الدم.";
      replyEn = "Keep calm. Apply firm pressure directly using a clean cloth. If bleeding continues, apply a tourniquet 5cm above the wound.";
    } else if (q.contains("كسر") || q.contains("عظم") || q.contains("fracture") || q.contains("bone")) {
      replyAr = "لا تحرك الجزء المكسور أبداً. ضع وسادة أو قطعة كرتون قوية تحت العضو المصاب واربطها برفق كجبيرة حتى وصول الإسعاف.";
      replyEn = "Do not move the fractured limb. Place a pillow or rigid cardboard beneath the limb and tie it gently to splint it.";
    } else if (q.contains("اختناق") || q.contains("مش قادر يتنفس") || q.contains("chok") || q.contains("breath")) {
      replyAr = "امسح الفم بأصابعك للتأكد من خلوه من أي عوائق. ارفع ذقن المصاب للأعلى برفق لتأمين مجرى الهواء والتنفس.";
      replyEn = "Check inside the mouth for obstructions. Gently tilt the victim's chin upwards to open the airway immediately.";
    } else if (q.contains("حريق") || q.contains("نار") || q.contains("fire") || q.contains("burn")) {
      replyAr = "ابعد المصاب عن مصدر الدخان. برد الحروق بمياه جارية معتدلة الحرارة لمدة ١٠ دقائق. لا تضع معجون أسنان أو ثلج أبداً.";
      replyEn = "Move the victim away from smoke. Cool burns under running cool water for 10 minutes. Never apply toothpaste or ice.";
    } else {
      replyAr = "حافظ على هدوئك. تواصل مع الإسعاف على رقم ١٢٣. ابقَ بجانب المصاب وتأكد من وعيه وتنفسه باستمرار.";
      replyEn = "Keep calm. Call emergency Ambulance on 123. Stay beside the victim and monitor their level of responsiveness and breathing.";
    }

    SystemSound.play(SystemSoundType.click);
    HapticFeedback.heavyImpact();

    setState(() {
      _ameenaText = replyAr;
      _ameenaEnText = replyEn;
    });

    try {
      await _flutterTts.stop();
      bool arAvailable = false;
      try {
        arAvailable = await _flutterTts.isLanguageAvailable("ar") as bool;
      } catch (_) {
        arAvailable = false;
      }

      if (arAvailable) {
        await _flutterTts.setLanguage("ar");
        await _flutterTts.setSpeechRate(0.45); // clean, understandable pace
        await _flutterTts.speak(replyAr);
      } else {
        await _flutterTts.setLanguage("en");
        await _flutterTts.setSpeechRate(0.5); // clean English pace
        await _flutterTts.speak(replyEn);
      }
    } catch (e) {
      // Secondary fallback
      try {
        await _flutterTts.setLanguage("en");
        await _flutterTts.speak(replyEn);
      } catch (_) {}
    }
  }

  Widget _queryChip(BuildContext context, String label, VoidCallback onTap) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(10),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
        decoration: BoxDecoration(
          color: const Color(0xFF22D3EE).withOpacity(0.06),
          borderRadius: BorderRadius.circular(10),
          border: Border.all(
            color: const Color(0xFF22D3EE).withOpacity(0.2),
            width: 1,
          ),
        ),
        child: Text(
          label,
          style: GoogleFonts.cairo(
            fontSize: 11,
            fontWeight: FontWeight.w800,
            color: const Color(0xFF22D3EE),
          ),
        ),
      ),
    );
  }

  @override
  void dispose() {
    _cprTimer?.cancel();
    _strobeTimer?.cancel();
    _camera.dispose();
    _flutterTts.stop();
    _poseDetector.close();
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
        elevation: 0,
        leading: IconButton(
          icon: const Icon(Icons.arrow_back_ios_new_rounded, color: Colors.white),
          onPressed: () => Navigator.pop(context),
        ),
        title: const Text('إنقاذ — Bystander AI Triage', style: TextStyle(color: Colors.white, fontWeight: FontWeight.w900, fontSize: 16)),
      ),
      body: Stack(
        fit: StackFit.expand,
        children: [
          // ── Camera Preview and Glowing Overlays ─────────────────────────────
          Stack(
            fit: StackFit.expand,
            children: [
              CameraPreview(_camera),

              // Glowing Neon Corner Framing Target brackets
              Center(
                child: SizedBox(
                  width: 250,
                  height: 250,
                  child: Stack(
                    children: [
                      // Top Left Corner
                      Positioned(
                        top: 0, left: 0,
                        child: Container(
                          width: 24, height: 24,
                          decoration: const BoxDecoration(
                            border: Border(
                              top: BorderSide(color: InqazTheme.primary, width: 4),
                              left: BorderSide(color: InqazTheme.primary, width: 4),
                            ),
                          ),
                        ),
                      ),
                      // Top Right Corner
                      Positioned(
                        top: 0, right: 0,
                        child: Container(
                          width: 24, height: 24,
                          decoration: const BoxDecoration(
                            border: Border(
                              top: BorderSide(color: InqazTheme.primary, width: 4),
                              right: BorderSide(color: InqazTheme.primary, width: 4),
                            ),
                          ),
                        ),
                      ),
                      // Bottom Left Corner
                      Positioned(
                        bottom: 0, left: 0,
                        child: Container(
                          width: 24, height: 24,
                          decoration: const BoxDecoration(
                            border: Border(
                              bottom: BorderSide(color: InqazTheme.primary, width: 4),
                              left: BorderSide(color: InqazTheme.primary, width: 4),
                            ),
                          ),
                        ),
                      ),
                      // Bottom Right Corner
                      Positioned(
                        bottom: 0, right: 0,
                        child: Container(
                          width: 24, height: 24,
                          decoration: const BoxDecoration(
                            border: Border(
                              bottom: BorderSide(color: InqazTheme.primary, width: 4),
                              right: BorderSide(color: InqazTheme.primary, width: 4),
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),

              // Animated Scanning Horizontal Bar (pulsing vertically)
              Center(
                child: SizedBox(
                  width: 250,
                  height: 250,
                  child: Stack(
                    children: [
                      Container(
                        alignment: Alignment.topCenter,
                        child: Container(
                          width: 240,
                          height: 3,
                          decoration: BoxDecoration(
                            color: InqazTheme.primary,
                            boxShadow: [
                              BoxShadow(
                                color: InqazTheme.primary.withOpacity(0.8),
                                blurRadius: 10,
                                spreadRadius: 3,
                              ),
                            ],
                          ),
                        ).animate(onPlay: (c) => c.repeat(reverse: true))
                         .slideY(begin: 0.05, end: 78.0, duration: 2.seconds, curve: Curves.easeInOut),
                      ),
                    ],
                  ),
                ),
              ),
            ],
          ),

          // Processing overlay
          if (_isProcessing)
            Container(
              color: Colors.black.withOpacity(0.75),
              child: Center(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const CircularProgressIndicator(color: InqazTheme.primary, strokeWidth: 4),
                    const SizedBox(height: 24),
                    const Text(
                      'جاري التحليل بالـ AI...',
                      style: TextStyle(
                        fontSize: 18,
                        color: InqazTheme.textPrimary,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                    const SizedBox(height: 8),
                    const Text(
                      'InqazPoseNet Telemetry',
                      style: TextStyle(
                        fontSize: 12,
                        color: InqazTheme.textSecondary,
                        fontWeight: FontWeight.w700,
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
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: InqazTheme.severeCritical.withOpacity(0.12),
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: InqazTheme.severeCritical.withOpacity(0.4), width: 1.5),
                ),
                child: Row(
                  children: [
                    const Icon(Icons.warning_amber_rounded, color: InqazTheme.severeCritical, size: 22),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        _error!,
                        style: const TextStyle(fontSize: 13, color: InqazTheme.severeCritical, fontWeight: FontWeight.w700),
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
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                      decoration: BoxDecoration(
                        color: Colors.black.withOpacity(0.6),
                        borderRadius: BorderRadius.circular(20),
                      ),
                      child: Text(
                        'وجّه الكاميرا ناحية المصاب واضغط Scan',
                        style: TextStyle(
                          fontSize: 14,
                          color: Colors.white.withOpacity(0.9),
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                    const SizedBox(height: 20),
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
                              spreadRadius: 3,
                            ),
                          ],
                        ),
                        child: const Icon(Icons.camera_alt_rounded, size: 36, color: Colors.white),
                      ),
                    ).animate().scale(duration: 400.ms, curve: Curves.elasticOut),
                  ],
                ),
              ),
            ),

          // Highway Hazard Strobe Overlay
          if (_isStrobeActive)
            GestureDetector(
              onTap: _toggleStrobeBeacon,
              child: Container(
                color: _isStrobeFlashColor 
                    ? const Color(0xFFEF4444) // Neon Red
                    : const Color(0xFFF59E0B), // Neon Amber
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

  Widget _buildResultsOverlay() {
    final result = _result!;
    final color = InqazTheme.severityColor(result.severityScore);

    return Container(
      color: InqazTheme.background.withOpacity(0.96),
      child: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Column(
            children: [
              const SizedBox(height: 40),

              // Prediction badge
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 22, vertical: 12),
                decoration: BoxDecoration(
                  color: color.withOpacity(0.12),
                  borderRadius: BorderRadius.circular(30),
                  border: Border.all(color: color.withOpacity(0.4), width: 1.5),
                ),
                child: Text(
                  InqazTheme.predictionArabic(result.topPrediction),
                  style: TextStyle(
                    fontSize: 22,
                    fontWeight: FontWeight.w800,
                    color: color,
                  ),
                ),
              ).animate().fadeIn(duration: 400.ms).scale(begin: const Offset(0.8, 0.8)),

              const SizedBox(height: 28),

              // Severity gauge
              SeverityGauge(
                score: result.severityScore,
                tier: result.tier,
                size: 190,
              ).animate().fadeIn(delay: 200.ms, duration: 500.ms),

              const SizedBox(height: 14),

              Text(
                'الثقة: ${result.topConfidence.toStringAsFixed(1)}%',
                style: const TextStyle(
                  fontSize: 14,
                  fontWeight: FontWeight.w700,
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
                    color: InqazTheme.severeCritical.withOpacity(0.08),
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(color: InqazTheme.severeCritical.withOpacity(0.4), width: 1.5),
                  ),
                  child: Row(
                    children: [
                      const Icon(Icons.notification_important_rounded, color: InqazTheme.severeCritical, size: 26),
                      const SizedBox(width: 12),
                      const Expanded(
                        child: Text(
                          'تم إرسال إنذار لخدمات الطوارئ',
                          style: TextStyle(
                            fontSize: 14,
                            fontWeight: FontWeight.w800,
                            color: InqazTheme.severeCritical,
                          ),
                        ),
                      ),
                    ],
                  ),
                ).animate().fadeIn(delay: 600.ms),
              ],

              const SizedBox(height: 24),

              // 🗣️ Ameena Smart Voice Assistant Card (Phase C)
              Container(
                padding: const EdgeInsets.all(20),
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    colors: [
                      InqazTheme.surfaceLight.withOpacity(0.8),
                      InqazTheme.surface.withOpacity(0.9),
                    ],
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                  ),
                  borderRadius: BorderRadius.circular(20),
                  border: Border.all(
                    color: const Color(0xFF22D3EE).withOpacity(0.3),
                    width: 1.5,
                  ),
                  boxShadow: [
                    BoxShadow(
                      color: const Color(0xFF22D3EE).withOpacity(0.04),
                      blurRadius: 16,
                      spreadRadius: 1,
                    ),
                  ],
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Row(
                      children: [
                        Container(
                          padding: const EdgeInsets.all(8),
                          decoration: BoxDecoration(
                            color: const Color(0xFF22D3EE).withOpacity(0.1),
                            shape: BoxShape.circle,
                          ),
                          child: const Icon(
                            Icons.keyboard_voice_rounded,
                            color: Color(0xFF22D3EE),
                            size: 24,
                          ),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                'أمينا — المساعد الطبي الصوتي',
                                style: GoogleFonts.cairo(
                                  fontSize: 15,
                                  fontWeight: FontWeight.w900,
                                  color: Colors.white,
                                ),
                              ),
                              const Text(
                                'AMEENA — OFFLINE AI VOICE COACH',
                                style: TextStyle(
                                  fontSize: 9,
                                  fontWeight: FontWeight.w800,
                                  color: Color(0xFF22D3EE),
                                  letterSpacing: 0.5,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 16),

                    // Voice response bubble
                    Container(
                      padding: const EdgeInsets.all(16),
                      decoration: BoxDecoration(
                        color: Colors.black.withOpacity(0.3),
                        borderRadius: BorderRadius.circular(16),
                        border: Border.all(color: Colors.white.withOpacity(0.05), width: 1),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          Text(
                            _ameenaText,
                            textAlign: TextAlign.right,
                            style: GoogleFonts.cairo(
                              fontSize: 14,
                              height: 1.5,
                              fontWeight: FontWeight.w800,
                              color: Colors.white,
                            ),
                          ),
                          const SizedBox(height: 8),
                          Text(
                            _ameenaEnText,
                            textAlign: TextAlign.left,
                            style: const TextStyle(
                              fontSize: 12,
                              height: 1.4,
                              fontWeight: FontWeight.w600,
                              color: InqazTheme.textSecondary,
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 16),

                    // Offline Emergency Query Shortcuts
                    Text(
                      'اسأل أمينا مباشرة عن الإسعافات الأولية:',
                      style: GoogleFonts.cairo(
                        fontSize: 11,
                        fontWeight: FontWeight.w800,
                        color: InqazTheme.textSecondary,
                      ),
                    ),
                    const SizedBox(height: 8),
                    Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: [
                        _queryChip(context, 'نزيف شديد 🩸', () => _triggerAmeenaVoice('نزيف')),
                        _queryChip(context, 'كسور العظام 🦴', () => _triggerAmeenaVoice('كسر')),
                        _queryChip(context, 'صعوبة التنفس 🫁', () => _triggerAmeenaVoice('اختناق')),
                        _queryChip(context, 'حروق ونار 🔥', () => _triggerAmeenaVoice('حريق')),
                      ],
                    ),
                  ],
                ),
              ).animate().fadeIn(delay: 450.ms),

              const SizedBox(height: 24),

              // First-Responder Action Control Panel
              Container(
                padding: const EdgeInsets.all(20),
                decoration: BoxDecoration(
                  color: InqazTheme.surfaceLight.withOpacity(0.4),
                  borderRadius: BorderRadius.circular(20),
                  border: Border.all(color: Colors.white.withOpacity(0.08), width: 1.5),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    const Row(
                      children: [
                        Icon(Icons.health_and_safety_rounded, color: InqazTheme.primary, size: 24),
                        SizedBox(width: 10),
                        Text(
                          'مساعد الإسعافات الأولية السريع',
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
                        backgroundColor: InqazTheme.severeMedium,
                        padding: const EdgeInsets.symmetric(vertical: 14),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                        elevation: 4,
                      ),
                    ),
                  ],
                ),
              ).animate().fadeIn(delay: 500.ms),

              const SizedBox(height: 30),

              // Action buttons
              Row(
                children: [
                  Expanded(
                    child: ElevatedButton.icon(
                      onPressed: _resetScan,
                      icon: const Icon(Icons.refresh_rounded),
                      label: const Text('Rescan'),
                      style: ElevatedButton.styleFrom(
                        backgroundColor: InqazTheme.surfaceLight,
                        foregroundColor: InqazTheme.textPrimary,
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
                      ),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: ElevatedButton.icon(
                      onPressed: () => Navigator.pop(context),
                      icon: const Icon(Icons.home_rounded),
                      label: const Text('Home'),
                      style: ElevatedButton.styleFrom(
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
                      ),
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
