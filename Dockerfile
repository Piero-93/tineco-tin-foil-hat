FROM python:3.12-alpine

# openssl creates the self-signed certificate on first start
RUN apk add --no-cache openssl

WORKDIR /app
COPY tinfoilhat ./tinfoilhat

ENV PYTHONUNBUFFERED=1 \
    TFH_DATA_DIR=/data
VOLUME /data
EXPOSE 8883 443

CMD ["python", "-m", "tinfoilhat"]
