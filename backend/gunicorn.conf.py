import multiprocessing

bind = "0.0.0.0:8000"
workers = max(2, multiprocessing.cpu_count() * 2 + 1)
worker_class = "uvicorn_worker.UvicornWorker"  # ASGI: serves HTTP and WebSockets
timeout = 120
accesslog = "-"
errorlog = "-"
