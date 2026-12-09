"""Gunicorn Production WSGI/ASGI Configuration using Uvicorn Workers."""

import multiprocessing
import os

port = os.getenv("PORT", "8000")
bind = os.getenv("GUNICORN_BIND", f"0.0.0.0:{port}")
workers = int(os.getenv("WEB_CONCURRENCY", os.getenv("GUNICORN_WORKERS", min(multiprocessing.cpu_count() * 2 + 1, 8))))
worker_class = "uvicorn.workers.UvicornWorker"
keepalive = 65
timeout = 120
graceful_timeout = 30
loglevel = os.getenv("LOG_LEVEL", "info")
accesslog = "-"
errorlog = "-"
