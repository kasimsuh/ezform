# PDF Voice Form Filler 🎤

A voice-enabled application that helps users fill out PDF forms using natural language conversation with an AI assistant. No typing or reading required!

## Features

- 🎤 **Voice Input**: Speak your answers instead of typing
- 🔊 **Voice Output**: AI responses are read aloud
- 🤖 **AI-Powered**: Uses Google Gemini AI for natural conversation
- 📄 **PDF Form Filling**: Automatically extracts and fills PDF form fields
- ♿ **Accessible**: Designed for users who prefer voice interaction

## Tech Stack

### Backend
- **FastAPI** (Python) - High-performance web framework
- **Google Gemini API** - AI conversation engine
- **PyPDF2** - PDF processing and form field extraction

### Frontend
- **React** with **TypeScript** - Modern UI framework
- **Web Speech API** - Browser-native speech recognition and synthesis
- **Vite** - Fast build tool

## Setup Instructions

### Backend Setup

1. Navigate to the backend directory:
```bash
cd backend
```

2. Create a virtual environment (recommended):
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Create a `.env` file:
```bash
cp .env.example .env
```

5. Add your Gemini API key to `.env`:
```
GEMINI_API_KEY=your_api_key_here
```

6. Run the server:
```bash
python main.py
# Or with uvicorn directly:
uvicorn main:app --reload --port 3001
```

The backend will be available at `http://localhost:3001`

### Frontend Setup

1. Navigate to the frontend directory:
```bash
cd frontend
```

2. Install dependencies:
```bash
npm install
```

3. Start the development server:
```bash
npm run dev
```

The frontend will be available at `http://localhost:5173`

## Usage

1. **Upload a PDF**: Click "Choose PDF File" and select a PDF form
2. **Start Voice Input**: Click the microphone button to start speaking
3. **Answer Questions**: The AI will ask you questions about each form field
4. **Review Progress**: See which fields have been filled
5. **Download**: Once complete, download your filled PDF

## API Endpoints

- `POST /api/upload-pdf` - Upload and process a PDF
- `POST /api/chat` - Send a message to the AI assistant
- `POST /api/update-field` - Manually update a form field
- `POST /api/fill-pdf` - Generate and download filled PDF
- `GET /api/session/{sessionId}` - Get session status

## Browser Compatibility

- **Speech Recognition**: Works best in Chrome/Edge (uses WebKit Speech API)
- **Speech Synthesis**: Supported in all modern browsers
- **PDF Upload**: Supported in all modern browsers

## Notes

- The app works without a Gemini API key but with limited AI capabilities (mock responses)
- For production, consider using a database instead of in-memory session storage
- PDF form field extraction works best with PDFs that have proper form fields (AcroForm)

## License

MIT
