import 'package:flutter/material.dart';
import '../theme.dart';

/// Animated circular severity gauge (0-100) with color gradient.
class SeverityGauge extends StatelessWidget {
  final int score;
  final String tier;
  final double size;

  const SeverityGauge({
    Key? key,
    required this.score,
    required this.tier,
    this.size = 160,
  }) : super(key: key);

  @override
  Widget build(BuildContext context) {
    final color = InqazTheme.severityColor(score);

    return SizedBox(
      width: size,
      height: size,
      child: Stack(
        alignment: Alignment.center,
        children: [
          // Background ring
          SizedBox(
            width: size,
            height: size,
            child: CircularProgressIndicator(
              value: 1.0,
              strokeWidth: 10,
              color: InqazTheme.cardBorder.withOpacity(0.3),
            ),
          ),
          // Animated foreground ring
          TweenAnimationBuilder<double>(
            tween: Tween(begin: 0, end: score / 100.0),
            duration: const Duration(milliseconds: 800),
            curve: Curves.easeOutCubic,
            builder: (context, value, _) {
              return SizedBox(
                width: size,
                height: size,
                child: CircularProgressIndicator(
                  value: value,
                  strokeWidth: 10,
                  strokeCap: StrokeCap.round,
                  color: color,
                  backgroundColor: Colors.transparent,
                ),
              );
            },
          ),
          // Center text
          Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TweenAnimationBuilder<int>(
                tween: IntTween(begin: 0, end: score),
                duration: const Duration(milliseconds: 800),
                builder: (context, value, _) {
                  return Text(
                    '$value%',
                    style: TextStyle(
                      fontSize: size * 0.22,
                      fontWeight: FontWeight.w800,
                      color: color,
                    ),
                  );
                },
              ),
              Text(
                InqazTheme.tierArabic(tier),
                style: TextStyle(
                  fontSize: size * 0.1,
                  fontWeight: FontWeight.w600,
                  color: InqazTheme.textSecondary,
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
