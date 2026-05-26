import json
from typing import Dict, List

class SituationalReasoner:
    """
    Inqaz Smart Situational Reasoner.
    
    Fuses multiple independent AI sensor signals (scene predictions, posture triage counts, 
    environmental markers, and GPS data) to formulate a comprehensive, human-readable 
    situational emergency brief in both Arabic and English.
    """
    
    @staticmethod
    def analyze_situation(
        scene_class: str,
        scene_confidence: float,
        mci_triage: Dict[str, int],
        location_meta: Dict[str, dynamic] = None
    ) -> Dict[str, dynamic]:
        """
        Analyze the whole crisis situation and generate actionable briefs, hazard levels,
        and next-step instructions.
        """
        location_meta = location_meta or {}
        
        # Calculate totals
        red_count = mci_triage.get("red", 0)
        yellow_count = mci_triage.get("yellow", 0)
        green_count = mci_triage.get("green", 0)
        black_count = mci_triage.get("black", 0)
        total_casualties = red_count + yellow_count + green_count + black_count
        
        # Determine overall severity tier
        overall_severity = "LOW"
        if red_count > 0 or scene_class in ["fire", "collapsed_building"]:
            overall_severity = "CRITICAL"
        elif yellow_count > 0 or scene_class in ["traffic_accident", "flood"]:
            overall_severity = "MEDIUM"
            
        # Determine environmental hazards
        hazards_ar = []
        hazards_en = []
        
        if scene_class == "fire":
            hazards_ar.append("🔥 حريق نشط - خطر انفجار وخانق غازي")
            hazards_en.append("🔥 Active fire - Risk of explosion and toxic gas inhalation")
        elif scene_class == "collapsed_building":
            hazards_ar.append("🏗️ انهيار هيكلي - خطر ارتداد الأنقاض وسقوط حطام إضافي")
            hazards_en.append("🏗️ Structural collapse - Risk of debris shifts and falling rubble")
        elif scene_class == "traffic_accident":
            hazards_ar.append("🚗 حطام سيارات - خطر تسريب وقود وتصادمات ثانوية")
            hazards_en.append("🚗 Vehicle wreckage - Risk of fuel leakage and secondary collisions")
        elif scene_class == "flood":
            hazards_ar.append("🌊 مياه جارية - خطر جرف وصعق كهربائي")
            hazards_en.append("🌊 Running water - Risk of sweeping currents and electric hazards")
            
        if total_casualties > 2:
            hazards_ar.append("🚨 حادث ذو إصابات متعددة - خطر ازدحام إسعافي")
            hazards_en.append("🚨 Mass Casualty Incident (MCI) - High demand for emergency transport")

        # Generate Natural Language Situational Assessment
        brief_en = ""
        brief_ar = ""
        
        if overall_severity == "CRITICAL":
            brief_en = f"CRITICAL: High-risk disaster detected containing {scene_class.replace('_', ' ')}. "
            brief_ar = f"حرجة جداً: تم رصد كارثة عالية الخطورة ({scene_class.replace('_', ' ')}). "
            
            if total_casualties > 0:
                brief_en += f"There are {total_casualties} casualties on the scene including {red_count} in critical condition (RED). Immediate emergency extraction and trauma resuscitation are required."
                brief_ar += f"يوجد {total_casualties} مصابين في الموقع، من بينهم {red_count} في حالة حرجة جداً (فرز أحمر). مطلوب تدخل إنقاذ فوري وإنعاش للإصابات."
            else:
                brief_en += "No active casualties detected yet, but catastrophic structural/environmental damage is present."
                brief_ar += "لم يتم رصد مصابين بعد، ولكن هناك أضرار بيئية وهيكلية كارثية بالموقع."
                
        elif overall_severity == "MEDIUM":
            brief_en = f"WARNING: Active crisis identified ({scene_class.replace('_', ' ')}). "
            brief_ar = f"تحذير: تم رصد حادث نشط قيد التقييم ({scene_class.replace('_', ' ')}). "
            
            if total_casualties > 0:
                brief_en += f"There are {total_casualties} casualties reported. {yellow_count} patients require delayed hospital transport (YELLOW). Situation is stable but requires active monitoring."
                brief_ar += f"يوجد {total_casualties} مصابين. منهم {yellow_count} مصابين يحتاجون لنقل مؤجل للمستشفى (فرز أصفر). الوضع مستقر حالياً مع وجوب المتابعة."
        else:
            brief_en = "SAFE: Roadway condition is normal. No structural anomalies or lying casualties detected."
            brief_ar = "آمن: وضع الطريق طبيعي. لا توجد أي اضطرابات هيكلية أو حالات إصابة ملقاة على الأرض."

        # Actionable Directives for Bystanders
        directives_ar = []
        directives_en = []
        
        if red_count > 0:
            directives_ar.append("1. افحص تنفس المصاب الملقى. إذا كان لا يتنفس، ابدأ الإنعاش القلبي الرئوي فوراً باتباع المترونوم.")
            directives_en.append("1. Check the breathing of the lying victim. If unresponsive/not breathing, initiate CPR immediately using the metronome.")
            
        if scene_class in ["fire", "traffic_accident"]:
            directives_ar.append("2. ضع هاتفك على لوحة القيادة على بعد ٥٠ متراً وقم بتفعيل ضوء الطوارئ لتنبيه الشاحنات المسرعة.")
            directives_en.append("2. Place your phone on the dashboard 50 meters back and activate the hazard strobe warning to alert speeding trucks.")
            
        if scene_class == "collapsed_building":
            directives_ar.append("3. لا تحاول الدخول تحت الأسقف المتصدعة. انتظر وصول قوات الدفاع المدني.")
            directives_en.append("3. Do not attempt to enter beneath unstable roofs. Wait for professional civil defense extraction teams.")

        # Default safe backups
        if not directives_ar:
            directives_ar.append("• استمر في القيادة بحذر وانتبه لإشارات الطريق.")
            directives_en.append("• Continue driving with caution and respect road signs.")

        return {
            "overall_severity": overall_severity,
            "total_casualties": total_casualties,
            "assessment_en": brief_en,
            "assessment_ar": brief_ar,
            "hazards_detected_en": hazards_en,
            "hazards_detected_ar": hazards_ar,
            "action_directives_en": directives_en,
            "action_directives_ar": directives_ar,
        }
