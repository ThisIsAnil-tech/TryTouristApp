# Intelligent Edge-Based Tourist Safety and Emergency Response System

This is the backend and admin dashboard for the Tourist Safety project.

## Requirements
- Docker
- Docker Compose

## Quickstart

1. Ensure Docker is running.
2. Run `docker-compose up --build -d`
3. Seed the admin account by running: 
   `docker-compose exec backend python scripts/seed_admin.py`
4. The backend API is available at http://localhost:8000
5. The API documentation is at http://localhost:8000/docs
6. The admin dashboard is at http://localhost:5173
7. Login to the dashboard using the credentials printed by the seed script.

## Environment Setup
A `.env.example` file is provided at the root.

## Testing
Run tests inside the backend container:
`docker-compose exec backend pytest`
