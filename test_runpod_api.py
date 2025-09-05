#!/usr/bin/env python3
"""
RunPod API 测试脚本
用于测试部署在 RunPod 上的抠图服务
"""

import asyncio
import base64
import json
import os
import time
from pathlib import Path
from typing import Dict, Any, Optional

import httpx
from PIL import Image
import io


class RunPodAPITester:
    """RunPod API 测试器"""
    
    def __init__(self, api_key: str, endpoint_id: str):
        """
        初始化测试器
        
        Args:
            api_key: RunPod API 密钥
            endpoint_id: RunPod 端点 ID
        """
        self.api_key = api_key
        self.endpoint_id = endpoint_id
        self.base_url = "https://api.runpod.ai/v2"
        self.timeout = 300  # 5分钟超时
        
    def _get_headers(self) -> Dict[str, str]:
        """获取请求头"""
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
    
    def _create_test_image(self) -> str:
        """创建测试图片并返回 base64 编码"""
        # 创建一个简单的测试图片 (100x100 红色方块)
        img = Image.new('RGB', (100, 100), color='red')
        
        # 转换为 base64
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        img_data = buffer.getvalue()
        
        return base64.b64encode(img_data).decode('utf-8')
    
    def _load_image_as_base64(self, image_path: str) -> Optional[str]:
        """加载图片文件并转换为 base64"""
        try:
            with open(image_path, 'rb') as f:
                img_data = f.read()
            return base64.b64encode(img_data).decode('utf-8')
        except Exception as e:
            print(f"❌ 加载图片失败: {e}")
            return None
    
    async def run_sync_request(self, image_data: str, return_mask: bool = False) -> Optional[Dict[str, Any]]:
        """
        发送同步请求
        
        Args:
            image_data: base64 编码的图片数据
            return_mask: 是否返回蒙版
            
        Returns:
            API 响应结果
        """
        url = f"{self.base_url}/{self.endpoint_id}/runsync"
        
        payload = {
            "input": {
                "image": image_data,
                "return_mask": return_mask
            }
        }
        
        print(f"🚀 发送同步请求到: {url}")
        print(f"📝 请求参数: return_mask={return_mask}")
        print(f"📏 图片数据大小: {len(image_data)} 字符")
        print("-" * 60)
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    url,
                    headers=self._get_headers(),
                    json=payload
                )
                
                print(f"📥 响应状态码: {response.status_code}")
                
                if response.status_code == 200:
                    result = response.json()
                    print("✅ 请求成功!")
                    print("📄 响应内容:")
                    
                    # 美化输出，隐藏长的 base64 数据
                    display_result = result.copy()
                    if 'output' in display_result and isinstance(display_result['output'], dict):
                        for key, value in display_result['output'].items():
                            if isinstance(value, str) and len(value) > 100:
                                display_result['output'][key] = f"{value[:50]}...{value[-50:]} (长度: {len(value)})"
                    
                    print(json.dumps(display_result, indent=2, ensure_ascii=False))
                    return result
                else:
                    print(f"❌ 请求失败: HTTP {response.status_code}")
                    print(f"📄 错误内容: {response.text}")
                    return None
                    
        except httpx.TimeoutException:
            print(f"⏰ 请求超时 (>{self.timeout}秒)")
            return None
        except Exception as e:
            print(f"💥 请求出错: {str(e)}")
            return None
    
    async def run_async_request(self, image_data: str, return_mask: bool = False) -> Optional[Dict[str, Any]]:
        """
        发送异步请求并等待结果
        
        Args:
            image_data: base64 编码的图片数据
            return_mask: 是否返回蒙版
            
        Returns:
            API 响应结果
        """
        # 1. 提交任务
        run_url = f"{self.base_url}/{self.endpoint_id}/run"
        
        payload = {
            "input": {
                "image": image_data,
                "return_mask": return_mask
            }
        }
        
        print(f"🚀 提交异步任务到: {run_url}")
        print(f"📝 请求参数: return_mask={return_mask}")
        print(f"📏 图片数据大小: {len(image_data)} 字符")
        
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.post(
                    run_url,
                    headers=self._get_headers(),
                    json=payload
                )
                
                print(f"📥 提交响应状态码: {response.status_code}")
                
                if response.status_code != 200:
                    print(f"❌ 任务提交失败: {response.text}")
                    return None
                
                submit_result = response.json()
                job_id = submit_result.get('id')
                
                if not job_id:
                    print(f"❌ 未获取到任务 ID: {submit_result}")
                    return None
                
                print(f"✅ 任务提交成功! 任务 ID: {job_id}")
                
                # 2. 轮询任务状态
                status_url = f"{self.base_url}/{self.endpoint_id}/status/{job_id}"
                
                print("⏳ 等待任务完成...")
                start_time = time.time()
                
                while True:
                    status_response = await client.get(
                        status_url,
                        headers=self._get_headers()
                    )
                    
                    if status_response.status_code != 200:
                        print(f"❌ 状态查询失败: {status_response.text}")
                        return None
                    
                    status_result = status_response.json()
                    status = status_result.get('status')
                    
                    elapsed = time.time() - start_time
                    print(f"📊 任务状态: {status} (已等待 {elapsed:.1f}s)")
                    
                    if status == 'COMPLETED':
                        print("✅ 任务完成!")
                        
                        # 美化输出
                        display_result = status_result.copy()
                        if 'output' in display_result and isinstance(display_result['output'], dict):
                            for key, value in display_result['output'].items():
                                if isinstance(value, str) and len(value) > 100:
                                    display_result['output'][key] = f"{value[:50]}...{value[-50:]} (长度: {len(value)})"
                        
                        print("📄 最终结果:")
                        print(json.dumps(display_result, indent=2, ensure_ascii=False))
                        return status_result
                    
                    elif status == 'FAILED':
                        print(f"❌ 任务失败: {status_result}")
                        return None
                    
                    elif elapsed > self.timeout:
                        print(f"⏰ 任务超时 (>{self.timeout}s)")
                        return None
                    
                    # 等待 2 秒后再次查询
                    await asyncio.sleep(2)
                    
        except Exception as e:
            print(f"💥 异步请求出错: {str(e)}")
            return None
    
    def save_result_images(self, result: Dict[str, Any], prefix: str = "result") -> None:
        """保存结果图片到本地"""
        if not result or 'output' not in result:
            print("❌ 没有输出结果可保存")
            return
        
        output = result['output']
        saved_files = []
        
        # 保存处理后的图片
        if 'image' in output:
            try:
                img_data = base64.b64decode(output['image'])
                img_path = f"{prefix}_processed.png"
                with open(img_path, 'wb') as f:
                    f.write(img_data)
                saved_files.append(img_path)
                print(f"💾 已保存处理后图片: {img_path}")
            except Exception as e:
                print(f"❌ 保存处理后图片失败: {e}")
        
        # 保存蒙版图片
        if 'mask' in output:
            try:
                mask_data = base64.b64decode(output['mask'])
                mask_path = f"{prefix}_mask.png"
                with open(mask_path, 'wb') as f:
                    f.write(mask_data)
                saved_files.append(mask_path)
                print(f"💾 已保存蒙版图片: {mask_path}")
            except Exception as e:
                print(f"❌ 保存蒙版图片失败: {e}")
        
        if saved_files:
            print(f"✅ 共保存 {len(saved_files)} 个文件")


async def main():
    """主测试函数"""
    print("🧪 RunPod API 测试工具")
    print("=" * 60)
    
    # 从环境变量获取配置
    api_key = os.getenv('RUNPOD_API_KEY')
    endpoint_id = os.getenv('RUNPOD_ENDPOINT_ID', 'qdomldrrow345x')  # 从截图中看到的 ID
    
    if not api_key:
        print("❌ 请设置环境变量 RUNPOD_API_KEY")
        print("💡 使用方法: export RUNPOD_API_KEY=your-api-key")
        return
    
    print(f"🔑 API 密钥: {'*' * (len(api_key) - 4)}{api_key[-4:]}")
    print(f"🎯 端点 ID: {endpoint_id}")
    print()
    
    # 创建测试器
    tester = RunPodAPITester(api_key, endpoint_id)
    
    # 测试 1: 使用生成的测试图片 (同步)
    print("🧪 测试 1: 同步请求 - 生成的测试图片")
    test_image = tester._create_test_image()
    result1 = await tester.run_sync_request(test_image, return_mask=True)
    
    if result1:
        tester.save_result_images(result1, "test1_sync")
    
    print("\n" + "=" * 60 + "\n")
    
    # 测试 2: 使用生成的测试图片 (异步)
    print("🧪 测试 2: 异步请求 - 生成的测试图片")
    result2 = await tester.run_async_request(test_image, return_mask=False)
    
    if result2:
        tester.save_result_images(result2, "test2_async")
    
    print("\n" + "=" * 60 + "\n")
    
    # 测试 3: 如果有本地图片文件
    test_image_path = "test_image.jpg"  # 您可以放一张测试图片
    if os.path.exists(test_image_path):
        print(f"🧪 测试 3: 本地图片文件 - {test_image_path}")
        local_image = tester._load_image_as_base64(test_image_path)
        if local_image:
            result3 = await tester.run_sync_request(local_image, return_mask=True)
            if result3:
                tester.save_result_images(result3, "test3_local")
    else:
        print(f"💡 提示: 如果您有测试图片，可以命名为 '{test_image_path}' 放在当前目录")
    
    print("\n🎉 测试完成!")


if __name__ == "__main__":
    asyncio.run(main())
