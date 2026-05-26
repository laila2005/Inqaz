import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../lib/services/offline_storage_service.dart';

void main() {
  // Ensure Flutter binding is initialized for SharedPreferences mock
  TestWidgetsFlutterBinding.ensureInitialized();

  group('Inqaz Mobile App Core — Local Persistence Queue Test Suite', () {
    const String queueKey = 'inqaz_offline_queue';

    setUp(() {
      // Initialize SharedPreferences with clean mock values before each test
      SharedPreferences.setMockInitialValues({});
    });

    test('1. QueuedIncident Model Serialization Validation', () {
      final incident = QueuedIncident(
        id: 'test_123',
        timestamp: '2026-05-26T21:00:00Z',
        mode: 'crash',
        base64Image: 'base64_encoded_payload_string',
        lat: 30.0444,
        lon: 31.2357,
        retryCount: 2,
      );

      // Verify toJson serialization
      final jsonMap = incident.toJson();
      expect(jsonMap['id'], 'test_123');
      expect(jsonMap['mode'], 'crash');
      expect(jsonMap['base64Image'], 'base64_encoded_payload_string');
      expect(jsonMap['lat'], 30.0444);
      expect(jsonMap['lon'], 31.2357);
      expect(jsonMap['retryCount'], 2);

      // Verify fromJson deserialization
      final parsedIncident = QueuedIncident.fromJson(jsonMap);
      expect(parsedIncident.id, incident.id);
      expect(parsedIncident.timestamp, incident.timestamp);
      expect(parsedIncident.mode, incident.mode);
      expect(parsedIncident.base64Image, incident.base64Image);
      expect(parsedIncident.lat, incident.lat);
      expect(parsedIncident.lon, incident.lon);
      expect(parsedIncident.retryCount, incident.retryCount);
    });

    test('2. Add Incidents to Local Offline Queue on signal loss', () async {
      // Confirm queue starts empty
      List<QueuedIncident> queue = await OfflineStorageService.getQueue();
      expect(queue.length, 0);

      // Queue first incident
      await OfflineStorageService.queueIncident(
        mode: 'crash',
        base64Image: 'b64_data_1',
        lat: 30.1234,
        lon: 31.5678,
      );

      queue = await OfflineStorageService.getQueue();
      expect(queue.length, 1);
      expect(queue.first.mode, 'crash');
      expect(queue.first.base64Image, 'b64_data_1');
      expect(queue.first.lat, 30.1234);
      expect(queue.first.lon, 31.5678);

      // Queue second incident
      await OfflineStorageService.queueIncident(
        mode: 'injury',
        base64Image: 'b64_data_2',
        lat: 29.9792,
        lon: 31.1342,
      );

      queue = await OfflineStorageService.getQueue();
      expect(queue.length, 2);
      expect(queue[1].mode, 'injury');
      expect(queue[1].base64Image, 'b64_data_2');
      expect(queue[1].lat, 29.9792);
      expect(queue[1].lon, 31.1342);
    });

    test('3. Verify SharedPreferences Raw JSON String Storage structure', () async {
      await OfflineStorageService.queueIncident(
        mode: 'crash',
        base64Image: 'encoded_bytes',
        lat: 30.0444,
        lon: 31.2357,
      );

      final prefs = await SharedPreferences.getInstance();
      final rawString = prefs.getString(queueKey);
      expect(rawString, isNotNull);

      final decoded = jsonDecode(rawString!) as List<dynamic>;
      expect(decoded.length, 1);
      expect(decoded.first['mode'], 'crash');
      expect(decoded.first['base64Image'], 'encoded_bytes');
    });

    test('4. Automatic Discard on Maximum Retry Threshold Exceeded', () async {
      // Seed a failed incident with 4 retries already executed
      final prefs = await SharedPreferences.getInstance();
      final failedIncident = QueuedIncident(
        id: 'failed_999',
        timestamp: '2026-05-26T21:00:00Z',
        mode: 'injury',
        base64Image: 'bytes',
        lat: 30.0,
        lon: 31.0,
        retryCount: 4, // 5th failure should drop it
      );

      await prefs.setString(queueKey, jsonEncode([failedIncident.toJson()]));

      // Verify the setup
      List<QueuedIncident> queue = await OfflineStorageService.getQueue();
      expect(queue.length, 1);
      expect(queue.first.id, 'failed_999');

      // Trigger sync sweep (simulate complete API network failure)
      await OfflineStorageService.triggerSync();

      // Check queue status: item should be discarded since retryCount reaches 5
      queue = await OfflineStorageService.getQueue();
      expect(queue.length, 0);
    });
  });
}
