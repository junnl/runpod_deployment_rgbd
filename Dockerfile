# 使用稳定的 PyTorch 基础镜像
FROM pytorch/pytorch:2.0.1-cuda11.7-cudnn8-devel

# 设置工作目录
WORKDIR /

# 设置环境变量
ENV PYTHONPATH=/workspace
ENV TRANSFORMERS_CACHE=/workspace/cache
ENV HF_HOME=/workspace/cache

# 创建缓存目录
RUN mkdir -p /workspace/cache

# 更新 pip 并复制依赖文件
RUN pip install --upgrade pip
COPY builder/requirements.txt .

# 安装依赖（分步安装以便调试）
RUN pip install --no-cache-dir runpod>=1.6.0
RUN pip install --no-cache-dir torch==2.0.1 torchvision==0.15.2 --index-url https://download.pytorch.org/whl/cu117
RUN pip install --no-cache-dir transformers==4.35.2 accelerate==0.24.1
RUN pip install --no-cache-dir -r requirements.txt

# 验证关键包安装
RUN python -c "import torch; print(f'PyTorch version: {torch.__version__}')"
RUN python -c "import transformers; print(f'Transformers version: {transformers.__version__}')"
RUN python -c "import runpod; print('RunPod SDK imported successfully')"

# 复制处理函数
COPY src/handler.py .

# 预下载模型（可选，可以加快启动速度）
# RUN python -c "from transformers import AutoModelForImageSegmentation, AutoProcessor; AutoProcessor.from_pretrained('briaai/RMBG-1.4', trust_remote_code=True); AutoModelForImageSegmentation.from_pretrained('briaai/RMBG-1.4', trust_remote_code=True)"

# 启动命令
CMD ["python", "-u", "/handler.py"]
