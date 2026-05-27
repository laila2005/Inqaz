import 'dart:convert';
import 'package:crypto/crypto.dart';

/// Cryptographic signing service for Inqaz secure API communications.
class SignatureService {
  // Pre-shared API Key and Secret matching the backend 'DEVICE_REGISTRY' for the testing unit
  static const String apiKey = 'DEV-KEY-9948a2';
  static const String secretKey = 'inqaz_super_secret_shared_device_hash_key';

  /// Computes the HMAC-SHA256 signature for a serialized JSON body string.
  static String calculateSignature(String body) {
    final keyBytes = utf8.encode(secretKey);
    final bodyBytes = utf8.encode(body);
    final hmac = Hmac(sha256, keyBytes);
    final digest = hmac.convert(bodyBytes);
    return digest.toString(); // Output is hex-encoded
  }
}
