FROM python:3.13-slim-bookworm

# The build context is the repository root.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app

COPY trailnotes/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --gid 10001 trailnotes \
    && useradd --uid 10001 --gid 10001 --no-create-home trailnotes \
    && install -d -o trailnotes -g trailnotes /data

COPY trailnotes/__main__.py trailnotes/index.html ./trailnotes/
USER 10001:10001
EXPOSE 8080

ENTRYPOINT ["python", "-m", "trailnotes"]
CMD ["serve"]
