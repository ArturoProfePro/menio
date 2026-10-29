FROM python:3.12-alpine

WORKDIR /app

COPY server.py ./
COPY fixtures ./fixtures

EXPOSE 8080

CMD ["python", "server.py", "--host", "0.0.0.0", "--port", "8080"]
