"""Settings for the pages made on request (deploy/wsgi.py)."""
import os

bind = "unix:" + os.environ["OPENGWAS_APP_SOCKET"]
umask = 0o007             # the web server shares the app's group
workers = int(os.environ.get("OPENGWAS_APP_WORKERS", "4"))
timeout = 30
worker_tmp_dir = "/dev/shm"
max_requests = 20000      # replace a worker now and then
max_requests_jitter = 2000
