/// Typed model for the v2.0 emergency dispatch response.
class DispatchedService {
  final String serviceName;
  final String emergencyNumber;
  final int unitsDeployed;
  final String message;
  final String status;

  DispatchedService({
    required this.serviceName,
    required this.emergencyNumber,
    required this.unitsDeployed,
    required this.message,
    required this.status,
  });

  factory DispatchedService.fromJson(Map<String, dynamic> json) {
    return DispatchedService(
      serviceName: json['service_name'] ?? '',
      emergencyNumber: json['emergency_number'] ?? '',
      unitsDeployed: (json['units_deployed'] as num?)?.toInt() ?? 1,
      message: json['message'] ?? '',
      status: json['status'] ?? 'UNKNOWN',
    );
  }
}

class DispatchReport {
  final String timestamp;
  final String sceneClassification;
  final String aiConfidence;
  final int severityScore;
  final String severityTier;
  final String multiFrameStatus;
  final bool emergencyConfirmed;
  final String priority;
  final String arabicSummary;
  final double gpsLat;
  final double gpsLon;
  final String googleMapsLink;
  final List<DispatchedService> services;
  final String mode;
  final String action;

  DispatchReport({
    required this.timestamp,
    required this.sceneClassification,
    required this.aiConfidence,
    required this.severityScore,
    required this.severityTier,
    required this.multiFrameStatus,
    required this.emergencyConfirmed,
    required this.priority,
    required this.arabicSummary,
    required this.gpsLat,
    required this.gpsLon,
    required this.googleMapsLink,
    required this.services,
    required this.mode,
    required this.action,
  });

  factory DispatchReport.fromJson(Map<String, dynamic> json) {
    final gps = json['gps'] as Map<String, dynamic>? ?? {};
    final servicesList = (json['dispatched_services'] as List? ?? [])
        .map((s) => DispatchedService.fromJson(s as Map<String, dynamic>))
        .toList();

    return DispatchReport(
      timestamp: json['timestamp'] ?? '',
      sceneClassification: json['scene_classification'] ?? '',
      aiConfidence: json['ai_confidence'] ?? '0%',
      severityScore: (json['severity_score'] as num?)?.toInt() ?? 0,
      severityTier: json['severity_tier'] ?? 'MILD',
      multiFrameStatus: json['multi_frame_status'] ?? '',
      emergencyConfirmed: json['emergency_confirmed'] ?? false,
      priority: json['priority'] ?? 'NONE',
      arabicSummary: json['arabic_summary'] ?? '',
      gpsLat: (gps['lat'] as num?)?.toDouble() ?? 0,
      gpsLon: (gps['lon'] as num?)?.toDouble() ?? 0,
      googleMapsLink: json['google_maps_link'] ?? '',
      services: servicesList,
      mode: json['mode'] ?? 'SIMULATION',
      action: json['action'] ?? 'NO_DISPATCH_REQUIRED',
    );
  }
}
