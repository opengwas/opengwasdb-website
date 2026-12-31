# The opengwas.io web server: nginx serving a built site from a read-only mount.
# The site is built outside the container (deploy/update.sh) into
# ${OPENGWAS_WEB_ROOT}/site, and the container serves it as /srv/www/site.
#
#   docker compose -f deploy/compose.yaml up -d --build
#
# The image runs nginx as an unprivileged user on port 8080. At start-up it fills
# ${WEB_ROOT}, ${LISTEN_PORT}, ${APP_SOCKET} and ${LEGACY_URL} into the template below.
FROM nginxinc/nginx-unprivileged:1.30.6-alpine

USER root
RUN rm -f /etc/nginx/conf.d/default.conf && install -d -o 101 -g 101 /run/opengwas
USER 101

COPY site.conf.template /etc/nginx/templates/site.conf.template
ENV WEB_ROOT=/srv/www \
    LISTEN_PORT=8080 \
    APP_SOCKET=/run/opengwas/app.sock \
    LEGACY_URL=https://opengwas.io
EXPOSE 8080
