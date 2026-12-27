FROM python:3.13-slim AS base
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

FROM base AS test
RUN pip install --no-cache-dir pytest httpx
RUN python -m pytest

FROM base AS production
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
