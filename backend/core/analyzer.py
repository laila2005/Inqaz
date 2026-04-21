class Analyzer:
    """
    Computes final severity scores for both modes based on pre-defined formulae.
    """

    @staticmethod
    def calculate_crash_severity(metrics: dict) -> int:
        """
        Score: Deform(40%) + Smoke(20%) + Parts(30%) + Speed(10%)
        """
        # Normalize inputs to 0-100 scales
        deform_norm = min((metrics.get("deformation_contours", 0) / 5.0) * 100, 100)
        smoke_norm = min(metrics.get("smoke_area_ratio", 0.0) * 1000, 100) # smoke covers 10% screen = 100
        parts_norm = min((metrics.get("debris_fragments", 0) / 20.0) * 100, 100)
        speed_norm = metrics.get("speed_drop", 0.0) * 100
        
        score = (0.4 * deform_norm) + (0.2 * smoke_norm) + (0.3 * parts_norm) + (0.1 * speed_norm)
        return int(max(0, min(100, score)))

    @staticmethod
    def calculate_injury_severity(metrics: dict) -> int:
        """
        Score: Blood(30%) + Motion(30%) + Pose(20%) + Skin(20%)
        """
        blood_norm = min((metrics.get("blood_ratio", 0.0) / 0.05) * 100, 100) # 5% blood = 100 severity
        motion_norm = metrics.get("immobility_score", 0.0) * 100
        pose_norm = 100 if metrics.get("pose_angle", 0.0) > 45 else 0 # Face down/horizontal = 100
        skin_norm = metrics.get("skin_intensity_drop", 0.0) * 100
        
        score = (0.3 * blood_norm) + (0.3 * motion_norm) + (0.2 * pose_norm) + (0.2 * skin_norm)
        return int(max(0, min(100, score)))

    @staticmethod
    def get_alert_tier(score: int) -> str:
        if score >= 71: return "SEVERE"
        if score >= 41: return "MEDIUM"
        return "MILD"
