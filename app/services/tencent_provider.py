"""
腾讯云 AI 提供者实现

使用腾讯云人脸识别 API 进行人脸检测和分析
"""

import base64
from typing import Dict, Any, List, Optional

from app.services.provider_base import (
    AIProviderBase, ProviderType, DetectionResult, ComparisonResult,
    FaceInfo, FaceRectangle, FaceLandmark, FaceAttributes
)
from app.utils.logger import get_logger
from app.core.config import settings

logger = get_logger("tencent_provider")

try:
    from tencentcloud.common import credential
    from tencentcloud.common.profile.client_profile import ClientProfile
    from tencentcloud.common.profile.http_profile import HttpProfile
    from tencentcloud.iai.v20200303 import iai_client, models
    TENCENT_SDK_AVAILABLE = True
except ImportError:
    TENCENT_SDK_AVAILABLE = False
    logger.warning("Tencent SDK not installed")


class TencentProvider(AIProviderBase):
    """腾讯云人脸检测提供者"""
    
    GENDER_MAP = {0: "male", 1: "female"}
    EXPRESSION_MAP = {0: "neutral", 1: "smile", 2: "laugh", 3: "sad", 4: "angry", 5: "scared"}
    
    def __init__(
        self,
        secret_id: Optional[str] = None,
        secret_key: Optional[str] = None,
        region: Optional[str] = None
    ):
        super().__init__(ProviderType.TENCENT)
        self.secret_id = secret_id or settings.tencent_secret_id
        self.secret_key = secret_key or settings.tencent_secret_key
        self.region = region or settings.tencent_region
        self.client = None
    
    def initialize(self) -> bool:
        """初始化腾讯云客户端"""
        if not TENCENT_SDK_AVAILABLE:
            logger.error("Tencent SDK not available")
            return False
        
        if not self.secret_id or not self.secret_key:
            logger.error("Tencent credentials not configured")
            return False
        
        try:
            cred = credential.Credential(self.secret_id, self.secret_key)
            http_profile = HttpProfile()
            http_profile.endpoint = "iai.tencentcloudapi.com"
            client_profile = ClientProfile()
            client_profile.httpProfile = http_profile
            self.client = iai_client.IaiClient(cred, self.region, client_profile)
            self._initialized = True
            logger.info("Tencent provider initialized", region=self.region)
            return True
        except Exception as e:
            logger.error("Failed to initialize Tencent provider", error=str(e))
            return False
    
    def detect_face(self, image_data: bytes, image_type: str = "jpg") -> DetectionResult:
        """从图片字节检测人脸"""
        if not self._initialized:
            return DetectionResult(
                success=False, face_count=0, faces=[], provider=self.name,
                error="Provider not initialized"
            )
        
        try:
            image_base64 = base64.b64encode(image_data).decode('utf-8')
            req = models.DetectFaceRequest()
            req.Image = image_base64
            req.NeedFaceAttributes = 1
            req.NeedQualityDetection = 1
            resp = self.client.DetectFace(req)
            return self._parse_detection_response(resp)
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
            req = models.DetectFaceRequest()
            req.Url = image_url
            req.NeedFaceAttributes = 1
            req.NeedQualityDetection = 1
            resp = self.client.DetectFace(req)
            return self._parse_detection_response(resp)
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
            image_a_base64 = base64.b64encode(image_a).decode('utf-8')
            image_b_base64 = base64.b64encode(image_b).decode('utf-8')
            
            req = models.CompareFaceRequest()
            req.ImageA = image_a_base64
            req.ImageB = image_b_base64
            resp = self.client.CompareFace(req)
            
            confidence = resp.Score or 0
            threshold = 70.0
            
            return ComparisonResult(
                success=True,
                confidence=confidence,
                is_same_person=confidence >= threshold,
                threshold=threshold,
                provider=self.name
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
    
    def _parse_detection_response(self, resp) -> DetectionResult:
        """解析腾讯云检测响应"""
        face_infos = resp.FaceInfos or []
        face_count = len(face_infos)
        
        if face_count == 0:
            return DetectionResult(success=True, face_count=0, faces=[], provider=self.name)
        
        faces = []
        for i, face_data in enumerate(face_infos):
            face_info = FaceInfo(
                index=i,
                rectangle=self._get_face_rectangle(face_data),
                landmarks=self._get_landmarks(face_data),
                attributes=self._get_attributes(face_data),
                confidence=face_data.FaceQualityInfo.Score if face_data.FaceQualityInfo else 0.0
            )
            faces.append(face_info)
        
        return DetectionResult(success=True, face_count=face_count, faces=faces, provider=self.name)
    
    def _get_face_rectangle(self, face_data) -> FaceRectangle:
        """获取人脸矩形框"""
        rect = face_data.FaceRectangle
        if rect:
            return FaceRectangle(
                left=rect.X or 0, top=rect.Y or 0,
                width=rect.Width or 0, height=rect.Height or 0
            )
        return FaceRectangle(0, 0, 0, 0)
    
    def _get_landmarks(self, face_data) -> List[FaceLandmark]:
        """获取人脸关键点"""
        landmarks = []
        shape = face_data.FaceShape
        if not shape:
            return landmarks
        
        landmark_groups = {
            "left_eye": shape.LeftEye,
            "right_eye": shape.RightEye,
            "nose": shape.Nose,
            "mouth": shape.Mouth,
        }
        
        for group_name, points in landmark_groups.items():
            if points:
                for j, point in enumerate(points):
                    landmarks.append(FaceLandmark(
                        name=f"{group_name}_{j}",
                        x=point.X or 0,
                        y=point.Y or 0
                    ))
        
        return landmarks
    
    def _get_attributes(self, face_data) -> FaceAttributes:
        """获取人脸属性"""
        attrs = FaceAttributes()
        attr_data = face_data.FaceAttributesInfo
        
        if not attr_data:
            return attrs
        
        if attr_data.Age is not None:
            attrs.age = int(attr_data.Age)
        if attr_data.Gender is not None:
            attrs.gender = self.GENDER_MAP.get(attr_data.Gender, "unknown")
        if attr_data.Expression is not None:
            attrs.expression = self.EXPRESSION_MAP.get(attr_data.Expression, "unknown")
        if attr_data.Glass is not None:
            attrs.glasses = "glasses" if attr_data.Glass else "none"
        if attr_data.Mask is not None:
            attrs.mask = attr_data.Mask
        if attr_data.Hat is not None:
            attrs.hat = attr_data.Hat
        if attr_data.Beauty is not None:
            attrs.beauty_score = attr_data.Beauty
        
        return attrs
