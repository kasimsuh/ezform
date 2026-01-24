from fastapi import HTTPException, status


class FormFillingException(Exception):
    """Base exception for form filling application."""

    def __init__(self, message: str, status_code: int = 500):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class PDFParsingException(FormFillingException):
    """Exception raised when PDF parsing fails."""

    def __init__(self, message: str = "Failed to parse PDF file"):
        super().__init__(message, status_code=status.HTTP_400_BAD_REQUEST)


class PDFFillingException(FormFillingException):
    """Exception raised when PDF filling fails."""

    def __init__(self, message: str = "Failed to fill PDF form"):
        super().__init__(message, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)


class SessionNotFoundException(FormFillingException):
    """Exception raised when session is not found."""

    def __init__(self, session_id: str):
        super().__init__(
            f"Session {session_id} not found or expired",
            status_code=status.HTTP_404_NOT_FOUND
        )


class FormNotFoundException(FormFillingException):
    """Exception raised when form is not found."""

    def __init__(self, form_id: str):
        super().__init__(
            f"Form {form_id} not found",
            status_code=status.HTTP_404_NOT_FOUND
        )


class GeminiAPIException(FormFillingException):
    """Exception raised when Gemini API fails."""

    def __init__(self, message: str = "Gemini API request failed"):
        super().__init__(message, status_code=status.HTTP_503_SERVICE_UNAVAILABLE)


class InvalidFileException(FormFillingException):
    """Exception raised when uploaded file is invalid."""

    def __init__(self, message: str = "Invalid file format or size"):
        super().__init__(message, status_code=status.HTTP_400_BAD_REQUEST)


class ConversationException(FormFillingException):
    """Exception raised during conversation processing."""

    def __init__(self, message: str = "Failed to process conversation"):
        super().__init__(message, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
