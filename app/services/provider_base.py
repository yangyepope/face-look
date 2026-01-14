"""
AI 提供者基类

抽象基类定义 AI 服务接口
支持多提供者 (阿里云、腾讯云等)
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from enum import Enum


class ProviderType(str, Enum):
    """AI 提供者类型"""
    ALIYUN = "aliyun"
    TENCENT = "tencent"


@dataclass
class FaceRectangle:
    """人脸边界框"""
    left: int
    top: int
    width: int
    height: int
    
    def to_dict(self) -> Dict[str, int]:
        return {"left": self.left, "top": self.top, "width": self.width, "height": self.height}


@dataclass
class FaceLandmark:
    """人脸关键点"""
    name: str
    x: float
    y: float
    
    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "x": self.x, "y": self.y}


@dataclass
class FaceAttributes:
    """人脸属性"""
    age: Optional[int] = None
    gender: Optional[str] = None
    expression: Optional[str] = None
    glasses: Optional[str] = None
    mask: Optional[bool] = None
    hat: Optional[bool] = None
    beauty_score: Optional[float] = None
    skin_status: Optional[Dict[str, float]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        result = {}
        if self.age is not None:
            result["age"] = self.age
        if self.gender is not None:
            result["gender"] = self.gender
        if self.expression is not None:
            result["expression"] = self.expression
        if self.glasses is not None:
            result["glasses"] = self.glasses
        if self.mask is not None:
            result["mask"] = self.mask
        if self.hat is not None:
            result["hat"] = self.hat
        if self.beauty_score is not None:
            result["beauty_score"] = self.beauty_score
        if self.skin_status is not None:
            result["skin_status"] = self.skin_status
        return result


@dataclass
class FaceInfo:
    """完整人脸信息"""
    index: int
    rectangle: FaceRectangle
    landmarks: List[FaceLandmark]
    attributes: FaceAttributes
    confidence: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "rectangle": self.rectangle.to_dict(),
            "landmarks": [lm.to_dict() for lm in self.landmarks],
            "attributes": self.attributes.to_dict(),
            "confidence": self.confidence
        }


@dataclass
class DetectionResult:
    """人脸检测结果"""
    success: bool
    face_count: int
    faces: List[FaceInfo]
    provider: str
    error: Optional[str] = None
    raw_response: Optional[Dict] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "face_count": self.face_count,
            "faces": [face.to_dict() for face in self.faces],
            "provider": self.provider,
            "error": self.error
        }


@dataclass
class ComparisonResult:
    """人脸比对结果"""
    success: bool
    confidence: float
    is_same_person: bool
    threshold: float
    provider: str
    error: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "confidence": self.confidence,
            "is_same_person": self.is_same_person,
            "threshold": self.threshold,
            "provider": self.provider,
            "error": self.error
        }


class AIProviderBase(ABC):
    """AI 提供者抽象基类"""
    
    def __init__(self, provider_type: ProviderType):
        self.provider_type = provider_type
        self._initialized = False
    
    @property
    def name(self) -> str:
        return self.provider_type.value
    
    @abstractmethod
    def initialize(self) -> bool:
        """初始化提供者客户端"""
        pass
    
    @abstractmethod
    def detect_face(self, image_data: bytes, image_type: str = "jpg") -> DetectionResult:
        """检测人脸"""
        pass
    
    @abstractmethod
    def detect_face_from_url(self, image_url: str) -> DetectionResult:
        """从URL检测人脸"""
        pass
    
    @abstractmethod
    def compare_faces(self, image_a: bytes, image_b: bytes, image_type: str = "jpg") -> ComparisonResult:
        """比对两张人脸"""
        pass
    
    @abstractmethod
    def get_face_quality(self, image_data: bytes) -> Dict[str, Any]:
        """获取人脸质量评分"""
        pass
    
    def health_check(self) -> bool:
        """健康检查"""
        return self._initialized
