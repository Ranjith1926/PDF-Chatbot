# Convenience targets. On Windows use `make` via Git Bash / WSL, or run the
# underlying commands directly (see README).

.PHONY: help install backend frontend test docker-up docker-down

help:
	@echo "install     Install backend + frontend dependencies"
	@echo "backend     Run the FastAPI backend (port 8000)"
	@echo "frontend    Run the Streamlit frontend (port 8501)"
	@echo "test        Run backend unit tests"
	@echo "docker-up   Build & start the full stack with docker compose"
	@echo "docker-down Stop the stack"

install:
	pip install -r backend/requirements.txt
	pip install -r frontend/requirements.txt

backend:
	cd backend && uvicorn app.main:app --reload --port 8000

frontend:
	cd frontend && streamlit run streamlit_app.py

test:
	cd backend && pytest

docker-up:
	docker compose up --build

docker-down:
	docker compose down
