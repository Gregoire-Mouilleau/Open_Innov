FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
# PyTorch version CPU (image beaucoup plus légère que la version CUDA)
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
COPY app ./app
COPY scripts ./scripts
COPY weights ./weights
ENV AI_MODEL_DIR=/srv/models
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
