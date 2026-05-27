import 'package:flutter/material.dart';
import 'package:camera/camera.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'screens/home_screen.dart';
import 'theme.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final cameras = await availableCameras();
  runApp(
    ProviderScope(
      child: InqazApp(cameras: cameras),
    ),
  );
}



class InqazApp extends StatelessWidget {
  final List<CameraDescription> cameras;

  const InqazApp({Key? key, required this.cameras}) : super(key: key);

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'إنقاذ',
      debugShowCheckedModeBanner: false,
      theme: InqazTheme.darkTheme,
      // Force RTL for Arabic-first UI
      builder: (context, child) {
        return Directionality(
          textDirection: TextDirection.rtl,
          child: child!,
        );
      },
      home: HomeScreen(cameras: cameras),
    );
  }
}
