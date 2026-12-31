# The app that makes Analysis pages and search results on request. This image holds
# only Python and its packages: the app's code comes from the release being served,
# in ${OPENGWAS_WEB_ROOT}/site/.app/ (deploy/wsgi.py).
FROM python:3.13-slim

COPY requirements.txt /srv/deploy/
RUN pip install --no-cache-dir -r /srv/deploy/requirements.txt \
    && install -d -o 101 -g 101 /run/opengwas
COPY wsgi.py gunicorn.conf.py /srv/deploy/

ENV OPENGWAS_WEB_ROOT=/srv/www \
    OPENGWAS_APP_SOCKET=/run/opengwas/app.sock
# The web server's user, so that it can use the socket.
USER 101:101
WORKDIR /srv/deploy
CMD ["gunicorn", "--config", "gunicorn.conf.py", "wsgi:app"]
