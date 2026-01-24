# Form Filling Assistant - Backend API

An accessible backend API that helps elderly and physically impaired users fill out PDF forms through conversational AI powered by Google Gemini.

## Features

- **PDF Form Parsing**: Automatically extracts fillable fields from PDF documents
- **Conversational AI**: Uses Google Gemini to create natural, easy-to-understand questions
- **Session Management**: Tracks conversation progress and form data
- **PDF Generation**: Fills and generates completed PDF forms
- **RESTful API**: Clean, well-documented API endpoints
- **Error Handling**: Comprehensive error handling and validation
- **Accessibility-First**: Designed for users with limited technical knowledge

## Architecture

```
backend/
├── app/
│   ├── core/              # Core configuration and utilities
│   │   ├── config.py      # Settings and environment variables
│   │   ├── exceptions.py  # Custom exception classes
│   │   └── session.py     # Session management
│   ├── models/            # Pydantic models
│   │   └── schemas.py     # Request/response schemas
│   ├── services/          # Business logic
│   │   ├── pdf_parser.py         # PDF field extraction
│   │   ├── pdf_filler.py         # PDF form filling
│   │   ├── gemini_service.py     # Gemini API integration
│   │   └── conversation_manager.py # Conversation orchestration
│   ├── routers/           # API routes
│   │   └── forms.py       # Form-related endpoints
│   └── main.py            # FastAPI application
├── uploads/               # Uploaded PDF storage
├── requirements.txt       # Python dependencies
└── .env                   # Environment variables (create from .env.example)
```

## Setup

### Prerequisites

- Python 3.9+
- Google Gemini API key ([Get one here](https://ai.google.dev/))

### Installation

1. **Navigate to backend directory**:
   ```bash
   cd backend
   ```

2. **Create virtual environment**:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**:
   ```bash
   cp .env.example .env
   ```

   Edit `.env` and add your Gemini API key:
   ```env
   GEMINI_API_KEY=your_actual_api_key_here
   ```

5. **Run the server**:
   ```bash
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

6. **Access the API**:
   - API: http://localhost:8000
   - Interactive docs: http://localhost:8000/docs
   - Alternative docs: http://localhost:8000/redoc

## API Endpoints

### 1. Upload PDF Form
**POST** `/api/forms/upload`

Upload a PDF form to be processed.

**Request**: Multipart form data with PDF file

**Response**:
```json
{
  "form_id": "550e8400-e29b-41d4-a716-446655440000",
  "total_fields": 15,
  "required_fields": 8,
  "field_types": ["text", "checkbox", "dropdown"],
  "message": "PDF uploaded successfully. Found 15 fields."
}
```

### 2. Start Conversation
**POST** `/api/forms/{form_id}/start-conversation`

Initialize a conversation session for a form.

**Response**:
```json
{
  "session_id": "660e8400-e29b-41d4-a716-446655440001",
  "first_question": "Hi! I'm here to help you fill out this form. What is your full legal name?",
  "field_context": {
    "current_field": "full_name",
    "field_label": "Full Name",
    "field_type": "text",
    "required": true
  },
  "progress": "1/15"
}
```

### 3. Send Message
**POST** `/api/forms/conversation/{session_id}/message`

Send user's response and get next question.

**Request**:
```json
{
  "message": "My name is John Smith"
}
```

**Response**:
```json
{
  "confirmation": "Got it! I've recorded your name as John Smith.",
  "next_question": "What is your date of birth?",
  "field_context": {
    "current_field": "date_of_birth",
    "field_label": "Date of Birth",
    "field_type": "date",
    "required": true
  },
  "progress": "2/15",
  "completed": false
}
```

### 4. Get Session Status
**GET** `/api/forms/conversation/{session_id}/status`

Check conversation progress.

**Response**:
```json
{
  "session_id": "660e8400-e29b-41d4-a716-446655440001",
  "progress": "12/15",
  "completed_fields": ["full_name", "dob", "address"],
  "remaining_fields": ["signature", "date", "consent"],
  "completed": false,
  "total_fields": 15
}
```

### 5. Download Filled PDF
**GET** `/api/forms/conversation/{session_id}/download`

Download the completed PDF form.

**Response**: PDF file download

### 6. Delete Session
**DELETE** `/api/forms/conversation/{session_id}`

Clean up a session and its resources.

## How It Works

1. **User uploads a PDF form** → Backend parses all fillable fields
2. **Conversation starts** → Gemini generates friendly questions for each field
3. **User responds naturally** → Gemini extracts structured data from responses
4. **Data is validated** → System confirms understanding with user
5. **Process repeats** → Until all required fields are filled
6. **PDF is generated** → Filled form is available for download

## Configuration

All configuration is in `.env` file:

```env
# Gemini API
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-1.5-flash  # Fast and cost-effective
GEMINI_TEMPERATURE=0.7          # Creativity level (0-1)

# File handling
UPLOAD_DIR=./uploads
MAX_FILE_SIZE=10485760  # 10MB

# Session
SESSION_TIMEOUT=1800    # 30 minutes

# CORS
CORS_ORIGINS=["http://localhost:3000", "http://localhost:5173"]
```

## Development

### Run in development mode:
```bash
uvicorn app.main:app --reload
```

### View logs:
The application logs to console with timestamp, level, and message.

### Testing API:
Use the interactive docs at http://localhost:8000/docs to test all endpoints.

## Error Handling

The API returns standardized error responses:

```json
{
  "error": "ErrorType",
  "message": "Human-readable error message",
  "details": {}  // Optional additional context
}
```

Common error codes:
- **400**: Bad request (invalid file, validation error)
- **404**: Not found (session or form not found)
- **422**: Validation error (invalid request data)
- **500**: Internal server error
- **503**: Service unavailable (Gemini API issues)

## Security Considerations

- File uploads are validated (type and size)
- Sessions expire after 30 minutes of inactivity
- CORS is configured for specific origins
- Uploaded files are stored securely
- No sensitive data is logged

## Production Deployment

For production:

1. **Use Redis for session storage** (replace in-memory storage)
2. **Set up proper file storage** (S3, Google Cloud Storage)
3. **Configure environment variables** properly
4. **Use a production ASGI server** (Gunicorn + Uvicorn workers)
5. **Set up monitoring and logging**
6. **Enable HTTPS**
7. **Implement rate limiting**

Example production command:
```bash
gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```

## Troubleshooting

### "No fillable fields found in PDF"
- Ensure your PDF has actual form fields (not just a scanned image)
- Test with a different PDF

### Gemini API errors
- Check your API key is valid
- Verify you have API quota remaining
- Check network connectivity

### Session not found
- Sessions expire after 30 minutes
- Start a new conversation

## License

MIT

## Contributing

Contributions welcome! Please open an issue or submit a pull request.
