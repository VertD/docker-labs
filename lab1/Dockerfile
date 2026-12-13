FROM python:3.13-slim-bookworm

WORKDIR /app
RUN groupadd --gid 10001 trailnotes \
    && useradd --uid 10001 --gid 10001 --no-create-home trailnotes \
    && install -d -o trailnotes -g trailnotes /data

COPY trailnotes/__main__.py trailnotes/index.html ./trailnotes/
USER 10001:10001
EXPOSE 8080

CMD ["python", "-m", "trailnotes"]
