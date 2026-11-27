FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY pyproject.toml README.md ./
COPY app ./app
COPY configs ./configs
RUN pip install --no-cache-dir .

ENTRYPOINT ["govflow"]
CMD ["web"]
