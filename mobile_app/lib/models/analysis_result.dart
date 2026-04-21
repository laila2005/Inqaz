/// Typed model for the v2.0 CLIP AI analysis response.
class AnalysisResult {
  final String topPrediction;
  final double topConfidence;
  final Map<String, double> allScores;
  final int severityScore;
  final String tier;
  final bool requiresDispatch;
  final String multiFrameStatus;
  final bool confirmedEmergency;
  final int framesAnalyzed;
  final int dangerFrameCount;
  final double averageSeverity;
  final String dominantPrediction;

  AnalysisResult({
    required this.topPrediction,
    required this.topConfidence,
    required this.allScores,
    required this.severityScore,
    required this.tier,
    required this.requiresDispatch,
    required this.multiFrameStatus,
    required this.confirmedEmergency,
    this.framesAnalyzed = 0,
    this.dangerFrameCount = 0,
    this.averageSeverity = 0,
    this.dominantPrediction = '',
  });

  factory AnalysisResult.fromJson(Map<String, dynamic> json) {
    final rawScores = json['all_scores'] as Map<String, dynamic>? ?? {};
    final scores = rawScores.map((k, v) => MapEntry(k, (v as num).toDouble()));

    return AnalysisResult(
      topPrediction: json['top_prediction'] ?? 'SAFE',
      topConfidence: (json['top_confidence'] as num?)?.toDouble() ?? 0.0,
      allScores: scores,
      severityScore: (json['severity_score'] as num?)?.toInt() ?? 0,
      tier: json['tier'] ?? 'MILD',
      requiresDispatch: json['requires_dispatch'] ?? false,
      multiFrameStatus: json['multi_frame_status'] ?? 'UNKNOWN',
      confirmedEmergency: json['confirmed_emergency'] ?? false,
      framesAnalyzed: (json['frames_analyzed'] as num?)?.toInt() ?? 0,
      dangerFrameCount: (json['danger_frame_count'] as num?)?.toInt() ?? 0,
      averageSeverity: (json['average_severity'] as num?)?.toDouble() ?? 0.0,
      dominantPrediction: json['dominant_prediction'] ?? '',
    );
  }

  /// Empty/default result for initial state
  factory AnalysisResult.empty() {
    return AnalysisResult(
      topPrediction: 'SAFE',
      topConfidence: 0,
      allScores: {},
      severityScore: 0,
      tier: 'MILD',
      requiresDispatch: false,
      multiFrameStatus: 'INITIALIZING',
      confirmedEmergency: false,
    );
  }
}
