FROM python:3.12-slim
WORKDIR /app/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m -u 1000 user
COPY --chown=user backend/ ./
COPY frontend/dist/ /app/frontend/dist/
ENV FINPULSE_DB=/tmp/empty.db HOME=/home/user
USER user
CMD ["python","-m","uvicorn","space:app","--host","0.0.0.0","--port","7860"]
