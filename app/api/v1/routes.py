"""
Face Analysis API 路由

RESTful API 接口定义
"""

import time
import uuid
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form

from app.models.schemas import (
    AnalyzeRequest, AnalyzeResponse, BatchAnalyzeRequest, BatchAnalyzeResponse,
    CompareRequest, CompareResponse, ProvidersResponse, ProviderInfo,
    HealthResponse, FaceResponse, FaceRectangleResponse, LandmarkResponse,
    AttributesResponse, ReadingResponse, FeatureResponse, FortuneResponse,
    ProviderEnum, ImageSourceType
)
from app.services.ai_service import get_ai_service, AIServiceManager
from app.rules.face_reading import get_rules_engine, FaceReadingRulesEngine
from app.core.config import settings
from app.utils.logger import get_logger, set_request_id

router = APIRouter(prefix="/api/v1", tags=["Face Analysis"])
logger = get_logger("api")


def get_ai_manager() -> AIServiceManager:
    manager = get_ai_service()
    if not manager.is_initialized:
        raise HTTPException(status_code=503, detail="AI service not initialized")
    return manager


def get_reading_engine() -> FaceReadingRulesEngine:
    return get_rules_engine()


@router.get("/health", response_model=HealthResponse, summary="健康检查")
async def health_check():
    """检查 API 健康状态"""
    manager = get_ai_service()
    provider_status = manager.health_check() if manager.is_initialized else {}
    return HealthResponse(
        status="healthy" if manager.is_initialized else "degraded",
        version=settings.app_version,
        providers=provider_status,
        timestamp=datetime.utcnow().isoformat() + "Z"
    )


@router.get("/providers", response_model=ProvidersResponse, summary="查看提供者")
async def list_providers(manager: AIServiceManager = Depends(get_ai_manager)):
    """列出可用的 AI 提供者"""
    providers = []
    for name in ["aliyun", "tencent"]:
        providers.append(ProviderInfo(
            name=name,
            available=name in manager.available_providers,
            is_default=name == manager.default_provider
        ))
    return ProvidersResponse(providers=providers, default=manager.default_provider)


@router.post("/analyze", response_model=AnalyzeResponse, summary="分析人脸")
async def analyze_face(
    request: AnalyzeRequest,
    manager: AIServiceManager = Depends(get_ai_manager),
    rules_engine: FaceReadingRulesEngine = Depends(get_reading_engine)
):
    """
    分析人脸图片
    
    - 检测人脸和关键点
    - 提取人脸属性（年龄、性别、表情等）
    - 进行面相分析（可选）
    """
    request_id = str(uuid.uuid4())[:8]
    set_request_id(request_id)
    start_time = time.time()
    
    logger.info("Face analysis request", request_id=request_id)
    
    provider_name = None if request.provider == ProviderEnum.AUTO else request.provider.value
    
    # 检测人脸
    if request.image.source_type == ImageSourceType.BASE64:
        image_bytes = request.image.get_bytes()
        if not image_bytes:
            raise HTTPException(status_code=400, detail="Invalid base64 image data")
        result = manager.detect_face(image_bytes, provider=provider_name)
    else:
        result = manager.detect_face_from_url(request.image.data, provider=provider_name)
    
    if not result.success:
        return AnalyzeResponse(
            success=False, face_count=0, faces=[], provider=result.provider,
            error=result.error, processing_time_ms=(time.time() - start_time) * 1000
        )
    
    # 转换人脸数据
    faces = []
    for face in result.faces:
        landmarks = [LandmarkResponse(name=lm.name, x=lm.x, y=lm.y) for lm in face.landmarks] if request.include_landmarks else []
        attrs = face.attributes
        attributes = AttributesResponse(
            age=attrs.age if request.include_attributes else None,
            gender=attrs.gender if request.include_attributes else None,
            expression=attrs.expression if request.include_attributes else None,
            glasses=attrs.glasses if request.include_attributes else None,
            mask=attrs.mask if request.include_attributes else None,
            hat=attrs.hat if request.include_attributes else None
        )
        faces.append(FaceResponse(
            index=face.index,
            rectangle=FaceRectangleResponse(
                left=face.rectangle.left, top=face.rectangle.top,
                width=face.rectangle.width, height=face.rectangle.height
            ),
            landmarks=landmarks,
            attributes=attributes,
            confidence=face.confidence
        ))
    
    # 面相分析
    reading = None
    if request.include_reading and result.faces:
        reading_result = rules_engine.analyze(result.faces[0])
        if reading_result.success:
            reading = ReadingResponse(
                features=[FeatureResponse(
                    name=f.name, name_cn=f.name_cn, value=f.value,
                    description=f.description, fortune_impact=f.fortune_impact
                ) for f in reading_result.features],
                fortunes=[FortuneResponse(
                    category=f.category.value, level=f.level.value,
                    score=f.score, summary=f.summary, details=f.details
                ) for f in reading_result.fortunes],
                overall_score=reading_result.overall_score,
                summary=reading_result.summary,
                advice=reading_result.advice
            )
    
    processing_time = (time.time() - start_time) * 1000
    logger.info("Analysis completed", face_count=result.face_count, time_ms=processing_time)
    
    return AnalyzeResponse(
        success=True, face_count=result.face_count, faces=faces,
        reading=reading, provider=result.provider, processing_time_ms=processing_time
    )


@router.post("/analyze/upload", response_model=AnalyzeResponse, summary="上传图片分析")
async def analyze_uploaded_image(
    file: UploadFile = File(...),
    provider: str = Form(default="auto"),
    include_reading: bool = Form(default=True),
    manager: AIServiceManager = Depends(get_ai_manager),
    rules_engine: FaceReadingRulesEngine = Depends(get_reading_engine)
):
    """上传图片进行人脸分析"""
    request_id = str(uuid.uuid4())[:8]
    set_request_id(request_id)
    
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")
    
    content = await file.read()
    if len(content) > 3 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 3MB)")
    
    start_time = time.time()
    logger.info("Image upload analysis", filename=file.filename, size=len(content))
    
    provider_name = None if provider == "auto" else provider
    result = manager.detect_face(content, provider=provider_name)
    
    if not result.success:
        return AnalyzeResponse(
            success=False, face_count=0, faces=[], provider=result.provider,
            error=result.error, processing_time_ms=(time.time() - start_time) * 1000
        )
    
    faces = []
    for face in result.faces:
        faces.append(FaceResponse(
            index=face.index,
            rectangle=FaceRectangleResponse(
                left=face.rectangle.left, top=face.rectangle.top,
                width=face.rectangle.width, height=face.rectangle.height
            ),
            landmarks=[LandmarkResponse(name=lm.name, x=lm.x, y=lm.y) for lm in face.landmarks],
            attributes=AttributesResponse(
                age=face.attributes.age, gender=face.attributes.gender,
                expression=face.attributes.expression, glasses=face.attributes.glasses
            ),
            confidence=face.confidence
        ))
    
    reading = None
    if include_reading and result.faces:
        reading_result = rules_engine.analyze(result.faces[0])
        if reading_result.success:
            reading = ReadingResponse(
                features=[FeatureResponse(
                    name=f.name, name_cn=f.name_cn, value=f.value,
                    description=f.description, fortune_impact=f.fortune_impact
                ) for f in reading_result.features],
                fortunes=[FortuneResponse(
                    category=f.category.value, level=f.level.value,
                    score=f.score, summary=f.summary, details=f.details
                ) for f in reading_result.fortunes],
                overall_score=reading_result.overall_score,
                summary=reading_result.summary,
                advice=reading_result.advice
            )
    
    return AnalyzeResponse(
        success=True, face_count=result.face_count, faces=faces,
        reading=reading, provider=result.provider,
        processing_time_ms=(time.time() - start_time) * 1000
    )


@router.post("/compare", response_model=CompareResponse, summary="人脸对比")
async def compare_faces(
    request: CompareRequest,
    manager: AIServiceManager = Depends(get_ai_manager)
):
    """对比两张人脸，判断是否同一人"""
    request_id = str(uuid.uuid4())[:8]
    set_request_id(request_id)
    
    logger.info("Face comparison request")
    
    image_a = request.image_a.get_bytes()
    image_b = request.image_b.get_bytes()
    
    if not image_a or not image_b:
        raise HTTPException(status_code=400, detail="Invalid image data")
    
    provider_name = None if request.provider == ProviderEnum.AUTO else request.provider.value
    result = manager.compare_faces(image_a, image_b, provider=provider_name)
    
    return CompareResponse(
        success=result.success,
        confidence=result.confidence,
        is_same_person=result.confidence >= request.threshold,
        threshold=request.threshold,
        provider=result.provider,
        error=result.error
    )


@router.post("/batch", response_model=BatchAnalyzeResponse, summary="批量分析")
async def batch_analyze(
    request: BatchAnalyzeRequest,
    manager: AIServiceManager = Depends(get_ai_manager)
):
    """批量分析多张图片"""
    request_id = str(uuid.uuid4())[:8]
    set_request_id(request_id)
    
    logger.info("Batch analysis", image_count=len(request.images))
    
    results = []
    success_count = failed_count = skipped_count = 0
    provider_name = None if request.provider == ProviderEnum.AUTO else request.provider.value
    reference_image = None
    
    for i, image_input in enumerate(request.images):
        image_bytes = image_input.get_bytes()
        if not image_bytes:
            failed_count += 1
            results.append(AnalyzeResponse(
                success=False, face_count=0, faces=[],
                provider=provider_name or "unknown", error="Invalid image"
            ))
            continue
        
        # 人脸比对
        if request.compare_faces and i > 0 and reference_image:
            cmp = manager.compare_faces(reference_image, image_bytes, provider=provider_name)
            if cmp.success and cmp.confidence < request.similarity_threshold:
                skipped_count += 1
                results.append(AnalyzeResponse(
                    success=True, face_count=0, faces=[], provider=cmp.provider,
                    error=f"Skipped: Different person ({cmp.confidence:.1f}%)"
                ))
                continue
        
        result = manager.detect_face(image_bytes, provider=provider_name)
        
        if result.success:
            success_count += 1
            if i == 0:
                reference_image = image_bytes
            
            faces = [FaceResponse(
                index=f.index,
                rectangle=FaceRectangleResponse(
                    left=f.rectangle.left, top=f.rectangle.top,
                    width=f.rectangle.width, height=f.rectangle.height
                ),
                landmarks=[LandmarkResponse(name=lm.name, x=lm.x, y=lm.y) for lm in f.landmarks],
                attributes=AttributesResponse(age=f.attributes.age, gender=f.attributes.gender),
                confidence=f.confidence
            ) for f in result.faces]
            
            results.append(AnalyzeResponse(
                success=True, face_count=result.face_count,
                faces=faces, provider=result.provider
            ))
        else:
            failed_count += 1
            results.append(AnalyzeResponse(
                success=False, face_count=0, faces=[],
                provider=result.provider, error=result.error
            ))
    
    return BatchAnalyzeResponse(
        success=True, total=len(request.images),
        success_count=success_count, failed_count=failed_count,
        skipped_count=skipped_count, results=results
    )
