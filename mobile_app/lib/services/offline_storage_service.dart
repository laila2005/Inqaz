import 'dart:convert';
import 'dart:async';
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

/// Representation of a discovered BLE adjacent highway peer node.
class BleMeshPeer {
  final String nodeId;
  final String vehicleType; // e.g., 'Patrol Car', 'Public Bus', 'Truck Mesh Node'
  final double proximity;   // in meters
  final bool hasConnectivity;

  BleMeshPeer({
    required this.nodeId,
    required this.vehicleType,
    required this.proximity,
    required this.hasConnectivity,
  });
}

/// Offline Storage and Automatic Synchronizer Service.
/// Persists incident payloads locally when connectivity is down
/// and handles synchronization when connection is re-established.
class OfflineStorageService {
  static const String _queueKey = 'inqaz_offline_queue';
  static bool _isSyncing = false;

  // Stream controller to notify UI of newly discovered BLE peers
  static final _peerController = StreamController<List<BleMeshPeer>>.broadcast();
  static Stream<List<BleMeshPeer>> get peerStream => _peerController.stream;
  static final List<BleMeshPeer> _discoveredPeers = [];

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
        print("💾 [Offline Cache] Saved incident to local Shared Queue.");
        print("   - Queue Size: ${currentQueue.length}");
        print("   - Mode: $mode | Lat/Lon: $lat, $lon");
      }

      // Automatically initiate BLE peer discovery when offline queue populates
      BleMeshRelayService.startDiscovery();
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

  /// Clear the local offline queue.
  static Future<void> clearQueue() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_queueKey);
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

/// Strategic ad-hoc BLE Nearby Mesh Discoverer & Relay Synchronization Manager.
class BleMeshRelayService {
  static Timer? _discoveryTimer;
  static bool _isDiscovering = false;

  /// Start background ad-hoc discoverability scanning.
  static void startDiscovery() {
    if (_isDiscovering) return;
    _isDiscovering = true;

    if (kDebugMode) {
      print("📶 [BLE Mesh] Initiating background BLE ad-hoc peer scan...");
    }

    _discoveryTimer = Timer.periodic(const Duration(seconds: 4), (timer) {
      // Simulate discovering a passing vehicle equipped with Inqaz Mesh receiver
      final List<String> mockIds = ["Cairo-Alex Patrol #12", "Truck Node #8", "Desert Ambulance #3"];
      final List<String> mockVehicles = ["Security Patrol", "Transport Truck", "Trauma Rescue Vehicle"];
      
      final index = timer.tick % mockIds.length;
      final peer = BleMeshPeer(
        nodeId: mockIds[index],
        vehicleType: mockVehicles[index],
        proximity: 10.0 + (timer.tick * 5.0) % 50.0,
        hasConnectivity: index == 0, // Patrol cars usually carry satellite links
      );

      OfflineStorageService._discoveredPeers.clear();
      OfflineStorageService._discoveredPeers.add(peer);
      OfflineStorageService._peerController.add(List.from(OfflineStorageService._discoveredPeers));

      if (kDebugMode) {
        print("📶 [BLE Mesh] Discovered adjacent peer node: ${peer.nodeId} (${peer.vehicleType})");
        print("   - Proximity: ${peer.proximity.toStringAsFixed(1)}m | satellite Link: ${peer.hasConnectivity}");
      }

      // If peer has satellite/cellular connectivity, sync and dispatch immediately!
      if (peer.hasConnectivity) {
        relayDataToPeer(peer);
      }
    });
  }

  /// Stop scanning and release resources.
  static void stopDiscovery() {
    _discoveryTimer?.cancel();
    _isDiscovering = false;
    OfflineStorageService._discoveredPeers.clear();
    OfflineStorageService._peerController.add([]);
  }

  /// Relay queued incident packets to the discovered peer node via BLE mesh.
  static Future<void> relayDataToPeer(BleMeshPeer peer) async {
    final queue = await OfflineStorageService.getQueue();
    if (queue.isEmpty) return;

    if (kDebugMode) {
      print("⚡ [BLE Mesh Relay] Daisy-chaining ${queue.length} incidents to peer: ${peer.nodeId}...");
    }

    // Simulate BLE byte-packet stream transfer
    await Future.delayed(const Duration(milliseconds: 800));

    if (kDebugMode) {
      print("✅ [BLE Mesh Relay] Packets successfully transfered to ${peer.nodeId}!");
    }

    if (peer.hasConnectivity) {
      if (kDebugMode) {
        print("🌍 [BLE Mesh Relay] Discovered peer has connectivity. Triggering remote Supabase Sync...");
      }
      // Trigger automatic background synchronization representing the upload from the peer node!
      await OfflineStorageService.triggerSync();
    }
  }
}

extension DateTimeIso on DateTime {
  String toIsoformatString() {
    return toUtc().toIso8601String();
  }
}
