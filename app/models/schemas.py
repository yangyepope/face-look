"""
API 请求/响应模型

Pydantic 模型用于 API 验证和序列化
"""

from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field, field_validator
from enum import Enum
import base64


class ProviderEnum(str, Enum):
    ALIYUN = "aliyun"
    TENCENT = "tencent"
    AUTO = "auto"


class ImageSourceType(str, Enum):
    BASE64 = "base64"
    URL = "url"


# 请求模型
class ImageInput(BaseModel):
    source_type: ImageSourceType = Field(default=ImageSourceType.BASE64)
    data: str = Field(..., min_length=1)
    
    def get_bytes(self) -> Optional[bytes]:
        if self.source_type == ImageSourceType.BASE64:
            try:
                data = self.data.split(',')[1] if ',' in self.data else self.data
                return base64.b64decode(data)
            except Exception:
                return None
        return None


class AnalyzeRequest(BaseModel):
    image: ImageInput
    provider: ProviderEnum = Field(default=ProviderEnum.AUTO)
    include_landmarks: bool = Field(default=True)
    include_attributes: bool = Field(default=True)
    include_reading: bool = Field(default=True)


class BatchAnalyzeRequest(BaseModel):
    images: List[ImageInput] = Field(..., min_length=1, max_length=10)
    provider: ProviderEnum = Field(default=ProviderEnum.AUTO)
    compare_faces: bool = Field(default=False)
    similarity_threshold: float = Field(default=70.0, ge=0, le=100)


class CompareRequest(BaseModel):
    image_a: ImageInput
    image_b: ImageInput
    provider: ProviderEnum = Field(default=ProviderEnum.AUTO)
    threshold: float = Field(default=70.0, ge=0, le=100)


# 响应模型
class FaceRectangleResponse(BaseModel):
    left: int
    top: int
    width: int
    height: int


class LandmarkResponse(BaseModel):
    name: str
    x: float
    y: float


class AttributesResponse(BaseModel):
    age: Optional[int] = None
    gender: Optional[str] = None
    expression: Optional[str] = None
    glasses: Optional[str] = None
    mask: Optional[bool] = None
    hat: Optional[bool] = None
    beauty_score: Optional[float] = None


class FaceResponse(BaseModel):
    index: int
    rectangle: FaceRectangleResponse
    landmarks: List[LandmarkResponse] = []
    attributes: AttributesResponse
    confidence: float


class FortuneResponse(BaseModel):
    category: str
    level: str
    score: int
    summary: str
    details: List[str] = []


class FeatureResponse(BaseModel):
    name: str
    name_cn: str
    value: Any
    description: str
    fortune_impact: Dict[str, str] = {}


class ReadingResponse(BaseModel):
    features: List[FeatureResponse] = []
    fortunes: List[FortuneResponse] = []
    overall_score: int
    summary: str
    advice: List[str] = []


class AnalyzeResponse(BaseModel):
    success: bool
    face_count: int
    faces: List[FaceResponse] = []
    reading: Optional[ReadingResponse] = None
    provider: str
    error: Optional[str] = None
    processing_time_ms: Optional[float] = None


class BatchAnalyzeResponse(BaseModel):
    success: bool
    total: int
    success_count: int
    failed_count: int
    skipped_count: int
    results: List[AnalyzeResponse] = []
    error: Optional[str] = None


class CompareResponse(BaseModel):
    success: bool
    confidence: float
    is_same_person: bool
    threshold: float
    provider: str
    error: Optional[str] = None


class ProviderInfo(BaseModel):
    name: str
    available: bool
    is_default: bool


class ProvidersResponse(BaseModel):
    providers: List[ProviderInfo]
    default: Optional[str]


class HealthResponse(BaseModel):
    status: str
    version: str
    providers: Dict[str, bool]
    timestamp: str


class ErrorResponse(BaseModel):
    success: bool = False
    error: str
    error_code: Optional[str] = None
    detail: Optional[str] = None
