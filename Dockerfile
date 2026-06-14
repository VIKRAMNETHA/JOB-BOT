FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1
# Ensure Python will search /app for top-level packages
ENV PYTHONPATH=/app
WORKDIR /app

# Install system dependencies required by Playwright and common libs
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        curl \
        ca-certificates \
        gnupg \
        libnss3 \
        libatk1.0-0 \
        libatk-bridge2.0-0 \
        libcups2 \
        libdrm2 \
        libxkbcommon0 \
        libxcomposite1 \
        libxrandr2 \
        libasound2 \
        libgbm1 \
        libgtk-3-0 \
        libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements early for better cache usage
COPY requirements.txt /app/requirements.txt

RUN pip install --upgrade pip setuptools wheel \
    && pip install -r /app/requirements.txt || true

# Install Playwright
RUN pip install playwright

# Copy project
COPY . /app

# Install Playwright browsers and dependencies
RUN python -m playwright install --with-deps || true

EXPOSE 8080

# Use module-style run so Python treats 'app' as a package
CMD ["python", "-m", "app.main"]
