from fastapi import APIRouter, UploadFile, File, HTTPException, status
from fastapi.responses import FileResponse
from typing import Dict, Any
import uuid
import os
import logging
import aiofiles

from app.models.schemas import (
    FormUploadResponse,
    StartConversationResponse,
    UserMessageRequest,
    ConversationResponse,
    SessionStatusResponse,
    ErrorResponse
)
from app.services.pdf_parser import PDFParserService
from app.services.conversation_manager import conversation_manager
from app.services.pdf_filler import pdf_filler
from app.core.session import session_manager
from app.core.config import get_settings
from app.core.exceptions import (
    PDFParsingException,
    PDFFillingException,
    SessionNotFoundException,
    FormNotFoundException,
    InvalidFileException,
    ConversationException
)

logger = logging.getLogger(__name__)
settings = get_settings()

router = APIRouter(prefix="/api/forms", tags=["forms"])

# Initialize services
pdf_parser = PDFParserService()


@router.post(
    "/upload",
    response_model=FormUploadResponse,
    responses={400: {"model": ErrorResponse}},
    summary="Upload PDF form",
    description="Upload a PDF form for processing. Returns form metadata and unique form ID."
)
async def upload_pdf(file: UploadFile = File(...)) -> FormUploadResponse:
    """Upload and analyze a PDF form."""
    try:
        # Validate file extension
        if not file.filename.endswith(".pdf"):
            raise InvalidFileException("Only PDF files are allowed")

        # Validate file size
        contents = await file.read()
        if len(contents) > settings.max_file_size:
            raise InvalidFileException(
                f"File size exceeds maximum allowed size of {settings.max_file_size} bytes"
            )

        # Generate unique form ID and save file
        form_id = str(uuid.uuid4())
        upload_dir = settings.upload_dir
        os.makedirs(upload_dir, exist_ok=True)

        file_path = os.path.join(upload_dir, f"{form_id}.pdf")

        # Save uploaded file
        async with aiofiles.open(file_path, 'wb') as f:
            await f.write(contents)

        logger.info(f"Uploaded PDF saved: {file_path}")

        # Parse PDF to extract fields
        fields = pdf_parser.parse_pdf(file_path)

        if not fields:
            raise PDFParsingException("No fillable fields found in PDF")

        # Get field summary
        summary = pdf_parser.get_field_summary(fields)

        logger.info(f"Form {form_id} uploaded successfully with {len(fields)} fields")

        return FormUploadResponse(
            form_id=form_id,
            total_fields=summary["total_fields"],
            required_fields=summary["required_fields"],
            field_types=summary["field_types"],
            message=f"PDF uploaded successfully. Found {summary['total_fields']} fields."
        )

    except InvalidFileException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except PDFParsingException as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except Exception as e:
        logger.error(f"Error uploading PDF: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to upload PDF: {str(e)}"
        )


@router.post(
    "/{form_id}/start-conversation",
    response_model=StartConversationResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Start conversation session",
    description="Initialize a new conversation session for filling out the form."
)
async def start_conversation(form_id: str) -> StartConversationResponse:
    """Start a new conversation session for a form."""
    try:
        # Check if form exists
        file_path = os.path.join(settings.upload_dir, f"{form_id}.pdf")
        if not os.path.exists(file_path):
            raise FormNotFoundException(form_id)

        # Parse PDF fields
        fields = pdf_parser.parse_pdf(file_path)

        if not fields:
            raise PDFParsingException("No fillable fields found in form")

        # Create session
        session_id = session_manager.create_session(
            form_id=form_id,
            pdf_path=file_path,
            fields=fields
        )

        # Start conversation
        conversation_data = conversation_manager.start_conversation(session_id)

        logger.info(f"Started conversation session: {session_id} for form: {form_id}")

        return StartConversationResponse(**conversation_data)

    except FormNotFoundException as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except PDFParsingException as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except Exception as e:
        logger.error(f"Error starting conversation: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to start conversation: {str(e)}"
        )


@router.post(
    "/conversation/{session_id}/message",
    response_model=ConversationResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Send user message",
    description="Send a user message and get the next question or completion confirmation."
)
async def send_message(
    session_id: str,
    request: UserMessageRequest
) -> ConversationResponse:
    """Process user message and return response."""
    try:
        # Process the message (using async version for better concurrency)
        response_data = await conversation_manager.process_user_message_async(
            session_id,
            request.message
        )

        logger.info(f"Processed message for session: {session_id}")

        return ConversationResponse(**response_data)

    except SessionNotFoundException as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except ConversationException as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except Exception as e:
        logger.error(f"Error processing message: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process message: {str(e)}"
        )


@router.get(
    "/conversation/{session_id}/status",
    response_model=SessionStatusResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Get session status",
    description="Get the current status and progress of a conversation session."
)
async def get_session_status(session_id: str) -> SessionStatusResponse:
    """Get status of a conversation session."""
    try:
        status_data = conversation_manager.get_session_status(session_id)

        return SessionStatusResponse(**status_data)

    except SessionNotFoundException as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except Exception as e:
        logger.error(f"Error getting session status: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get session status: {str(e)}"
        )


@router.get(
    "/conversation/{session_id}/download",
    response_class=FileResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Download filled PDF",
    description="Download the completed and filled PDF form."
)
async def download_filled_pdf(session_id: str) -> FileResponse:
    """Download filled PDF for a completed session."""
    try:
        # Get session data
        session = session_manager.get_session(session_id)

        if not session["completed"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Form is not yet completed. Please finish the conversation first."
            )

        # Get original PDF path and collected data
        original_pdf = session["pdf_path"]
        form_data = session["collected_data"]
        expected_fields = [field.name for field in session["fields"]]

        # Log validation info
        collected_fields = set(form_data.keys())
        expected_field_set = set(expected_fields)
        missing_fields = expected_field_set - collected_fields

        if missing_fields:
            logger.warning(
                f"Session {session_id}: Expected fields not collected: {missing_fields}"
            )

        logger.info(
            f"Session {session_id}: Collected {len(collected_fields)}/{len(expected_fields)} fields"
        )
        logger.info(f"Collected data: {form_data}")

        # Generate output file path
        output_dir = os.path.join(settings.upload_dir, "filled")
        os.makedirs(output_dir, exist_ok=True)

        output_path = os.path.join(output_dir, f"{session_id}_filled.pdf")
        flattened_path = os.path.join(output_dir, f"{session_id}_flattened.pdf")

        # Fill the PDF
        filled_pdf_path = pdf_filler.fill_pdf(
            original_pdf,
            output_path,
            form_data
        )

        # Flatten the PDF so values are visible in all PDF viewers
        final_pdf_path = pdf_filler.flatten_pdf(filled_pdf_path, flattened_path)

        logger.info(f"Generated filled PDF for session: {session_id}")

        # Return the flattened file
        return FileResponse(
            final_pdf_path,
            media_type="application/pdf",
            filename=f"filled_form_{session['form_id']}.pdf"
        )

    except SessionNotFoundException as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except PDFFillingException as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error downloading PDF: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to download PDF: {str(e)}"
        )


@router.delete(
    "/conversation/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete session",
    description="Delete a conversation session and clean up resources."
)
async def delete_session(session_id: str):
    """Delete a conversation session."""
    try:
        # Clean up pre-generated questions
        conversation_manager.cleanup_session(session_id)
        session_manager.delete_session(session_id)
        logger.info(f"Deleted session: {session_id}")
        return {"message": "Session deleted successfully"}

    except Exception as e:
        logger.error(f"Error deleting session: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete session: {str(e)}"
        )
