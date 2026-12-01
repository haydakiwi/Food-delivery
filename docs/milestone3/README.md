# Milestone 3 Deployment Artifacts

The authoritative deployment files are maintained at the repository root:

- Dockerfile
- docker-compose.yml

Build the backend image:

```bash
docker build --platform linux/amd64 -t food-delivery .
```

Run with Docker Compose:

```bash
docker compose up --build
```

The repository-root Dockerfile and docker-compose.yml should be used for deployment and evaluation.
