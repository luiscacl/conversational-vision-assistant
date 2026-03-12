from __future__ import annotations

from typing import Protocol
from uuid import uuid4

from ..models import SessionState


class SessionStore(Protocol):
    def create_session(self) -> SessionState:
        ...

    def get_session(self, session_id: str) -> SessionState | None:
        ...

    def delete_session(self, session_id: str) -> None:
        ...

    def session_count(self) -> int:
        ...


class InMemorySessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, SessionState] = {}

    def create_session(self) -> SessionState:
        session = SessionState(session_id=str(uuid4()))
        self._sessions[session.session_id] = session
        return session

    def get_session(self, session_id: str) -> SessionState | None:
        return self._sessions.get(session_id)

    def delete_session(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)

    def session_count(self) -> int:
        return len(self._sessions)


class PersistentSessionStore:
    def __init__(self, persistence: object) -> None:
        self._persistence = persistence
        self._sessions: dict[str, SessionState] = {}

    def create_session(self) -> SessionState:
        session = SessionState(session_id=str(uuid4()))
        self._sessions[session.session_id] = session
        if hasattr(self._persistence, "on_session_start"):
            self._persistence.on_session_start(session.session_id, session.turn_counter)
        return session

    def get_session(self, session_id: str) -> SessionState | None:
        return self._sessions.get(session_id)

    def delete_session(self, session_id: str) -> None:
        session = self._sessions.pop(session_id, None)
        if session is not None and hasattr(self._persistence, "save_session"):
            self._persistence.save_session(session)

    def session_count(self) -> int:
        return len(self._sessions)
