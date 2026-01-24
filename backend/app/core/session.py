from typing import Dict, Optional, Any
from datetime import datetime, timedelta
import uuid
from app.core.exceptions import SessionNotFoundException
from app.core.config import get_settings

settings = get_settings()


class SessionManager:
    """Manages user conversation sessions."""

    def __init__(self):
        # In-memory storage for sessions (use Redis in production)
        self._sessions: Dict[str, Dict[str, Any]] = {}

    def create_session(self, form_id: str, pdf_path: str, fields: list) -> str:
        """Create a new conversation session.

        Args:
            form_id: Unique identifier for the form
            pdf_path: Path to the uploaded PDF file
            fields: List of form fields extracted from PDF

        Returns:
            session_id: Unique session identifier
        """
        session_id = str(uuid.uuid4())

        self._sessions[session_id] = {
            "session_id": session_id,
            "form_id": form_id,
            "pdf_path": pdf_path,
            "fields": fields,
            "current_field_index": 0,
            "collected_data": {},
            "conversation_history": [],
            "created_at": datetime.utcnow(),
            "last_activity": datetime.utcnow(),
            "completed": False
        }

        return session_id

    def get_session(self, session_id: str) -> Dict[str, Any]:
        """Retrieve a session by ID.

        Args:
            session_id: Session identifier

        Returns:
            Session data dictionary

        Raises:
            SessionNotFoundException: If session doesn't exist or is expired
        """
        if session_id not in self._sessions:
            raise SessionNotFoundException(session_id)

        session = self._sessions[session_id]

        # Check if session has expired
        timeout_delta = timedelta(seconds=settings.session_timeout)
        if datetime.utcnow() - session["last_activity"] > timeout_delta:
            self.delete_session(session_id)
            raise SessionNotFoundException(session_id)

        # Update last activity
        session["last_activity"] = datetime.utcnow()

        return session

    def update_session(self, session_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        """Update session data.

        Args:
            session_id: Session identifier
            updates: Dictionary of fields to update

        Returns:
            Updated session data
        """
        session = self.get_session(session_id)
        session.update(updates)
        session["last_activity"] = datetime.utcnow()
        return session

    def add_to_conversation_history(
        self,
        session_id: str,
        role: str,
        content: str
    ) -> None:
        """Add a message to conversation history.

        Args:
            session_id: Session identifier
            role: Message role (user/assistant)
            content: Message content
        """
        session = self.get_session(session_id)
        session["conversation_history"].append({
            "role": role,
            "content": content,
            "timestamp": datetime.utcnow().isoformat()
        })

    def store_field_data(
        self,
        session_id: str,
        field_name: str,
        value: Any
    ) -> None:
        """Store collected data for a form field.

        Args:
            session_id: Session identifier
            field_name: Name of the form field
            value: Collected value for the field
        """
        session = self.get_session(session_id)
        session["collected_data"][field_name] = value

    def get_collected_data(self, session_id: str) -> Dict[str, Any]:
        """Get all collected form data for a session.

        Args:
            session_id: Session identifier

        Returns:
            Dictionary of collected form data
        """
        session = self.get_session(session_id)
        return session["collected_data"]

    def mark_completed(self, session_id: str) -> None:
        """Mark a session as completed.

        Args:
            session_id: Session identifier
        """
        session = self.get_session(session_id)
        session["completed"] = True
        session["completed_at"] = datetime.utcnow()

    def delete_session(self, session_id: str) -> None:
        """Delete a session.

        Args:
            session_id: Session identifier
        """
        if session_id in self._sessions:
            del self._sessions[session_id]

    def cleanup_expired_sessions(self) -> int:
        """Remove all expired sessions.

        Returns:
            Number of sessions cleaned up
        """
        timeout_delta = timedelta(seconds=settings.session_timeout)
        current_time = datetime.utcnow()

        expired_sessions = [
            session_id
            for session_id, session in self._sessions.items()
            if current_time - session["last_activity"] > timeout_delta
        ]

        for session_id in expired_sessions:
            self.delete_session(session_id)

        return len(expired_sessions)


# Global session manager instance
session_manager = SessionManager()
