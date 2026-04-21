import 'package:geolocator/geolocator.dart';

/// Handles real GPS location from the phone's sensor.
class LocationService {
  static double lastLat = 30.0444; // Default: Cairo
  static double lastLon = 31.2357;

  /// Request location permission and get the current coordinates.
  /// Falls back to Cairo defaults if permission is denied or unavailable.
  static Future<void> updateLocation() async {
    try {
      // Check if location services are enabled
      bool serviceEnabled = await Geolocator.isLocationServiceEnabled();
      if (!serviceEnabled) return;

      // Check permission
      LocationPermission permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) {
        permission = await Geolocator.requestPermission();
        if (permission == LocationPermission.denied) return;
      }
      if (permission == LocationPermission.deniedForever) return;

      // Get position
      final position = await Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(
          accuracy: LocationAccuracy.high,
          timeLimit: Duration(seconds: 5),
        ),
      );

      lastLat = position.latitude;
      lastLon = position.longitude;
    } catch (_) {
      // Silently fall back to defaults
    }
  }
}
