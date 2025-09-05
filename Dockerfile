# 使用 RunPod 官方 PyTorch 镜像作为基础镜像
FROM runpod/pytorch:2.1.1-py3.10-cuda11.8.0-devel-ubuntu22.04

# 设置工作目录
WORKDIR /

# 设置环境变量
ENV PYTHONPATH=/workspace
ENV TRANSFORMERS_CACHE=/workspace/cache
ENV HF_HOME=/workspace/cache

# 创建缓存目录
RUN mkdir -p /workspace/cache

# 复制并安装依赖
COPY builder/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制处理函数
COPY src/handler.py .

# 预下载模型（可选，可以加快启动速度）
# RUN python -c "from transformers import AutoModelForImageSegmentation, AutoProcessor; AutoProcessor.from_pretrained('briaai/RMBG-1.4', trust_remote_code=True); AutoModelForImageSegmentation.from_pretrained('briaai/RMBG-1.4', trust_remote_code=True)"

# 启动命令
CMD ["python", "-u", "/handler.py"]
