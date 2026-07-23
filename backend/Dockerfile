FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY septr ./septr
COPY config ./config
RUN pip install --no-cache-dir -e .

ENV PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["python", "-m", "septr", "serve", "--host", "0.0.0.0", "--port", "8000"]
