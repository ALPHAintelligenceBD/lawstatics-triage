FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY apps ./apps
COPY workers ./workers
RUN pip install --no-cache-dir fastapi uvicorn
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--app-dir", "apps"]
