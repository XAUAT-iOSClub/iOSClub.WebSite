FROM alpine:3.23

# pg_dump 不能低于数据库服务端的主版本，升级 PostgreSQL 时同步升级这里。
RUN apk add --no-cache postgresql18-client python3 py3-boto3 ca-certificates tzdata

# 与 WebAPI 容器的用户同号（.NET 镜像的 APP_UID），这样才能读取共享数据卷。
RUN addgroup -g 1654 backup && adduser -D -H -u 1654 -G backup backup \
    && install -d -o backup -g backup -m 700 /backup

COPY backup.py /usr/local/bin/iosclub-backup
RUN chmod 755 /usr/local/bin/iosclub-backup

ENV PYTHONUNBUFFERED=1
USER backup
VOLUME /backup
CMD ["iosclub-backup", "loop"]
