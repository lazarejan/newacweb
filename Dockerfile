FROM python:3.13-slim AS base
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ENV USER=GGE
ENV PASS=qweasz
COPY . .

FROM base AS test
RUN pip install --no-cache-dir pytest httpx
RUN python -m pytest

FROM base AS production
CMD ["gunicorn", "-w", "4", "-b", "127.0.0.1:5000"]
