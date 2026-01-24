from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
import logging
from contextlib import asynccontextmanager
import os

from app.core.config import get_settings
from app.core.exceptions import FormFillingException
from app.routers import forms

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    logger.info("Starting Form Filling Assistant API...")

    # Create upload directory if it doesn't exist
    os.makedirs(settings.upload_dir, exist_ok=True)
    logger.info(f"Upload directory: {settings.upload_dir}")

    yield

    # Shutdown
    logger.info("Shutting down Form Filling Assistant API...")


# Initialize FastAPI app
app = FastAPI(
    title="Form Filling Assistant API",
    description="An accessible API for helping elderly and physically impaired users fill out PDF forms through conversational AI",
    version="1.0.0",
    lifespan=lifespan,
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(forms.router)


# Error handlers
@app.exception_handler(FormFillingException)
async def form_filling_exception_handler(request: Request, exc: FormFillingException):
    """Handle custom application exceptions."""
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.__class__.__name__, "message": exc.message},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle request validation errors."""
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "ValidationError",
            "message": "Invalid request data",
            "details": exc.errors(),
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle uncaught exceptions."""
    import traceback

    error_details = traceback.format_exc()
    logger.error(f"Uncaught exception: {str(exc)}\n{error_details}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "InternalServerError",
            "message": str(exc),  # Include actual error message for debugging
            "type": exc.__class__.__name__,
        },
    )


# Health check endpoint
@app.get("/", tags=["health"])
async def root():
    """Root endpoint - health check."""
    return {
        "status": "healthy",
        "service": "Form Filling Assistant API",
        "version": "1.0.0",
    }


@app.get("/health", tags=["health"])
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "Form Filling Assistant API"}
