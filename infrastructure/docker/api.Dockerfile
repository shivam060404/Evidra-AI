FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p .data && chown 10001 .data
USER 10001
CMD ["uvicorn","backend.api.app.main:app","--host","0.0.0.0","--no-access-log"]
