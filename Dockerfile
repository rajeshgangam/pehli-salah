FROM python:3.12-slim
WORKDIR /srv
# Offline fallback voice (Hindi, Telugu, English) for devices with no browser voice.
# Best effort: if this install fails the build still succeeds and the app simply shows text.
RUN (apt-get update && apt-get install -y --no-install-recommends espeak-ng) >/dev/null 2>&1 || echo "espeak-ng not installed: browser voices only"; \
    rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY static ./static
COPY tests ./tests
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
