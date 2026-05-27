import 'dart:async';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'location_service.dart';
import 'offline_storage_service.dart';
import 'isolate_inference_service.dart';

// ── GPS Location State Decoupler ─────────────────────────────────────────────

class LocationState {
  final double latitude;
  final double longitude;
  final bool isUpdating;

  const LocationState({
    required this.latitude,
    required this.longitude,
    this.isUpdating = false,
  });
}

class LocationNotifier extends StateNotifier<LocationState> {
  LocationNotifier()
      : super(LocationState(
          latitude: LocationService.lastLat,
          longitude: LocationService.lastLon,
        ));

  /// Requests location permissions, queries sensor, and broadcasts updated coordinates
  Future<void> refreshLocation() async {
    state = LocationState(
      latitude: state.latitude,
      longitude: state.longitude,
      isUpdating: true,
    );
    
    await LocationService.updateLocation();
    
    state = LocationState(
      latitude: LocationService.lastLat,
      longitude: LocationService.lastLon,
      isUpdating: false,
    );
  }
}

final locationProvider = StateNotifierProvider<LocationNotifier, LocationState>((ref) {
  return LocationNotifier();
});

// ── BLE Nearby Mesh State Decoupler ──────────────────────────────────────────

class BleMeshState {
  final List<BleMeshPeer> peers;
  final bool isScanning;

  const BleMeshState({
    required this.peers,
    required this.isScanning,
  });
}

class BleMeshNotifier extends StateNotifier<BleMeshState> {
  StreamSubscription? _subscription;

  BleMeshNotifier() : super(const BleMeshState(peers: [], isScanning: false));

  /// Starts background ad-hoc nearby scans and listens to discovered node streams
  void startScanning() {
    if (state.isScanning) return;
    
    state = BleMeshState(peers: state.peers, isScanning: true);
    BleMeshRelayService.startDiscovery();
    
    _subscription?.cancel();
    _subscription = OfflineStorageService.peerStream.listen((peersList) {
      state = BleMeshState(peers: peersList, isScanning: true);
    });
  }

  /// Cancels mesh scanners and closes ad-hoc network discovery layers
  void stopScanning() {
    BleMeshRelayService.stopDiscovery();
    _subscription?.cancel();
    _subscription = null;
    if (mounted) {
      state = const BleMeshState(peers: [], isScanning: false);
    }
  }

  @override
  void dispose() {
    stopScanning();
    super.dispose();
  }
}

final bleMeshProvider = StateNotifierProvider<BleMeshNotifier, BleMeshState>((ref) {
  return BleMeshNotifier();
});

// ── Background Isolate ML Service Provider ───────────────────────────────────

class IsolateInferenceNotifier extends StateNotifier<bool> {
  IsolateInferenceNotifier() : super(false) {
    _init();
  }

  Future<void> _init() async {
    final service = IsolateInferenceService();
    if (!service.isReady) {
      await service.initialize();
    }
    if (mounted) {
      state = service.isReady;
    }
  }

  @override
  void dispose() {
    IsolateInferenceService().dispose();
    super.dispose();
  }
}

final isolateInferenceProvider = StateNotifierProvider<IsolateInferenceNotifier, bool>((ref) {
  return IsolateInferenceNotifier();
});

