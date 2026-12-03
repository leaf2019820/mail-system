FROM python:3.12-slim

WORKDIR /app

# 先复制依赖文件，充分利用 Docker 镜像层缓存
COPY requirements.txt .
# 使用国内 PyPI 镜像源（清华），避免直连官方源在国内服务器上极慢
RUN pip install --no-cache-dir -r requirements.txt \
    -i https://pypi.tuna.tsinghua.edu.cn/simple

# 复制应用代码与模板
COPY app ./app
COPY templates ./templates

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
