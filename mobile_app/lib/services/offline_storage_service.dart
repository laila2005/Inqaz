import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'api_service.dart';

/// Representation of an incident queued locally due to connection drop.
class QueuedIncident {
  final String id;
  final String timestamp;
  final String mode; // 'crash' or 'injury'
  final String base64Image;
  final double lat;
  final double lon;
  int retryCount;

  QueuedIncident({
    required this.id,
    required this.timestamp,
    required this.mode,
    required this.base64Image,
    required this.lat,
    required this.lon,
    this.retryCount = 0,
  });

  Map<String, dynamic> toJson() => {
    'id': id,
    'timestamp': timestamp,
    'mode': mode,
    'base64Image': base64Image,
    'lat': lat,
    'lon': lon,
    'retryCount': retryCount,
  };

  factory QueuedIncident.fromJson(Map<String, dynamic> json) => QueuedIncident(
    id: json['id'] as String,
    timestamp: json['timestamp'] as String,
    mode: json['mode'] as String,
    base64Image: json['base64Image'] as String,
    lat: (json['lat'] as num).toDouble(),
    lon: (json['lon'] as num).toDouble(),
    retryCount: (json['retryCount'] as num?)?.toInt() ?? 0,
  );
}


/// Offline Storage and Automatic Synchronizer Service.
/// Persists incident payloads locally when connectivity is down
/// and handles synchronization when connection is re-established.
class OfflineStorageService {
  static const String _queueKey = 'inqaz_offline_queue';
  static bool _isSyncing = false;

  /// Queues an incident locally during connection failure.
  static Future<void> queueIncident({
    required String mode,
    required String base64Image,
    required double lat,
    required double lon,
  }) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final currentQueue = await getQueue();

      final newIncident = QueuedIncident(
        id: DateTime.now().millisecondsSinceEpoch.toString(),
        timestamp: DateTime.now().toIsoformatString(),
        mode: mode,
        base64Image: base64Image,
        lat: lat,
        lon: lon,
      );

      currentQueue.add(newIncident);
      await _saveQueue(prefs, currentQueue);

      if (kDebugMode) {
        print("💾 [Offline Cache] Saved incident to local SQLite Queue.");
        print("   - Queue Size: ${currentQueue.length}");
        print("   - Mode: $mode | Lat/Lon: $lat, $lon");
      }
    } catch (e) {
      if (kDebugMode) {
        print("⚠️ [Offline Storage] Error caching incident: $e");
      }
    }
  }

  /// Retrieves all currently queued incidents.
  static Future<List<QueuedIncident>> getQueue() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final String? rawData = prefs.getString(_queueKey);
      if (rawData == null) return [];

      final List<dynamic> jsonList = jsonDecode(rawData);
      return jsonList.map((item) => QueuedIncident.fromJson(item as Map<String, dynamic>)).toList();
    } catch (_) {
      return [];
    }
  }

  /// Trigger background sync. Attempts to upload queued items one by one.
  static Future<void> triggerSync() async {
    if (_isSyncing) return;
    _isSyncing = true;

    try {
      final queue = await getQueue();
      if (queue.isEmpty) {
        _isSyncing = false;
        return;
      }

      if (kDebugMode) {
        print("🔄 [Auto-Sync] Initiating upload for ${queue.length} cached incidents...");
      }

      final prefs = await SharedPreferences.getInstance();
      final List<QueuedIncident> remainingQueue = [];

      for (var incident in queue) {
        bool success = false;
        try {
          if (incident.mode == 'crash') {
            final response = await ApiService.analyzeCrash(
              incident.base64Image,
              gpsLat: incident.lat,
              gpsLon: incident.lon,
            );
            success = !response.hasError;
          } else {
            final response = await ApiService.analyzeInjury(
              incident.base64Image,
              gpsLat: incident.lat,
              gpsLon: incident.lon,
            );
            success = !response.hasError;
          }
        } catch (_) {
          success = false;
        }

        if (success) {
          if (kDebugMode) {
            print("✅ [Auto-Sync] Successfully synchronized offline incident (ID: ${incident.id})!");
          }
        } else {
          incident.retryCount++;
          if (incident.retryCount < 5) {
            remainingQueue.add(incident); // Keep in queue to retry later
          } else {
            if (kDebugMode) {
              print("❌ [Auto-Sync] Max retries exceeded for incident ${incident.id}. Discarding.");
            }
          }
        }
      }

      await _saveQueue(prefs, remainingQueue);
    } catch (e) {
      if (kDebugMode) {
        print("⚠️ [Auto-Sync] Sync operation failed: $e");
      }
    } finally {
      _isSyncing = false;
    }
  }

  // ── Helper ─────────────────────────────────────────────────────────

  static Future<void> _saveQueue(SharedPreferences prefs, List<QueuedIncident> queue) async {
    final List<Map<String, dynamic>> jsonList = queue.map((item) => item.toJson()).toList();
    await prefs.setString(_queueKey, jsonEncode(jsonList));
  }
}

extension DateTimeIso on DateTime {
  String toIsoformatString() {
    return toUtc().toIso8601String();
  }
}
