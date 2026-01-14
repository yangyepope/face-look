"""
AI 服务管理器

管理多个 AI 提供者，提供统一接口
支持自动 failover 和提供者选择
"""

from typing import Dict, Optional, List, Type

from app.services.provider_base import (
    AIProviderBase, ProviderType, DetectionResult, ComparisonResult
)
from app.services.aliyun_provider import AliyunProvider
from app.services.tencent_provider import TencentProvider
from app.utils.logger import get_logger
from app.core.config import settings

logger = get_logger("ai_service")


class AIServiceManager:
    """AI 服务管理器"""
    
    PROVIDER_CLASSES: Dict[ProviderType, Type[AIProviderBase]] = {
        ProviderType.ALIYUN: AliyunProvider,
        ProviderType.TENCENT: TencentProvider,
    }
    
    def __init__(self):
        self._providers: Dict[str, AIProviderBase] = {}
        self._default_provider: Optional[str] = None
        self._initialized = False
    
    def initialize(self) -> bool:
        """初始化所有配置的提供者"""
        logger.info("Initializing AI Service Manager...")
        
        # 初始化阿里云
        if settings.aliyun_available:
            try:
                provider = AliyunProvider()
                if provider.initialize():
                    self._providers[ProviderType.ALIYUN.value] = provider
                    logger.info("Aliyun provider registered")
            except Exception as e:
                logger.error("Failed to initialize Aliyun provider", error=str(e))
        
        # 初始化腾讯云
        if settings.tencent_available:
            try:
                provider = TencentProvider()
                if provider.initialize():
                    self._providers[ProviderType.TENCENT.value] = provider
                    logger.info("Tencent provider registered")
            except Exception as e:
                logger.error("Failed to initialize Tencent provider", error=str(e))
        
        # 设置默认提供者
        if self._providers:
            default = settings.default_ai_provider
            if default in self._providers:
                self._default_provider = default
            else:
                self._default_provider = list(self._providers.keys())[0]
            
            self._initialized = True
            logger.info(
                "AI Service Manager initialized",
                providers=list(self._providers.keys()),
                default=self._default_provider
            )
            return True
        
        logger.error("No AI providers available")
        return False
    
    @property
    def is_initialized(self) -> bool:
        return self._initialized
    
    @property
    def available_providers(self) -> List[str]:
        return list(self._providers.keys())
    
    @property
    def default_provider(self) -> Optional[str]:
        return self._default_provider
    
    def get_provider(self, name: Optional[str] = None) -> Optional[AIProviderBase]:
        """获取指定或默认提供者"""
        if name is None:
            name = self._default_provider
        return self._providers.get(name)
    
    def detect_face(
        self, 
        image_data: bytes, 
        image_type: str = "jpg",
        provider: Optional[str] = None,
        enable_failover: bool = True
    ) -> DetectionResult:
        """检测人脸"""
        if not self._initialized:
            return DetectionResult(
                success=False, face_count=0, faces=[],
                provider="none", error="AI Service not initialized"
            )
        
        providers_to_try = self._get_providers_to_try(provider, enable_failover)
        
        last_error = None
        for provider_name in providers_to_try:
            provider_instance = self._providers.get(provider_name)
            if not provider_instance:
                continue
            
            try:
                logger.debug("Trying face detection", provider=provider_name)
                result = provider_instance.detect_face(image_data, image_type)
                if result.success:
                    return result
                last_error = result.error
            except Exception as e:
                last_error = str(e)
                logger.error("Provider detection exception", provider=provider_name, error=str(e))
        
        return DetectionResult(
            success=False, face_count=0, faces=[],
            provider=provider or self._default_provider or "none",
            error=f"All providers failed: {last_error}"
        )
    
    def detect_face_from_url(
        self,
        image_url: str,
        provider: Optional[str] = None,
        enable_failover: bool = True
    ) -> DetectionResult:
        """从URL检测人脸"""
        if not self._initialized:
            return DetectionResult(
                success=False, face_count=0, faces=[],
                provider="none", error="AI Service not initialized"
            )
        
        providers_to_try = self._get_providers_to_try(provider, enable_failover)
        
        last_error = None
        for provider_name in providers_to_try:
            provider_instance = self._providers.get(provider_name)
            if not provider_instance:
                continue
            
            try:
                result = provider_instance.detect_face_from_url(image_url)
                if result.success:
                    return result
                last_error = result.error
            except Exception as e:
                last_error = str(e)
        
        return DetectionResult(
            success=False, face_count=0, faces=[],
            provider=provider or self._default_provider or "none",
            error=f"All providers failed: {last_error}"
        )
    
    def compare_faces(
        self,
        image_a: bytes,
        image_b: bytes,
        image_type: str = "jpg",
        provider: Optional[str] = None,
        enable_failover: bool = True
    ) -> ComparisonResult:
        """比对人脸"""
        if not self._initialized:
            return ComparisonResult(
                success=False, confidence=0, is_same_person=False,
                threshold=70, provider="none", error="AI Service not initialized"
            )
        
        providers_to_try = self._get_providers_to_try(provider, enable_failover)
        
        last_error = None
        for provider_name in providers_to_try:
            provider_instance = self._providers.get(provider_name)
            if not provider_instance:
                continue
            
            try:
                result = provider_instance.compare_faces(image_a, image_b, image_type)
                if result.success:
                    return result
                last_error = result.error
            except Exception as e:
                last_error = str(e)
        
        return ComparisonResult(
            success=False, confidence=0, is_same_person=False,
            threshold=70, provider=provider or self._default_provider or "none",
            error=f"All providers failed: {last_error}"
        )
    
    def health_check(self) -> Dict[str, bool]:
        """健康检查"""
        results = {}
        for name, provider in self._providers.items():
            try:
                results[name] = provider.health_check()
            except Exception:
                results[name] = False
        return results
    
    def _get_providers_to_try(self, provider: Optional[str], enable_failover: bool) -> List[str]:
        """获取要尝试的提供者列表"""
        if provider and not enable_failover:
            return [provider] if provider in self._providers else []
        
        if provider and provider in self._providers:
            others = [p for p in self._providers.keys() if p != provider]
            return [provider] + others if enable_failover else [provider]
        
        if self._default_provider:
            others = [p for p in self._providers.keys() if p != self._default_provider]
            return [self._default_provider] + others
        
        return list(self._providers.keys())


# 全局实例
ai_service = AIServiceManager()


def get_ai_service() -> AIServiceManager:
    """获取 AI 服务管理器实例"""
    return ai_service
