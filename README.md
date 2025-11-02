# Sports ReAct Agent

A ReAct-style agent that processes sports-related queries using multiple API providers.

## Features

- ReAct (Reason-Act-Observe) architecture
- Modular provider system
- Detailed logging and tracing
- Docker support
- FastAPI backend

## Setup

1. Copy `.env.example` to `.env` and fill in your API keys:
```bash
cp .env.example .env
```

2. Build and run with Docker:
```bash
docker-compose up --build
```

The API will be available at http://localhost:8000

## API Usage

Send queries to the `/query` endpoint:

```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"query": "What was the score of the last Colts game?"}'
```

## Adding New Providers

1. Create a new provider class in `app/providers/`
2. Inherit from `BaseProvider`
3. Implement required methods
4. Add the provider to `SportsAgent.providers` list

## Architecture

- `app/main.py` - FastAPI application
- `app/agent.py` - ReAct agent implementation
- `app/models.py` - Pydantic models
- `app/providers/` - API providers
  - `base.py` - Base provider interface
  - `sports_api.py` - Example provider implementation
