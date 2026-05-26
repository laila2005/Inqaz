import 'dart:async';
import 'package:flutter/material.dart';
import '../services/api_service.dart';
import '../services/offline_storage_service.dart';
import '../theme.dart';

/// Small pill-shaped indicator showing whether the AI server is reachable.
class ConnectionIndicator extends StatefulWidget {
  const ConnectionIndicator({Key? key}) : super(key: key);

  @override
  State<ConnectionIndicator> createState() => _ConnectionIndicatorState();
}

class _ConnectionIndicatorState extends State<ConnectionIndicator> {
  bool _isConnected = false;
  bool _isChecking = true;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _checkConnection();
    // Periodic check every 10 seconds
    _timer = Timer.periodic(const Duration(seconds: 10), (_) => _checkConnection());
  }

  Future<void> _checkConnection() async {
    if (!mounted) return;
    setState(() => _isChecking = true);

    final status = await ApiService.checkStatus();
    final wasConnected = _isConnected;
    final nowConnected = status != null;

    if (mounted) {
      setState(() {
        _isConnected = nowConnected;
        _isChecking = false;
      });

      // Enterprise Auto-Sync: Automatically sync queued events on reconnection!
      if (!wasConnected && nowConnected) {
        OfflineStorageService.triggerSync();
      }
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final color = _isChecking
        ? InqazTheme.monitoring
        : _isConnected
            ? InqazTheme.online
            : InqazTheme.offline;

    final label = _isChecking
        ? 'Connecting...'
        : _isConnected
            ? 'Server Connected'
            : 'Server Offline';

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
      decoration: BoxDecoration(
        color: color.withOpacity(0.12),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: color.withOpacity(0.4)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (_isChecking)
            SizedBox(
              width: 10,
              height: 10,
              child: CircularProgressIndicator(
                strokeWidth: 2,
                color: color,
              ),
            )
          else
            Container(
              width: 8,
              height: 8,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: color,
                boxShadow: [
                  BoxShadow(color: color.withOpacity(0.5), blurRadius: 6),
                ],
              ),
            ),
          const SizedBox(width: 8),
          Text(
            label,
            style: TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w600,
              color: color,
            ),
          ),
        ],
      ),
    );
  }
}
