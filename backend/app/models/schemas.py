from pydantic import BaseModel, Field
from typing import Dict, List, Any, Optional
from datetime import datetime
from enum import Enum


class FieldType(str, Enum):
    """Enum for PDF form field types."""
    TEXT = "text"
    CHECKBOX = "checkbox"
    RADIO = "radio"
    DROPDOWN = "dropdown"
    SIGNATURE = "signature"
    DATE = "date"
    NUMBER = "number"


class FormField(BaseModel):
    """Model for a single form field."""
    name: str = Field(..., description="Field name/identifier")
    type: FieldType = Field(..., description="Field type")
    label: Optional[str] = Field(None, description="Human-readable label")
    required: bool = Field(False, description="Whether field is required")
    options: Optional[List[str]] = Field(None, description="Options for dropdown/radio fields")
    default_value: Optional[str] = Field(None, description="Default value")
    constraints: Optional[Dict[str, Any]] = Field(None, description="Field constraints")


class FormUploadResponse(BaseModel):
    """Response for PDF upload endpoint."""
    form_id: str = Field(..., description="Unique form identifier")
    total_fields: int = Field(..., description="Total number of fields")
    required_fields: int = Field(..., description="Number of required fields")
    field_types: List[str] = Field(..., description="Unique field types in form")
    message: str = Field(..., description="Success message")


class StartConversationResponse(BaseModel):
    """Response for starting a conversation session."""
    session_id: str = Field(..., description="Unique session identifier")
    first_question: str = Field(..., description="First question to ask user")
    field_context: Dict[str, Any] = Field(..., description="Context about current field")
    progress: str = Field(..., description="Progress indicator (e.g., '1/15')")


class UserMessageRequest(BaseModel):
    """Request for user message in conversation."""
    message: str = Field(..., description="User's response message", min_length=1)


class ConversationResponse(BaseModel):
    """Response for user message in conversation."""
    confirmation: Optional[str] = Field(None, description="Confirmation of understood data")
    next_question: Optional[str] = Field(None, description="Next question for user")
    field_context: Optional[Dict[str, Any]] = Field(None, description="Context about current field")
    progress: str = Field(..., description="Progress indicator")
    completed: bool = Field(..., description="Whether conversation is completed")
    message: Optional[str] = Field(None, description="Additional message for user")


class SessionStatusResponse(BaseModel):
    """Response for session status check."""
    session_id: str = Field(..., description="Session identifier")
    progress: str = Field(..., description="Progress indicator")
    completed_fields: List[str] = Field(..., description="List of completed field names")
    remaining_fields: List[str] = Field(..., description="List of remaining field names")
    completed: bool = Field(..., description="Whether form is completed")
    total_fields: int = Field(..., description="Total number of fields")


class ErrorResponse(BaseModel):
    """Standard error response."""
    error: str = Field(..., description="Error type")
    message: str = Field(..., description="Error message")
    details: Optional[Dict[str, Any]] = Field(None, description="Additional error details")


class ConversationHistory(BaseModel):
    """Model for conversation message."""
    role: str = Field(..., description="Message role (user/assistant)")
    content: str = Field(..., description="Message content")
    timestamp: str = Field(..., description="Message timestamp")


class SessionData(BaseModel):
    """Complete session data model."""
    session_id: str
    form_id: str
    pdf_path: str
    fields: List[FormField]
    current_field_index: int
    collected_data: Dict[str, Any]
    conversation_history: List[ConversationHistory]
    created_at: datetime
    last_activity: datetime
    completed: bool
