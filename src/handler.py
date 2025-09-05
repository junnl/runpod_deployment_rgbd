"""
RunPod Serverless Handler for RMBG-1.4 Background Removal
优化版本 - 支持高质量抠图和错误处理
"""

import runpod
import torch
import base64
import io
import logging
from PIL import Image
from transformers import AutoModelForImageSegmentation, AutoProcessor
import numpy as np
import cv2
from typing import Dict, Any, Optional, Tuple
import traceback
import os

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class RMBGMattingService:
    """RMBG-1.4 抠图服务"""
    
    def __init__(self):
        self.model = None
        self.processor = None
        self.device = None
        self._initialize_model()
    
    def _initialize_model(self):
        """初始化模型"""
        try:
            # 检测设备
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
            logger.info(f"Using device: {self.device}")
            
            # 加载模型和处理器
            model_name = "briaai/RMBG-1.4"
            logger.info(f"Loading model: {model_name}")
            
            self.processor = AutoProcessor.from_pretrained(
                model_name,
                trust_remote_code=True
            )
            
            self.model = AutoModelForImageSegmentation.from_pretrained(
                model_name,
                trust_remote_code=True,
                torch_dtype=torch.float16 if self.device == "cuda" else torch.float32
            )
            
            self.model.to(self.device)
            self.model.eval()
            
            logger.info("Model loaded successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize model: {str(e)}")
            raise
    
    def _decode_image(self, image_data: str) -> Image.Image:
        """解码 base64 图片"""
        try:
            # 移除 data URL 前缀（如果存在）
            if image_data.startswith('data:image'):
                image_data = image_data.split(',')[1]
            
            # 解码 base64
            image_bytes = base64.b64decode(image_data)
            image = Image.open(io.BytesIO(image_bytes))
            
            # 转换为 RGB
            if image.mode != 'RGB':
                image = image.convert('RGB')
            
            return image
            
        except Exception as e:
            logger.error(f"Failed to decode image: {str(e)}")
            raise ValueError(f"Invalid image data: {str(e)}")
    
    def _encode_image(self, image: Image.Image, format: str = 'PNG') -> str:
        """编码图片为 base64"""
        try:
            buffer = io.BytesIO()
            image.save(buffer, format=format, optimize=True)
            image_bytes = buffer.getvalue()
            return base64.b64encode(image_bytes).decode('utf-8')
        except Exception as e:
            logger.error(f"Failed to encode image: {str(e)}")
            raise
    
    def _resize_image(self, image: Image.Image, max_size: int = 1024) -> Tuple[Image.Image, Tuple[int, int]]:
        """调整图片大小，保持宽高比"""
        original_size = image.size
        
        # 如果图片已经足够小，直接返回
        if max(original_size) <= max_size:
            return image, original_size
        
        # 计算新尺寸
        ratio = max_size / max(original_size)
        new_size = (int(original_size[0] * ratio), int(original_size[1] * ratio))
        
        # 调整大小
        resized_image = image.resize(new_size, Image.Resampling.LANCZOS)
        return resized_image, original_size
    
    def _post_process_mask(self, mask: np.ndarray, original_size: Tuple[int, int]) -> np.ndarray:
        """后处理遮罩"""
        try:
            # 确保遮罩是 0-255 范围
            if mask.max() <= 1.0:
                mask = (mask * 255).astype(np.uint8)
            else:
                mask = mask.astype(np.uint8)
            
            # 调整回原始尺寸
            if mask.shape[:2] != (original_size[1], original_size[0]):
                mask = cv2.resize(mask, original_size, interpolation=cv2.INTER_LANCZOS4)
            
            # 应用形态学操作优化边缘
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
            mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
            
            # 高斯模糊平滑边缘
            mask = cv2.GaussianBlur(mask, (3, 3), 0.5)
            
            return mask
            
        except Exception as e:
            logger.error(f"Failed to post-process mask: {str(e)}")
            return mask
    
    def remove_background(self, image_data: str, return_mask: bool = False) -> Dict[str, Any]:
        """移除背景"""
        try:
            # 解码输入图片
            input_image = self._decode_image(image_data)
            logger.info(f"Input image size: {input_image.size}")
            
            # 调整图片大小
            processed_image, original_size = self._resize_image(input_image)
            
            # 预处理
            inputs = self.processor(processed_image, return_tensors="pt")
            inputs = {k: v.to(self.device) for k, v in inputs.items()}
            
            # 推理
            with torch.no_grad():
                outputs = self.model(**inputs)
                mask = outputs.logits.sigmoid().cpu().numpy()[0, 0]
            
            # 后处理遮罩
            mask = self._post_process_mask(mask, original_size)
            
            # 创建透明背景图片
            input_array = np.array(input_image)
            
            # 创建 RGBA 图片
            result_array = np.zeros((input_array.shape[0], input_array.shape[1], 4), dtype=np.uint8)
            result_array[:, :, :3] = input_array  # RGB 通道
            result_array[:, :, 3] = mask  # Alpha 通道
            
            result_image = Image.fromarray(result_array, 'RGBA')
            
            # 编码结果
            result_base64 = self._encode_image(result_image, 'PNG')
            
            response = {
                "success": True,
                "result_image": result_base64,
                "original_size": original_size,
                "processed_size": processed_image.size
            }
            
            # 如果需要返回遮罩
            if return_mask:
                mask_image = Image.fromarray(mask, 'L')
                mask_base64 = self._encode_image(mask_image, 'PNG')
                response["mask"] = mask_base64
            
            logger.info("Background removal completed successfully")
            return response
            
        except Exception as e:
            logger.error(f"Background removal failed: {str(e)}")
            logger.error(traceback.format_exc())
            return {
                "success": False,
                "error": str(e),
                "error_type": type(e).__name__
            }

# 全局服务实例
matting_service = None

def initialize_service():
    """初始化服务"""
    global matting_service
    if matting_service is None:
        logger.info("Initializing RMBG matting service...")
        matting_service = RMBGMattingService()
        logger.info("Service initialized successfully")

def handler(event: Dict[str, Any]) -> Dict[str, Any]:
    """RunPod 处理函数"""
    try:
        # 确保服务已初始化
        if matting_service is None:
            initialize_service()
        
        # 获取输入数据
        input_data = event.get("input", {})
        
        # 验证输入
        if not input_data:
            return {
                "success": False,
                "error": "No input data provided"
            }
        
        image_data = input_data.get("image")
        if not image_data:
            return {
                "success": False,
                "error": "No image data provided"
            }
        
        # 获取可选参数
        return_mask = input_data.get("return_mask", False)
        
        # 处理图片
        result = matting_service.remove_background(image_data, return_mask)
        
        return result
        
    except Exception as e:
        logger.error(f"Handler error: {str(e)}")
        logger.error(traceback.format_exc())
        return {
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__
        }

# 本地测试
if __name__ == "__main__":
    # 测试用的小图片 (1x1 像素的透明 PNG)
    test_image = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
    
    test_event = {
        "input": {
            "image": test_image,
            "return_mask": True
        }
    }
    
    print("Testing handler...")
    result = handler(test_event)
    print(f"Result: {result.get('success', False)}")
    
    if not result.get('success'):
        print(f"Error: {result.get('error')}")

# RunPod 启动
runpod.serverless.start({"handler": handler})
