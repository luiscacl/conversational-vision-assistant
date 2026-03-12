# Conversational Vision Assistant

## Overview

Conversational Vision Assistant is a real-time voice and vision system for trade shows and product demos. From the browser, the user starts a session, activates the webcam and microphone, and asks questions while pointing the camera at an item or scene. The frontend sends audio chunks and recent image snapshots to a FastAPI backend over WebSocket, where the system manages sessions and turns, detects speech end, runs transcription and vision analysis, and composes a contextual response.

The result is returned to the UI as a chat-style conversation that combines what the user said with what the system saw. The implementation covers the complete Tier 1 flow and all Tier 2 features, extending the core pipeline with conversation memory, SQLite persistence, browser-based text-to-speech, and a real-time observability view for health, latency, and pipeline errors.

## Tech Stack

### Frontend

- React
- TypeScript
- Vite
- lucide-react

### Backend

- Python 3.10+
- FastAPI
- OpenAI Python SDK
- SQLAlchemy
- structlog
- python-dotenv

### Database

- SQLite

### Testing

- pytest

## Prerequisites

Before starting, make sure you have:

- Python 3.10 or newer
- Node.js 20 or newer
- npm
- an OpenAI API key

## Environment Configuration

This project includes example environment files for both the backend and frontend.

### Backend environment

Copy the backend example file:

```bash
cp backend/.env.example backend/.env
```

Then update `backend/.env` with your OpenAI API key:

```env
OPENAI_API_KEY=your_api_key_here
```

Optional settings:

```env
PERSISTENCE_ENABLED=false
DATABASE_URL=sqlite:///../data/assistant.db
VISION_FORCE_ERROR=false
```

- Set `PERSISTENCE_ENABLED=true` to enable Tier 2 persistence.
- Set `VISION_FORCE_ERROR=true` to intentionally force a failure in the vision stage for testing and observability validation.

`OPENAI_API_KEY` is required for the backend to run correctly. `VISION_FORCE_ERROR` is intended for development and testing only.

### Frontend environment

Copy the frontend example file if needed:

```bash
cp frontend/.env.example frontend/.env
```

Default local values:

```env
VITE_API_BASE_URL=http://localhost:8000
VITE_WS_BASE_URL=ws://localhost:8000/ws
```

If these values already match your local setup, no changes are required.

## Local Setup

### 1. Clone the repository

```bash
git clone <your-repo-url>
cd <your-repo-folder>
```

### 2. Create and activate a Python virtual environment

From the `backend` directory:

#### macOS and Linux

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
```

#### Windows PowerShell

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install backend dependencies

With the virtual environment active, from the `backend` directory:

```bash
pip install -r requirements.txt
```

### 4. Install frontend dependencies

From the project root:

```bash
cd frontend
npm install
```

### 5. Configure environment variables

Make sure you copied the example environment files and updated the required values before starting the application.

## Running the Application

Run the backend and frontend in separate terminals.

### Start the backend

From the `backend` directory, with the virtual environment active:

```bash
uvicorn app.main:app --reload
```

The backend will be available at:

```text
http://localhost:8000
```

### Start the frontend

In a second terminal, from the project root:

```bash
cd frontend
npm run dev
```

The frontend will be available at:

```text
http://localhost:5173
```

## Enable Persistence

If you want to enable Tier 2 persistence, update `backend/.env` with:

```env
PERSISTENCE_ENABLED=true
DATABASE_URL=sqlite:///../data/assistant.db
```

Then restart the backend.

When persistence is enabled, the application stores sessions, turns, messages, visual context, pipeline events, and pipeline errors in SQLite.

## How to Use the App

1. Open the frontend in your browser.
2. Click **Start Conversation**.
3. Allow camera and microphone access when prompted.
4. Speak while pointing the camera at an object or scene.
5. The application will transcribe your speech, analyze the latest frame, and return an assistant response in the chat.
6. Click **Stop Conversation** to end the session and release media resources.

## Runtime Flow

During a live session, the application follows this sequence:

1. The frontend opens the media devices and the WebSocket connection.
2. The backend creates a session and confirms readiness.
3. The frontend then starts sending audio chunks and recent visual snapshots.
4. The backend creates a turn as soon as audio arrives and uses the audio activity hints only as input to its own speech end policy.
5. Once the backend decides speech has ended, the frontend stops recording, flushes the remaining chunk delivery, sends the latest frame, and confirms end of utterance.
6. The backend then finalizes the turn through transcription, vision analysis, context building, and response composition, and returns the assistant response with metrics and memory metadata.
7. The frontend appends the result to the chat, updates diagnostics, and schedules the next turn.

## Health Endpoints

The backend exposes the following endpoints:

- `GET /health/live`
- `GET /health/ready`
- `GET /health`

These endpoints are intended for runtime diagnostics and service readiness checks.

## Testing

Run backend tests from the project root with the virtual environment active:

```bash
cd backend
python -m pytest tests -v
```

## Notes

- Persistence is optional and can be disabled through configuration.
- Active sessions still live in memory during runtime.
- SQLite is intended for local development and Tier 2 persistence, not high-scale production traffic.
- Browser text-to-speech depends on the voices available in the local operating system and browser.

## Troubleshooting

### Backend starts but frontend cannot connect

Check that:

- the backend is running on port `8000`
- the frontend is using the correct API and WebSocket URLs
- the browser is not blocking local permissions or mixed-content requests

### Microphone or camera does not work

Check that:

- browser permissions were granted
- no other application is currently using the device
- the browser supports the required media APIs

### Persistence does not write data

Check that:

- `PERSISTENCE_ENABLED=true` is set in `backend/.env`
- `DATABASE_URL` points to a writable location
- the backend was restarted after changing environment variables

### Text-to-speech does not play

Check that:

- text-to-speech is enabled in the UI
- the browser supports and allows speech synthesis
- your system has an available voice for the expected language
