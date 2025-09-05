# RunPod Serverless 抠图服务部署指南

## 📁 项目结构

```
runpod_deployment/
├── Dockerfile              # Docker 构建文件
├── src/
│   └── handler.py          # 处理函数
├── builder/
│   └── requirements.txt    # 依赖包
├── test_payload.json       # 测试负载
└── README.md              # 本文档
```

## 🚀 部署步骤

### 1. 构建 Docker 镜像

```bash
# 在 runpod_deployment 目录下执行
docker build --platform linux/amd64 -t [你的用户名]/rmbg-matting:v1.0.0 .
```

### 2. 测试镜像

```bash
# 本地测试
docker run -it [你的用户名]/rmbg-matting:v1.0.0
```

### 3. 推送到 Docker Hub

```bash
# 登录 Docker Hub
docker login

# 推送镜像
docker push [你的用户名]/rmbg-matting:v1.0.0
```

### 4. 在 RunPod 控制台部署

1. 访问 [RunPod Console](https://www.console.runpod.io/serverless)
2. 点击 **New Endpoint**
3. 选择 **Import from Docker Registry**
4. 输入镜像地址：`docker.io/[你的用户名]/rmbg-matting:v1.0.0`
5. 配置设置：
   - **Endpoint Name**: `rmbg-matting-service`
   - **Endpoint Type**: `Queue`
   - **Worker Type**: `GPU`
   - **GPU Configuration**: 选择 `24 GB` (推荐)
   - **Container Disk**: `20 GB`
   - **Environment Variables**:
     ```
     PYTHONPATH=/workspace
     TRANSFORMERS_CACHE=/workspace/cache
     HF_HOME=/workspace/cache
     ```
6. 点击 **Deploy Endpoint**

## 📝 API 使用方法

### 请求格式

```json
{
  "input": {
    "image": "base64编码的图片数据",
    "return_mask": false
  }
}
```

### 响应格式

成功响应：
```json
{
  "success": true,
  "result_image": "base64编码的透明背景图片",
  "original_size": [宽度, 高度],
  "processed_size": [处理后宽度, 处理后高度],
  "mask": "base64编码的遮罩图片（如果 return_mask=true）"
}
```

错误响应：
```json
{
  "success": false,
  "error": "错误信息",
  "error_type": "错误类型"
}
```

## 🔧 配置说明

### GPU 配置推荐

| GPU 类型 | 内存 | 价格 | 适用场景 |
|---------|------|------|---------|
| 24 GB | 24GB | $0.00019/s | 推荐，性价比最高 |
| 48 GB | 48GB | $0.00034/s | 大批量处理 |
| 80 GB | 80GB | $0.00076/s | 超大图片处理 |

### 环境变量

- `PYTHONPATH=/workspace`: Python 路径
- `TRANSFORMERS_CACHE=/workspace/cache`: 模型缓存目录
- `HF_HOME=/workspace/cache`: Hugging Face 缓存目录

## 🧪 测试

使用提供的 `test_payload.json` 文件测试服务：

```bash
# 使用 RunPod CLI 测试
runpod endpoint run [ENDPOINT_ID] --input test_payload.json
```

## 📊 性能优化

1. **预下载模型**: 取消 Dockerfile 中的注释行来预下载模型
2. **调整批处理大小**: 根据 GPU 内存调整处理参数
3. **使用 SHA 标签**: 生产环境使用具体的 SHA 标签而不是版本标签

## 🔍 故障排除

1. **检查日志**: 在 RunPod 控制台查看详细日志
2. **验证镜像**: 确保镜像在本地能正常运行
3. **检查依赖**: 确保所有依赖都正确安装
4. **GPU 兼容性**: 确保选择的 GPU 类型支持所需的 CUDA 版本

## 📞 支持

如有问题，请检查：
1. RunPod 官方文档
2. 项目日志输出
3. Docker 镜像构建日志
