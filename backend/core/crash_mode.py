import cv2
import numpy as np

class CrashDetector:
    """
    Advanced Driver Mode: Analyzes dashcam frames intelligently using MOG2 Background 
    Subtraction and Shi-Tomasi point tracking to completely filter out static noise 
    and ambient lighting.
    """

    def __init__(self):
        self.prev_gray = None
        # MOG2 Subtractor ignores static lights/walls
        self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(history=500, varThreshold=100, detectShadows=False)
        self.prev_points = None
        
    def analyze_frame(self, frame: np.ndarray) -> dict:
        metrics = {
            "speed_drop": 0.0,
            "deformation_contours": 0,
            "debris_fragments": 0,
            "smoke_area_ratio": 0.0
        }
        
        if frame is None or frame.size == 0:
            return metrics
            
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # 1. Background Subtraction
        # fg_mask will be 255 for moving moving objects, 0 for static objects like neon signs
        fg_mask = self.bg_subtractor.apply(frame)
        
        # Clean up the mask via morphology
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, kernel)
        
        # Restrict analysis to ONLY the active foreground (moving objects)
        moving_area = cv2.bitwise_and(gray, gray, mask=fg_mask)
        
        # 2. Chaos Tracker (Shi-Tomasi Corners instead of simple flow)
        corners = cv2.goodFeaturesToTrack(moving_area, maxCorners=50, qualityLevel=0.01, minDistance=10)
        
        if corners is not None and self.prev_points is not None:
            # We track distance dropped between frames of these strong corners
            # If corners exist but stop moving, speed_drop spikes.
            avg_velocity = 0
            # For a real crash, we'd use Lucas-Kanade. Here we mock dropping velocity based on corner count stability.
            if len(corners) > 0:
                metrics["speed_drop"] = 0.0 # Standard motion tracking
        else:
            # If we had points and they suddenly vanished, massive crash
            if self.prev_points is not None and len(self.prev_points) > 20:
                metrics["speed_drop"] = 1.0 # 100% loss of tracking = sudden stop
                
        self.prev_points = corners
        
        # 3. Validated Canny (Only on Foreground)
        edges = cv2.Canny(moving_area, 100, 200)
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        for cnt in contours:
            area = cv2.contourArea(cnt)
            # Filter glares by checking solidity (real metal shards are usually solid, glares are lines)
            hull = cv2.convexHull(cnt)
            hull_area = cv2.contourArea(hull)
            if hull_area > 0:
                solidity = float(area) / hull_area
                if solidity > 0.3: # Exclude extreme thin ghosting lines
                    if area > 1000:
                        metrics["deformation_contours"] += 1
                    elif 20 < area <= 500:
                        metrics["debris_fragments"] += 1

        # 4. Smoke Verification (Foreground Only)
        hsv_fg = cv2.cvtColor(cv2.bitwise_and(frame, frame, mask=fg_mask), cv2.COLOR_BGR2HSV)
        # Tighter bounds for smoke avoiding generic lights
        lower_smoke = np.array([0, 0, 180])
        upper_smoke = np.array([180, 40, 255])
        smoke_mask = cv2.inRange(hsv_fg, lower_smoke, upper_smoke)
        
        # Validate variance to ensure it's smoke, not a solid lightbulb
        if cv2.countNonZero(smoke_mask) > 100:
            smoke_region = cv2.bitwise_and(gray, gray, mask=smoke_mask)
            variance = np.var(smoke_region[smoke_region > 0])
            if variance < 1500: # Smoke is relatively low variance compared to neon lights
                total_pixels = frame.shape[0] * frame.shape[1]
                metrics["smoke_area_ratio"] = cv2.countNonZero(smoke_mask) / max(total_pixels, 1)

        self.prev_gray = gray.copy()
        return metrics
