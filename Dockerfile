FROM public.ecr.aws/docker/library/python:3.12-slim
WORKDIR /app
COPY server.py CHANGEME.md ./
COPY templates/ templates/
# Port 80 matches the lab's container port; the lab image runs as root to bind it.
ENV PORT=80 PYTHONUNBUFFERED=1
EXPOSE 80
CMD ["python3", "server.py"]
