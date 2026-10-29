FROM postgres:17-alpine

RUN apk add --no-cache aws-cli gzip

COPY backup-r2.sh /usr/local/bin/backup-r2.sh
RUN chmod +x /usr/local/bin/backup-r2.sh

ENTRYPOINT ["/usr/local/bin/backup-r2.sh"]
