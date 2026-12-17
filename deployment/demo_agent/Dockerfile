# Built by Agent Runtime from the source archive (files sit at the archive root).
# TODO(platform_team): pin the base image by digest once an approved base image is chosen.
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

# Runs as an unprivileged user. The contract needs port 8080 on 0.0.0.0.
USER nobody
EXPOSE 8080
CMD ["python", "server.py"]
