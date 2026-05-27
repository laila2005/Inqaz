import 'dart:convert';
import 'package:http/http.dart' as http;
import '../models/analysis_result.dart';
import '../models/dispatch_report.dart';
import 'signature_service.dart';

/// Full v3.1 API service for communicating with the ResNet-34 backend.
class ApiService {
  // ── Server Configuration ────────────────────────────────────────────
  // Change this to your backend machine's local IP address.
  // Options:
  //   • Physical device on same WiFi : your computer's IP (e.g. 192.168.1.x)
  //   • Android emulator             : 10.0.2.2
  //   • iOS simulator                : 127.0.0.1
  //   • Override at build time       : flutter run --dart-define=SERVER_IP=192.168.x.x
  static const String _defaultIp   = '192.168.100.107';
  static const String _defaultPort = '8000';

  static String serverIp   = const String.fromEnvironment('SERVER_IP',   defaultValue: _defaultIp);
  static String serverPort = const String.fromEnvironment('SERVER_PORT', defaultValue: _defaultPort);

  static String get _baseUrl => 'http://$serverIp:$serverPort';

  /// Check if the AI server is online and ready.
  static Future<Map<String, dynamic>?> checkStatus() async {
    try {
      final response = await http
          .get(Uri.parse('$_baseUrl/api/v1/status'))
          .timeout(const Duration(seconds: 3));
      if (response.statusCode == 200) {
        return jsonDecode(response.body);
      }
    } catch (_) {}
    return null;
  }

  /// Fetch the Egyptian emergency numbers directory.
  static Future<Map<String, dynamic>?> getEmergencyNumbers() async {
    try {
      final response = await http
          .get(Uri.parse('$_baseUrl/api/v1/emergency-numbers'))
          .timeout(const Duration(seconds: 5));
      if (response.statusCode == 200) {
        return jsonDecode(response.body);
      }
    } catch (_) {}
    return null;
  }

  /// Analyze a single crash frame (Driver Mode).
  /// Returns the analysis result and optional dispatch report.
  static Future<ApiResponse> analyzeCrash(
    String base64Image, {
    double gpsLat = 30.0444,
    double gpsLon = 31.2357,
  }) async {
    return _analyzeFrame('/api/v1/analyze/crash', base64Image, gpsLat, gpsLon);
  }

  /// Analyze a single injury photo (Bystander Mode).
  static Future<ApiResponse> analyzeInjury(
    String base64Image, {
    double gpsLat = 30.0444,
    double gpsLon = 31.2357,
  }) async {
    return _analyzeFrame('/api/v1/analyze/injury', base64Image, gpsLat, gpsLon);
  }

  /// Analyze a batch of crash frames for multi-frame validation.
  static Future<ApiBatchResponse> analyzeCrashBatch(
    List<String> base64Images, {
    double gpsLat = 30.0444,
    double gpsLon = 31.2357,
  }) async {
    return _analyzeBatch('/api/v1/analyze/crash/batch', base64Images, gpsLat, gpsLon);
  }

  /// Analyze a batch of injury photos.
  static Future<ApiBatchResponse> analyzeInjuryBatch(
    List<String> base64Images, {
    double gpsLat = 30.0444,
    double gpsLon = 31.2357,
  }) async {
    return _analyzeBatch('/api/v1/analyze/injury/batch', base64Images, gpsLat, gpsLon);
  }

  /// Send structured pose keypoints for multi-person triage (Vulnerability C).
  static Future<ApiResponse> analyzeInjuryKeypoints(
    List<List<List<double>>> skeletons, {
    double gpsLat = 30.0444,
    double gpsLon = 31.2357,
  }) async {
    try {
      final bodyStr = jsonEncode({
        'skeletons': skeletons,
        'gps_lat': gpsLat,
        'gps_lon': gpsLon,
      });
      final signature = SignatureService.calculateSignature(bodyStr);

      final response = await http
          .post(
            Uri.parse('$_baseUrl/api/v1/analyze/injury/keypoints'),
            headers: {
              'Content-Type': 'application/json',
              'X-Inqaz-API-Key': SignatureService.apiKey,
              'X-Inqaz-Signature': signature,
            },
            body: bodyStr,
          )
          .timeout(const Duration(seconds: 10));

      if (response.statusCode == 200) {
        final body = jsonDecode(response.body) as Map<String, dynamic>;
        final analysisMap = body['analysis'] as Map<String, dynamic>? ?? {};
        final highestUrgency = analysisMap['highest_urgency'] as String? ?? 'SAFE';
        
        // Convert into standard AnalysisResult for mobile HUD display compatibility
        String topPred = 'SAFE';
        if (highestUrgency == 'CRITICAL') {
          topPred = 'SEVERE_INJURY';
        } else if (highestUrgency == 'MEDIUM') {
          topPred = 'MILD_INJURY';
        }
        
        int severityScore = 0;
        String tier = 'MILD';
        if (highestUrgency == 'CRITICAL') {
          severityScore = 85;
          tier = 'SEVERE';
        } else if (highestUrgency == 'MEDIUM') {
          severityScore = 45;
          tier = 'MEDIUM';
        } else if (highestUrgency == 'LOW') {
          severityScore = 20;
          tier = 'MILD';
        }

        final analysis = AnalysisResult(
           topPrediction: topPred,
           topConfidence: 100.0,
           allScores: {
             'SEVERE_INJURY': highestUrgency == 'CRITICAL' ? 100.0 : 0.0,
             'MILD_INJURY': highestUrgency == 'MEDIUM' ? 100.0 : 0.0,
             'SAFE': highestUrgency == 'SAFE' || highestUrgency == 'LOW' ? 100.0 : 0.0,
           },
           severityScore: severityScore,
           tier: tier,
           requiresDispatch: analysisMap['requires_dispatch'] as bool? ?? false,
           multiFrameStatus: (analysisMap['requires_dispatch'] as bool? ?? false) ? 'EMERGENCY_CONFIRMED' : 'MONITORING',
           confirmedEmergency: analysisMap['requires_dispatch'] as bool? ?? false,
        );

        DispatchReport? dispatch;
        if (body['dispatch'] != null) {
          dispatch = DispatchReport.fromJson(body['dispatch'] as Map<String, dynamic>);
        }
        return ApiResponse(analysis: analysis, dispatch: dispatch);
      } else {
        return ApiResponse(
          analysis: AnalysisResult.empty(),
          error: 'خطأ في خادم الإحداثيات: ${response.statusCode}',
        );
      }
    } catch (e) {
      return ApiResponse(
        analysis: AnalysisResult.empty(),
        error: 'خطأ في إرسال الإحداثيات: $e',
      );
    }
  }

  // ── Private Helpers ─────────────────────────────────────────────────

  static Future<ApiResponse> _analyzeFrame(
    String endpoint, String base64Image, double lat, double lon,
  ) async {
    try {
      final bodyStr = jsonEncode({
        'image_base64': base64Image,
        'gps_lat': lat,
        'gps_lon': lon,
      });
      final signature = SignatureService.calculateSignature(bodyStr);

      final response = await http
          .post(
            Uri.parse('$_baseUrl$endpoint'),
            headers: {
              'Content-Type': 'application/json',
              'X-Inqaz-API-Key': SignatureService.apiKey,
              'X-Inqaz-Signature': signature,
            },
            body: bodyStr,
          )
          .timeout(const Duration(seconds: 15));

      if (response.statusCode == 200) {
        final body = jsonDecode(response.body) as Map<String, dynamic>;
        final analysis = AnalysisResult.fromJson(
          body['analysis'] as Map<String, dynamic>? ?? {},
        );
        DispatchReport? dispatch;
        if (body['dispatch'] != null) {
          dispatch = DispatchReport.fromJson(body['dispatch'] as Map<String, dynamic>);
        }
        return ApiResponse(analysis: analysis, dispatch: dispatch);
      } else {
        return ApiResponse(
          analysis: AnalysisResult.empty(),
          error: 'خطأ في الخادم: ${response.statusCode}',
        );
      }
    } catch (e) {
      return ApiResponse(
        analysis: AnalysisResult.empty(),
        error: 'خطأ في الاتصال: $e',
      );
    }
  }

  static Future<ApiBatchResponse> _analyzeBatch(
    String endpoint, List<String> images, double lat, double lon,
  ) async {
    try {
      final response = await http
          .post(
            Uri.parse('$_baseUrl$endpoint'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({
              'images_base64': images,
              'gps_lat': lat,
              'gps_lon': lon,
            }),
          )
          .timeout(const Duration(seconds: 30));

      if (response.statusCode == 200) {
        final body = jsonDecode(response.body) as Map<String, dynamic>;
        final finalAnalysis = AnalysisResult.fromJson(
          body['final_analysis'] as Map<String, dynamic>? ?? {},
        );
        DispatchReport? dispatch;
        if (body['dispatch'] != null) {
          dispatch = DispatchReport.fromJson(body['dispatch'] as Map<String, dynamic>);
        }
        return ApiBatchResponse(
          frameCount: (body['frame_count'] as num?)?.toInt() ?? 0,
          finalAnalysis: finalAnalysis,
          dispatch: dispatch,
        );
      } else {
        return ApiBatchResponse(
          frameCount: 0,
          finalAnalysis: AnalysisResult.empty(),
          error: 'خطأ في الخادم: ${response.statusCode}',
        );
      }
    } catch (e) {
      return ApiBatchResponse(
        frameCount: 0,
        finalAnalysis: AnalysisResult.empty(),
        error: 'خطأ في الاتصال: $e',
      );
    }
  }
}

/// Response wrapper for single-frame analysis.
class ApiResponse {
  final AnalysisResult analysis;
  final DispatchReport? dispatch;
  final String? error;

  ApiResponse({required this.analysis, this.dispatch, this.error});

  bool get hasError => error != null;
  bool get hasDispatch => dispatch != null;
}

/// Response wrapper for batch analysis.
class ApiBatchResponse {
  final int frameCount;
  final AnalysisResult finalAnalysis;
  final DispatchReport? dispatch;
  final String? error;

  ApiBatchResponse({
    required this.frameCount,
    required this.finalAnalysis,
    this.dispatch,
    this.error,
  });

  bool get hasError => error != null;
  bool get hasDispatch => dispatch != null;
}
