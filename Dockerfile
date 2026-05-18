# ── Base image ───────────────────────────────────────────────────────────────
# Slim variant keeps the image small — no unnecessary OS packages
FROM python:3.13-slim

# ── Working directory ─────────────────────────────────────────────────────────
# All subsequent commands run from /app inside the container
WORKDIR /app

# ── Dependencies ──────────────────────────────────────────────────────────────
# Copy requirements first so Docker caches this layer.
# If only app code changes, this layer won't re-run (faster rebuilds).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── Application code ──────────────────────────────────────────────────────────
COPY app.py .
COPY static/ static/
COPY templates/ templates/

# ── Database path ─────────────────────────────────────────────────────────────
# Points the app at /data so the SQLite file lives on the mounted EBS volume.
# Locally you can override this with -e DB_PATH=./rent_tracker.db
ENV DB_PATH=/data/rent_tracker.db

# ── Port ──────────────────────────────────────────────────────────────────────
# Documents that the container listens on 8000 (doesn't actually publish it)
EXPOSE 8000

# ── Start command ─────────────────────────────────────────────────────────────
# Binds to 0.0.0.0 so the app is reachable from outside the container
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]