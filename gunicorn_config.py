# Gunicorn configuration file

bind = "0.0.0.0:80"
workers = 1
timeout = 120  # 2 минуты для долгих API запросов
worker_class = "sync"
worker_connections = 1000
max_requests = 1000
max_requests_jitter = 50
preload_app = True

# Logging
accesslog = "-"
errorlog = "-"
loglevel = "info"

# Process naming
proc_name = 'legal_ai_gunicorn'

# Server mechanics
daemon = False
pidfile = None
user = None
group = None
tmp_upload_dir = None