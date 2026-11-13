import 'package:flutter/material.dart';

class StatusLed extends StatelessWidget {
  const StatusLed({super.key, required this.color, this.size = 9});
  final Color color;
  final double size;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        color: color,
        shape: BoxShape.circle,
        boxShadow: [
          BoxShadow(
            color: color.withValues(alpha: 0.6),
            blurRadius: 4,
            spreadRadius: 1,
          ),
        ],
      ),
    );
  }
}

class RiskPill extends StatelessWidget {
  const RiskPill({super.key, required this.level, required this.score});
  final String level;
  final double score;

  @override
  Widget build(BuildContext context) {
    Color bg;
    Color border;
    Color text;
    String label;

    final isHigh = level.toUpperCase() == 'HIGH' || score > 65;
    final isMod = level.toUpperCase() == 'MEDIUM' || level.toUpperCase() == 'MODERATE' || (score > 35 && score <= 65);

    if (isHigh) {
      bg = const Color(0xFFFEE2E2);
      border = const Color(0xFFFECACA);
      text = const Color(0xFFDC2626);
      label = '🔴 RISK: HIGH';
    } else if (isMod) {
      bg = const Color(0xFFFFF3E6);
      border = const Color(0xFFFFE0B5);
      text = const Color(0xFFD97706);
      label = '🟡 RISK: MODERATE';
    } else {
      bg = const Color(0xFFE0F2FE);
      border = const Color(0xFFBAE6FD);
      text = const Color(0xFF0284C7);
      label = '🟢 RISK: LOW';
    }

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(40),
        border: Border.all(color: border),
      ),
      child: Text(
        label,
        style: TextStyle(
          color: text,
          fontSize: 11,
          fontWeight: FontWeight.w700,
          letterSpacing: 0.3,
        ),
      ),
    );
  }
}

class StatCard extends StatelessWidget {
  const StatCard({
    super.key,
    required this.icon,
    required this.label,
    required this.value,
    required this.ledColor,
  });

  final String icon;
  final String label;
  final String value;
  final Color ledColor;

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 8),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(20),
          border: Border.all(color: const Color(0xFFEEF2F8)),
          boxShadow: const [
            BoxShadow(
              color: Color(0x0A000000),
              blurRadius: 10,
              offset: Offset(0, 4),
            ),
          ],
        ),
        child: Stack(
          children: [
            Column(
              children: [
                Text(icon, style: const TextStyle(fontSize: 22)),
                const SizedBox(height: 4),
                Text(
                  label,
                  style: const TextStyle(
                    fontSize: 10,
                    fontWeight: FontWeight.w600,
                    color: Color(0xFF5B6E8C),
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  value,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w800,
                    color: Color(0xFF1E293B),
                  ),
                ),
              ],
            ),
            Positioned(
              right: 4,
              bottom: 4,
              child: StatusLed(color: ledColor),
            ),
          ],
        ),
      ),
    );
  }
}

class PrototypeCard extends StatelessWidget {
  const PrototypeCard({
    super.key,
    required this.title,
    this.badgeText,
    this.badgeColor,
    this.badgeTextColor,
    required this.child,
    this.borderLeftColor,
  });

  final String title;
  final String? badgeText;
  final Color? badgeColor;
  final Color? badgeTextColor;
  final Widget child;
  final Color? borderLeftColor;

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(bottom: 16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(24),
        border: borderLeftColor != null
            ? Border(
                left: BorderSide(color: borderLeftColor!, width: 4),
                top: const BorderSide(color: Color(0xFFEEF2F8)),
                right: const BorderSide(color: Color(0xFFEEF2F8)),
                bottom: const BorderSide(color: Color(0xFFEEF2F8)),
              )
            : Border.all(color: const Color(0xFFEEF2F8)),
        boxShadow: const [
          BoxShadow(
            color: Color(0x0A000000),
            blurRadius: 14,
            offset: Offset(0, 4),
          ),
        ],
      ),
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Expanded(
                  child: Text(
                    title,
                    style: const TextStyle(
                      fontSize: 14,
                      fontWeight: FontWeight.w700,
                      color: Color(0xFF1E293B),
                    ),
                  ),
                ),
                if (badgeText != null)
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                    decoration: BoxDecoration(
                      color: badgeColor ?? const Color(0xFFEEF2FF),
                      borderRadius: BorderRadius.circular(30),
                    ),
                    child: Text(
                      badgeText!,
                      style: TextStyle(
                        fontSize: 10,
                        fontWeight: FontWeight.w700,
                        color: badgeTextColor ?? const Color(0xFF1A6D8F),
                      ),
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 14),
            child,
          ],
        ),
      ),
    );
  }
}
