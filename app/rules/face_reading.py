"""
面相分析规则引擎

传统面相学 (Chinese Physiognomy) 分析规则
根据面部特征提供运势解读
"""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from enum import Enum

from app.services.provider_base import FaceInfo, FaceLandmark
from app.utils.logger import get_logger

logger = get_logger("rules_engine")


class FortuneCategory(str, Enum):
    """运势类别"""
    CAREER = "career"
    WEALTH = "wealth"
    LOVE = "love"
    HEALTH = "health"
    PERSONALITY = "personality"
    OVERALL = "overall"


class FortuneLevel(str, Enum):
    """运势等级"""
    EXCELLENT = "excellent"
    GOOD = "good"
    AVERAGE = "average"
    BELOW_AVERAGE = "below_average"
    POOR = "poor"


@dataclass
class FacialFeature:
    """面部特征分析"""
    name: str
    name_cn: str
    value: Any
    description: str
    fortune_impact: Dict[str, str] = field(default_factory=dict)


@dataclass
class FortuneReading:
    """运势解读"""
    category: FortuneCategory
    level: FortuneLevel
    score: int
    summary: str
    details: List[str] = field(default_factory=list)


@dataclass
class FaceReadingResult:
    """完整面相分析结果"""
    success: bool
    features: List[FacialFeature]
    fortunes: List[FortuneReading]
    overall_score: int
    summary: str
    advice: List[str]
    error: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "features": [{"name": f.name, "name_cn": f.name_cn, "value": f.value, 
                         "description": f.description, "fortune_impact": f.fortune_impact} for f in self.features],
            "fortunes": [{"category": f.category.value, "level": f.level.value, 
                         "score": f.score, "summary": f.summary, "details": f.details} for f in self.fortunes],
            "overall_score": self.overall_score,
            "summary": self.summary,
            "advice": self.advice,
            "error": self.error
        }


class FaceReadingRulesEngine:
    """面相分析规则引擎"""
    
    def __init__(self):
        self._rules = self._load_rules()
    
    def _load_rules(self) -> Dict[str, Any]:
        """加载面相规则"""
        return {
            "face_shape": {
                "oval": {"description": "鹅蛋脸型，五行平衡，综合运势佳", "overall": FortuneLevel.EXCELLENT},
                "round": {"description": "圆脸，主乐观开朗，人缘运旺", "love": FortuneLevel.GOOD},
                "square": {"description": "方脸，主意志坚定，事业心强", "career": FortuneLevel.EXCELLENT},
                "long": {"description": "长脸，主智慧沉稳，思虑周全", "career": FortuneLevel.GOOD}
            }
        }
    
    def analyze(self, face_info: FaceInfo) -> FaceReadingResult:
        """执行完整面相分析"""
        try:
            features = self._analyze_features(face_info)
            fortunes = self._calculate_fortunes(features, face_info)
            overall_score = self._calculate_overall_score(fortunes)
            summary = self._generate_summary(features, fortunes)
            advice = self._generate_advice(features, fortunes)
            
            return FaceReadingResult(
                success=True, features=features, fortunes=fortunes,
                overall_score=overall_score, summary=summary, advice=advice
            )
        except Exception as e:
            logger.error("Face reading analysis failed", error=str(e))
            return FaceReadingResult(
                success=False, features=[], fortunes=[],
                overall_score=0, summary="", advice=[], error=str(e)
            )
    
    def _analyze_features(self, face_info: FaceInfo) -> List[FacialFeature]:
        """分析面部各特征"""
        features = []
        landmarks = {lm.name: lm for lm in face_info.landmarks}
        rect = face_info.rectangle
        attrs = face_info.attributes
        
        # 脸型分析
        shape_feature = self._analyze_face_shape(rect.width, rect.height)
        features.append(shape_feature)
        
        # 眼睛分析
        eye_feature = self._analyze_eyes(landmarks, rect.width)
        if eye_feature:
            features.append(eye_feature)
        
        # 鼻子分析
        nose_feature = self._analyze_nose(landmarks, rect.height)
        if nose_feature:
            features.append(nose_feature)
        
        # 嘴巴分析
        mouth_feature = self._analyze_mouth(landmarks, rect.width)
        if mouth_feature:
            features.append(mouth_feature)
        
        # 年龄分析
        if attrs.age:
            features.append(FacialFeature(
                name="age_phase", name_cn="年龄运程", value=attrs.age,
                description=self._get_age_description(attrs.age),
                fortune_impact={"overall": "当前人生阶段"}
            ))
        
        return features
    
    def _analyze_face_shape(self, width: int, height: int) -> FacialFeature:
        """分析脸型"""
        ratio = height / width if width > 0 else 1.0
        
        if ratio > 1.4:
            shape, shape_cn, desc = "long", "长形脸", "长脸型主智慧深沉，思虑周全"
        elif ratio < 1.1:
            shape, shape_cn, desc = "round", "圆形脸", "圆脸型主性格开朗，人缘极佳"
        elif 1.2 <= ratio <= 1.35:
            shape, shape_cn, desc = "oval", "鹅蛋脸", "鹅蛋脸型五行平衡，综合运势佳"
        else:
            shape, shape_cn, desc = "square", "方形脸", "方脸型主意志坚定，事业心强"
        
        return FacialFeature(
            name="face_shape", name_cn=f"脸型 ({shape_cn})",
            value=shape, description=desc,
            fortune_impact={"overall": "脸型影响整体运势"}
        )
    
    def _analyze_eyes(self, landmarks: Dict, face_width: int) -> Optional[FacialFeature]:
        """分析眼睛"""
        left_l = landmarks.get("left_eye_left")
        left_r = landmarks.get("left_eye_right")
        if not (left_l and left_r):
            return None
        
        eye_width = abs(left_r.x - left_l.x)
        ratio = eye_width / face_width if face_width > 0 else 0
        
        if ratio > 0.15:
            return FacialFeature(
                name="eyes", name_cn="眼睛 (大眼明眸)", value="large",
                description="眼睛大而明亮，主洞察力强，异性缘佳",
                fortune_impact={"love": "桃花运旺", "career": "贵人运好"}
            )
        return FacialFeature(
            name="eyes", name_cn="眼睛", value="standard",
            description="眼睛深邃有神，主思维缜密",
            fortune_impact={"wealth": "理财有方"}
        )
    
    def _analyze_nose(self, landmarks: Dict, face_height: int) -> Optional[FacialFeature]:
        """分析鼻子"""
        nose = landmarks.get("nose_tip")
        if not nose:
            return None
        
        pos = nose.y / face_height if face_height > 0 else 0.5
        if 0.45 <= pos <= 0.55:
            return FacialFeature(
                name="nose", name_cn="鼻子 (财帛宫)", value="well_positioned",
                description="鼻相佳，主财运亨通",
                fortune_impact={"wealth": "财源广进"}
            )
        return FacialFeature(
            name="nose", name_cn="鼻子 (财帛宫)", value="standard",
            description="鼻相平稳，财运稳健",
            fortune_impact={"wealth": "稳中求进"}
        )
    
    def _analyze_mouth(self, landmarks: Dict, face_width: int) -> Optional[FacialFeature]:
        """分析嘴巴"""
        m_left = landmarks.get("mouth_left")
        m_right = landmarks.get("mouth_right")
        if not (m_left and m_right):
            return None
        
        width = abs(m_right.x - m_left.x)
        ratio = width / face_width if face_width > 0 else 0
        
        if ratio > 0.4:
            return FacialFeature(
                name="mouth", name_cn="嘴巴", value="wide",
                description="嘴型宽厚，主口才佳，社交能力强",
                fortune_impact={"love": "善于沟通"}
            )
        return FacialFeature(
            name="mouth", name_cn="嘴巴", value="standard",
            description="嘴型端正，言语稳重",
            fortune_impact={"career": "言出必行"}
        )
    
    def _get_age_description(self, age: int) -> str:
        """获取年龄运程描述"""
        if age < 20:
            return "青春期 - 学习成长阶段，打好基础"
        elif age < 30:
            return "发展期 - 事业起步，积累经验"
        elif age < 40:
            return "黄金期 - 事业上升，把握机遇"
        elif age < 50:
            return "成熟期 - 收获成果，稳固根基"
        elif age < 60:
            return "智慧期 - 经验丰富，传承指导"
        else:
            return "圆满期 - 享受人生，颐养天年"
    
    def _calculate_fortunes(self, features: List[FacialFeature], face_info: FaceInfo) -> List[FortuneReading]:
        """计算各项运势"""
        fortunes = []
        
        # 事业运
        career_score = 70 + len([f for f in features if "career" in f.fortune_impact]) * 5
        fortunes.append(FortuneReading(
            category=FortuneCategory.CAREER,
            level=self._score_to_level(career_score),
            score=min(100, career_score),
            summary="事业发展顺利" if career_score >= 75 else "事业稳步前进",
            details=[f.fortune_impact.get("career", "") for f in features if f.fortune_impact.get("career")]
        ))
        
        # 财运
        wealth_score = 70 + len([f for f in features if "wealth" in f.fortune_impact]) * 5
        fortunes.append(FortuneReading(
            category=FortuneCategory.WEALTH,
            level=self._score_to_level(wealth_score),
            score=min(100, wealth_score),
            summary="财运亨通" if wealth_score >= 75 else "财运平稳",
            details=[f.fortune_impact.get("wealth", "") for f in features if f.fortune_impact.get("wealth")]
        ))
        
        # 感情运
        love_score = 70 + len([f for f in features if "love" in f.fortune_impact]) * 5
        fortunes.append(FortuneReading(
            category=FortuneCategory.LOVE,
            level=self._score_to_level(love_score),
            score=min(100, love_score),
            summary="桃花运旺" if love_score >= 75 else "感情平顺",
            details=[f.fortune_impact.get("love", "") for f in features if f.fortune_impact.get("love")]
        ))
        
        # 健康运
        health_score = 75
        fortunes.append(FortuneReading(
            category=FortuneCategory.HEALTH,
            level=self._score_to_level(health_score),
            score=health_score,
            summary="身体康健",
            details=["注意作息规律", "保持运动习惯"]
        ))
        
        return fortunes
    
    def _score_to_level(self, score: int) -> FortuneLevel:
        """分数转等级"""
        if score >= 85:
            return FortuneLevel.EXCELLENT
        elif score >= 70:
            return FortuneLevel.GOOD
        elif score >= 55:
            return FortuneLevel.AVERAGE
        elif score >= 40:
            return FortuneLevel.BELOW_AVERAGE
        return FortuneLevel.POOR
    
    def _calculate_overall_score(self, fortunes: List[FortuneReading]) -> int:
        """计算综合评分"""
        if not fortunes:
            return 70
        return sum(f.score for f in fortunes) // len(fortunes)
    
    def _generate_summary(self, features: List[FacialFeature], fortunes: List[FortuneReading]) -> str:
        """生成总结"""
        score = self._calculate_overall_score(fortunes)
        if score >= 80:
            return "面相整体优秀，五官端正，运势佳，事业财运俱旺"
        elif score >= 65:
            return "面相良好，运势平稳，稳扎稳打必有所成"
        return "面相平和，脚踏实地，持之以恒终见成效"
    
    def _generate_advice(self, features: List[FacialFeature], fortunes: List[FortuneReading]) -> List[str]:
        """生成建议"""
        advice = []
        sorted_fortunes = sorted(fortunes, key=lambda f: f.score, reverse=True)
        
        if sorted_fortunes:
            best = sorted_fortunes[0]
            advice.append(f"发挥{best.category.value}方面的优势")
            
            if len(sorted_fortunes) > 1:
                weak = sorted_fortunes[-1]
                if weak.score < 70:
                    advice.append(f"注意提升{weak.category.value}方面的运势")
        
        advice.extend([
            "保持积极乐观的心态",
            "广结善缘，贵人自来",
            "脚踏实地，稳步前行"
        ])
        
        return advice


# 单例
rules_engine = FaceReadingRulesEngine()


def get_rules_engine() -> FaceReadingRulesEngine:
    """获取规则引擎实例"""
    return rules_engine
