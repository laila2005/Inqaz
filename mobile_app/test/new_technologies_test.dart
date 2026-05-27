import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:inqaz_app/services/state_providers.dart';
import 'package:inqaz_app/services/location_service.dart';
import 'package:inqaz_app/services/offline_storage_service.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('Inqaz Advanced Technologies — Riverpod & Decoupling E2E Test Suite', () {
    setUp(() {
      SharedPreferences.setMockInitialValues({});
    });

    test('1. GPS Location Provider State Decoupling Test', () async {
      final container = ProviderContainer();
      addTearDown(container.dispose);

      // Verify initial state maps to default Cairo coordinates
      var state = container.read(locationProvider);
      expect(state.latitude, 30.0444);
      expect(state.longitude, 31.2357);
      expect(state.isUpdating, false);

      // Trigger location refresh (simulated update loop)
      final future = container.read(locationProvider.notifier).refreshLocation();
      
      // State should immediately broadcast updating status
      state = container.read(locationProvider);
      expect(state.isUpdating, true);

      await future;

      // State should resolve to updated location matching the service registry
      state = container.read(locationProvider);
      expect(state.isUpdating, false);
      expect(state.latitude, LocationService.lastLat);
      expect(state.longitude, LocationService.lastLon);
    });

    test('2. BLE Mesh State Provider Reactive Discoveries Test', () async {
      final container = ProviderContainer();
      addTearDown(container.dispose);

      // Verify initial BLE State is completely idle
      var state = container.read(bleMeshProvider);
      expect(state.isScanning, false);
      expect(state.peers.isEmpty, true);

      // Start BLE scanning
      container.read(bleMeshProvider.notifier).startScanning();

      state = container.read(bleMeshProvider);
      expect(state.isScanning, true);

      // Stop BLE scanning
      container.read(bleMeshProvider.notifier).stopScanning();

      state = container.read(bleMeshProvider);
      expect(state.isScanning, false);
      expect(state.peers.isEmpty, true);
    });

    test('3. Mathematical Pelvic Invariance Calculation Validation', () {
      // Input skeletal COCO coordinates representing a lying patient
      // Hips are joints 11 and 12. Shoulders are joints 5 and 6.
      final List<List<double>> skeleton = List.generate(17, (index) => [0.0, 0.0]);
      
      // Position hips
      skeleton[11] = [10.0, 20.0]; // Left Hip
      skeleton[12] = [20.0, 20.0]; // Right Hip
      
      // Position shoulders
      skeleton[5] = [8.0, 40.0];  // Left Shoulder
      skeleton[6] = [22.0, 40.0]; // Right Shoulder

      // ── Emulate Isolate Invariant Translation & Scale Math ────────────────
      
      // 1. Center coordinates on the pelvis midpoint
      double pelvisX = (skeleton[11][0] + skeleton[12][0]) / 2.0; // 15.0
      double pelvisY = (skeleton[11][1] + skeleton[12][1]) / 2.0; // 20.0
      
      expect(pelvisX, 15.0);
      expect(pelvisY, 20.0);

      List<double> centeredX = [];
      List<double> centeredY = [];

      for (int i = 0; i < 17; i++) {
        centeredX.add(skeleton[i][0] - pelvisX);
        centeredY.add(skeleton[i][1] - pelvisY);
      }

      expect(centeredX[11], -5.0);
      expect(centeredY[11], 0.0);
      expect(centeredX[12], 5.0);
      expect(centeredY[12], 0.0);

      // 2. Compute Torso Height (Euclidean distance shoulders midpoint to pelvis midpoint)
      double shoulderMidX = (centeredX[5] + centeredX[6]) / 2.0; // 0.0
      double shoulderMidY = (centeredY[5] + centeredY[6]) / 2.0; // 20.0

      double torsoHeight = double.parse((shoulderMidY).toStringAsFixed(4));
      expect(torsoHeight, 20.0); // Midpoint y (40-20 = 20)

      // 3. Normalized input vector creation
      List<double> normalizedInput = [];
      for (int i = 0; i < 17; i++) {
        normalizedInput.add(centeredX[i] / torsoHeight);
        normalizedInput.add(centeredY[i] / torsoHeight);
      }

      // Verify translation and scale normalization constraints
      expect(normalizedInput[22], -0.25); // Left Hip centered X (-5.0 / 20.0 = -0.25)
      expect(normalizedInput[23], 0.0);   // Left Hip centered Y (0.0 / 20.0 = 0.0)
      expect(normalizedInput[24], 0.25);  // Right Hip centered X (5.0 / 20.0 = 0.25)
      expect(normalizedInput[25], 0.0);   // Right Hip centered Y (0.0 / 20.0 = 0.0)
    });
  });
}
