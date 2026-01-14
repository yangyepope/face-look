"""
阿里云 AI 提供者实现

使用阿里云视觉智能 API 进行人脸检测和分析
"""

import io
from typing import Dict, Any, List, Optional

from app.services.provider_base import (
    AIProviderBase, ProviderType, DetectionResult, ComparisonResult,
    FaceInfo, FaceRectangle, FaceLandmark, FaceAttributes
)
from app.utils.logger import get_logger
from app.core.config import settings

logger = get_logger("aliyun_provider")

try:
    from alibabacloud_facebody20191230.client import Client as FacebodyClient
    from alibabacloud_facebody20191230 import models as facebody_models
    from alibabacloud_tea_openapi import models as open_api_models
    from alibabacloud_tea_util import models as util_models
    ALIYUN_SDK_AVAILABLE = True
except ImportError:
    ALIYUN_SDK_AVAILABLE = False
    logger.warning("Aliyun SDK not installed")


class AliyunProvider(AIProviderBase):
    """阿里云人脸检测提供者"""
    
    EXPRESSION_MAP = {0: "neutral", 1: "smile", 2: "laugh"}
    GLASSES_MAP = {0: "none", 1: "glasses", 2: "sunglasses"}
    GENDER_MAP = {0: "female", 1: "male"}
    
    def __init__(
        self,
        access_key_id: Optional[str] = None,
        access_key_secret: Optional[str] = None,
        region: Optional[str] = None
    ):
        super().__init__(ProviderType.ALIYUN)
        self.access_key_id = access_key_id or settings.aliyun_access_key_id
        self.access_key_secret = access_key_secret or settings.aliyun_access_key_secret
        self.region = region or settings.aliyun_region
        self.client: Optional[FacebodyClient] = None
        self.runtime = None
    
    def initialize(self) -> bool:
        """初始化阿里云客户端"""
        if not ALIYUN_SDK_AVAILABLE:
            logger.error("Aliyun SDK not available")
            return False
        
        if not self.access_key_id or not self.access_key_secret:
            logger.error("Aliyun credentials not configured")
            return False
        
        try:
            config = open_api_models.Config(
                access_key_id=self.access_key_id,
                access_key_secret=self.access_key_secret,
                region_id=self.region,
                endpoint=f"facebody.{self.region}.aliyuncs.com"
            )
            self.client = FacebodyClient(config)
            self.runtime = util_models.RuntimeOptions()
            self._initialized = True
            logger.info("Aliyun provider initialized", region=self.region)
            return True
        except Exception as e:
            logger.error("Failed to initialize Aliyun provider", error=str(e))
            return False
    
    def detect_face(self, image_data: bytes, image_type: str = "jpg") -> DetectionResult:
        """从图片字节检测人脸"""
        if not self._initialized:
            return DetectionResult(
                success=False, face_count=0, faces=[], provider=self.name,
                error="Provider not initialized"
            )
        
        try:
            image_stream = io.BytesIO(image_data)
            request = facebody_models.DetectFaceAdvanceRequest(image_urlobject=image_stream)
            response = self.client.detect_face_advance(request, self.runtime)
            return self._parse_detection_response(response.body)
        except Exception as e:
            logger.error("Face detection failed", error=str(e))
            return DetectionResult(
                success=False, face_count=0, faces=[], provider=self.name, error=str(e)
            )
    
    def detect_face_from_url(self, image_url: str) -> DetectionResult:
        """从URL检测人脸"""
        if not self._initialized:
            return DetectionResult(
                success=False, face_count=0, faces=[], provider=self.name,
                error="Provider not initialized"
            )
        
        try:
            request = facebody_models.DetectFaceRequest(image_url=image_url)
            response = self.client.detect_face_with_options(request, self.runtime)
            return self._parse_detection_response(response.body)
        except Exception as e:
            logger.error("Face detection from URL failed", error=str(e))
            return DetectionResult(
                success=False, face_count=0, faces=[], provider=self.name, error=str(e)
            )
    
    def compare_faces(self, image_a: bytes, image_b: bytes, image_type: str = "jpg") -> ComparisonResult:
        """比对两张人脸"""
        if not self._initialized:
            return ComparisonResult(
                success=False, confidence=0, is_same_person=False,
                threshold=70, provider=self.name, error="Provider not initialized"
            )
        
        try:
            stream_a = io.BytesIO(image_a)
            stream_b = io.BytesIO(image_b)
            
            request = facebody_models.CompareFaceAdvanceRequest(
                image_urlaobject=stream_a,
                image_urlbobject=stream_b
            )
            response = self.client.compare_face_advance(request, self.runtime)
            
            data = getattr(response.body, 'data', None)
            if data:
                confidence = getattr(data, 'confidence', 0)
                thresholds = getattr(data, 'thresholds', [61, 69, 75])
                default_threshold = thresholds[1] if len(thresholds) > 1 else 70
                
                return ComparisonResult(
                    success=True,
                    confidence=confidence,
                    is_same_person=confidence >= default_threshold,
                    threshold=default_threshold,
                    provider=self.name
                )
            
            return ComparisonResult(
                success=False, confidence=0, is_same_person=False,
                threshold=70, provider=self.name, error="No comparison data"
            )
        except Exception as e:
            logger.error("Face comparison failed", error=str(e))
            return ComparisonResult(
                success=False, confidence=0, is_same_person=False,
                threshold=70, provider=self.name, error=str(e)
            )
    
    def get_face_quality(self, image_data: bytes) -> Dict[str, Any]:
        """获取人脸质量评分"""
        result = self.detect_face(image_data)
        if result.success and result.faces:
            return {"success": True, "quality": result.faces[0].confidence, "provider": self.name}
        return {"success": False, "error": result.error or "No face detected", "provider": self.name}
    
    def _parse_detection_response(self, body) -> DetectionResult:
        """解析检测响应"""
        data = getattr(body, 'data', None)
        face_count = getattr(data, 'face_count', 0) if data else 0
        
        if not data or face_count == 0:
            return DetectionResult(success=True, face_count=0, faces=[], provider=self.name)
        
        faces = []
        for i in range(face_count):
            face_info = FaceInfo(
                index=i,
                rectangle=self._get_face_rectangle(data, i),
                landmarks=self._get_landmarks(data, i),
                attributes=self._get_attributes(data, i),
                confidence=self._get_confidence(data, i)
            )
            faces.append(face_info)
        
        return DetectionResult(success=True, face_count=face_count, faces=faces, provider=self.name)
    
    def _get_face_rectangle(self, data, index: int) -> FaceRectangle:
        """获取人脸矩形框"""
        face_rects = getattr(data, 'face_rectangles', None) or []
        if not face_rects or len(face_rects) < (index + 1) * 4:
            return FaceRectangle(0, 0, 0, 0)
        
        base = index * 4
        return FaceRectangle(
            left=int(face_rects[base]),
            top=int(face_rects[base + 1]),
            width=int(face_rects[base + 2]),
            height=int(face_rects[base + 3])
        )
    
    def _get_landmarks(self, data, index: int) -> List[FaceLandmark]:
        """获取人脸关键点"""
        landmarks = []
        landmark_data = getattr(data, 'landmarks', None) or []
        
        if not landmark_data:
            return landmarks
        
        points_per_face = 210
        if len(landmark_data) < (index + 1) * points_per_face:
            return landmarks
        
        base = index * points_per_face
        points = landmark_data[base:base + points_per_face]
        
        landmark_names = {
            0: "left_eye_left", 1: "left_eye_right",
            2: "right_eye_left", 3: "right_eye_right",
            46: "nose_tip", 84: "mouth_left", 90: "mouth_right",
            16: "chin", 33: "left_eyebrow_left", 42: "right_eyebrow_right"
        }
        
        for idx, name in landmark_names.items():
            if idx * 2 + 1 < len(points):
                landmarks.append(FaceLandmark(
                    name=name,
                    x=round(points[idx * 2], 2),
                    y=round(points[idx * 2 + 1], 2)
                ))
        
        return landmarks
    
    def _get_attributes(self, data, index: int) -> FaceAttributes:
        """获取人脸属性"""
        def safe_get(attr_name):
            return getattr(data, attr_name, None) or []
        
        attrs = FaceAttributes()
        
        age_list = safe_get('age_list')
        if age_list and len(age_list) > index:
            attrs.age = int(age_list[index])
        
        gender_list = safe_get('gender_list')
        if gender_list and len(gender_list) > index:
            attrs.gender = self.GENDER_MAP.get(gender_list[index], "unknown")
        
        expressions = safe_get('expressions')
        if expressions and len(expressions) > index:
            attrs.expression = self.EXPRESSION_MAP.get(expressions[index], "unknown")
        
        glasses = safe_get('glasses')
        if glasses and len(glasses) > index:
            attrs.glasses = self.GLASSES_MAP.get(glasses[index], "unknown")
        
        masks = safe_get('masks')
        if masks and len(masks) > index:
            attrs.mask = masks[index] == 1
        
        hats = safe_get('hats')
        if hats and len(hats) > index:
            attrs.hat = hats[index] == 1
        
        return attrs
    
    def _get_confidence(self, data, index: int) -> float:
        """获取人脸置信度"""
        prob_list = getattr(data, 'face_probability_list', None) or []
        if prob_list and len(prob_list) > index:
            return round(prob_list[index], 4)
        return 0.0
