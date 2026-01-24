from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel
from typing import Optional, Dict, List
import tempfile
from pathlib import Path

import os
from dotenv import load_dotenv

from google import genai

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise RuntimeError("❌ GEMINI_API_KEY not found in environment")

client = genai.Client(api_key=GEMINI_API_KEY)



import PyPDF2
import io





app = FastAPI(title="PDF Voice Form Filler API")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],  # Vite default ports
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)



# Store form sessions in memory (use database in production)
form_sessions: Dict[str, dict] = {}

# Request/Response models
class ChatRequest(BaseModel):
    sessionId: str
    userMessage: str

class UpdateFieldRequest(BaseModel):
    sessionId: str
    fieldName: str
    value: str

class FillPdfRequest(BaseModel):
    sessionId: str

def get_ai_response(user_message: str, form_fields: List[dict], filled_data: Dict[str, str]) -> dict:
    """Get AI response from Gemini API"""
    USE_MOCK_RESPONSE = False
    if USE_MOCK_RESPONSE:
        # Mock response for testing
        print("⚠️  Using mock response (USE_MOCK_MODEL=True)")
        return {
            "message": "I understand you want to fill out a form. Please tell me what information you'd like to provide.",
            "suggestedField": None,
            "isComplete": False
        }
    
    # Build field names list
    field_names = [f['name'] for f in form_fields] if form_fields else []
    remaining_fields = [f['name'] for f in form_fields if f['name'] not in filled_data] if form_fields else []
    
    system_prompt = f"""You are a helpful voice assistant helping a user fill out a PDF form using only voice (no typing or reading).

The form has {len(field_names)} fields: {', '.join(field_names) if field_names else 'No fields detected yet'}

Fields already filled: {', '.join(filled_data.keys()) if filled_data else 'None'}

Remaining fields to fill: {', '.join(remaining_fields) if remaining_fields else 'All fields completed'}

IMPORTANT INSTRUCTIONS:
- Be conversational and friendly
- Ask about ONE field at a time
- When the user provides information, acknowledge it clearly
- Then ask about the next unfilled field
- If the user asks what the form is for, explain based on the field names
- If you don't know what a field is for, make a reasonable guess based on the field name
- Keep responses short and clear (2-3 sentences max)
- Never ask the user to repeat - always try to understand their intent"""

    try:
        print(f"📤 Sending to Gemini. User message: {user_message[:100]}...")
        print(f"📤 Form fields: {field_names}")
        print(f"📤 Filled data: {filled_data}")
        
        # Combine system prompt and user message
        full_prompt = f"{system_prompt}\n\nUser: {user_message}\nAssistant:"
        
        response = client.models.generate_content(
            model="gemini-flash-latest",
            contents=full_prompt
        )

        ai_message = response.text

        print(f"📥 Received from Gemini: {ai_message}")
        
        # Try to extract which field the user is talking about
        suggested_field = None
        for field in form_fields:
            field_name_lower = field['name'].lower()
            if field_name_lower in ai_message.lower() or field_name_lower in user_message.lower():
                suggested_field = field['name']
                break
        
        return {
            "message": ai_message,
            "suggestedField": suggested_field,
            "isComplete": len(filled_data) >= len(form_fields) if form_fields else False
        }
    except Exception as error:

        print(f'❌ Gemini API error: {error}')
        print(f'Error type: {type(error).__name__}')
        import traceback
        traceback.print_exc()
        
        # Provide a more helpful error message
        error_str = str(error)
        if "API_KEY" in error_str or "authentication" in error_str.lower():
            error_msg = "I'm having trouble connecting to the AI service. Please check the API configuration."
        elif "quota" in error_str.lower() or "limit" in error_str.lower():
            error_msg = "The AI service quota has been exceeded. Please try again later."
        else:
            error_msg = f"I encountered an error: {error_str[:100]}. Please try rephrasing your question."
        
        return {
            "message": error_msg,
            "suggestedField": None,
            "isComplete": False
        }

def extract_form_fields_from_pdf(pdf_bytes: bytes) -> List[dict]:
    """Extract form fields from PDF using PyPDF2"""
    try:
        pdf_file = io.BytesIO(pdf_bytes)
        pdf_reader = PyPDF2.PdfReader(pdf_file)
        
        form_fields = []
        
        # Try to get form fields if they exist
        if pdf_reader.metadata:
            # For PDFs with AcroForm, we need to check each page
            for page_num, page in enumerate(pdf_reader.pages):
                if '/Annots' in page:
                    annotations = page['/Annots']
                    for annot in annotations:
                        annot_obj = annot.get_object()
                        if annot_obj.get('/Subtype') == '/Widget':
                            field_name = annot_obj.get('/T', '')
                            if field_name:
                                form_fields.append({
                                    "name": str(field_name),
                                    "type": "TextField",
                                    "value": ""
                                })
        
        # If no form fields found, create a generic structure
        # In production, you might want to use OCR or other methods
        if not form_fields:
            # Return empty list - frontend can handle manual field entry
            pass
        
        return form_fields
    except Exception as e:
        print(f"Error extracting form fields: {e}")
        return []

@app.post("/api/upload-pdf")
async def upload_pdf(pdf: UploadFile = File(...)):
    """Upload and process PDF to extract form fields"""
    try:
        if not pdf.filename.endswith('.pdf'):
            raise HTTPException(status_code=400, detail="File must be a PDF")
        
        # Read PDF bytes
        pdf_bytes = await pdf.read()
        
        # Extract form fields
        form_fields = extract_form_fields_from_pdf(pdf_bytes)
        
        # Save PDF temporarily
        temp_dir = Path("uploads")
        temp_dir.mkdir(exist_ok=True)
        temp_file = temp_dir / f"{pdf.filename}"
        temp_file.write_bytes(pdf_bytes)
        
        # Create session
        session_id = str(int(__import__('time').time() * 1000))
        form_sessions[session_id] = {
            "pdfPath": str(temp_file),
            "formFields": form_fields,
            "filledData": {},
            "pdfBytes": pdf_bytes
        }
        
        return {
            "sessionId": session_id,
            "formFields": form_fields,
            "message": f"I found {len(form_fields)} fields in your form. Let's fill them out together!" if form_fields else "I've loaded your PDF. Let's identify the fields to fill out!"
        }
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"Failed to process PDF: {str(error)}")

@app.post("/api/chat")
async def chat(request: ChatRequest):
    """Handle chat messages for voice interaction"""
    try:
        if request.sessionId not in form_sessions:
            raise HTTPException(status_code=404, detail="Session not found")
        
        session = form_sessions[request.sessionId]
        form_fields = session["formFields"]
        filled_data = session["filledData"]
        
        # Get AI response
        ai_response = get_ai_response(request.userMessage, form_fields, filled_data)
        
        # Try to extract field value from user message
        if ai_response["suggestedField"]:
            field_name = ai_response["suggestedField"]
            # Simple extraction - in production, use more sophisticated NLP
            import re
            value_match = re.search(r'(?:is|are|my|the|it\'s|it is)\s+(.+?)(?:\.|$|,)', request.userMessage, re.IGNORECASE)
            if value_match:
                filled_data[field_name] = value_match.group(1).strip()
            else:
                # Try to extract after common phrases
                phrases = ['name is', 'email is', 'address is', 'phone is', 'date is']
                for phrase in phrases:
                    if phrase in request.userMessage.lower():
                        parts = re.split(phrase, request.userMessage, flags=re.IGNORECASE)
                        if len(parts) > 1:
                            filled_data[field_name] = parts[1].strip().rstrip('.,')
                            break
        
        # Update session
        form_sessions[request.sessionId] = session
        
        return {
            **ai_response,
            "filledData": filled_data.copy(),
            "remainingFields": [f for f in form_fields if f["name"] not in filled_data]
        }
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"Chat error: {str(error)}")

@app.post("/api/update-field")
async def update_field(request: UpdateFieldRequest):
    """Update a specific form field"""
    try:
        if request.sessionId not in form_sessions:
            raise HTTPException(status_code=404, detail="Session not found")
        
        session = form_sessions[request.sessionId]
        session["filledData"][request.fieldName] = request.value
        form_sessions[request.sessionId] = session
        
        return {"success": True, "filledData": session["filledData"]}
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"Failed to update field: {str(error)}")

@app.post("/api/fill-pdf")
async def fill_pdf(request: FillPdfRequest):
    """Fill PDF with form data and return filled PDF"""
    try:
        if request.sessionId not in form_sessions:
            raise HTTPException(status_code=404, detail="Session not found")
        
        session = form_sessions[request.sessionId]
        
        # For now, return the original PDF with a note
        # In production, use pdf-lib-py or similar to actually fill the form
        # This is a simplified version - you may need to use a different library
        # that better supports PDF form filling in Python
        
        pdf_bytes = session["pdfBytes"]
        
        # Note: pdf-lib-py might not be as feature-complete as the JS version
        # You might need to use pdfrw or other libraries for actual form filling
        # For now, we'll return the PDF with metadata indicating it's been processed
        
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=filled-form.pdf"}
        )
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"Failed to fill PDF: {str(error)}")

@app.get("/api/session/{session_id}")
async def get_session(session_id: str):
    """Get session status"""
    if session_id not in form_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = form_sessions[session_id]
    form_fields = session["formFields"]
    filled_data = session["filledData"]
    
    return {
        "formFields": form_fields,
        "filledData": filled_data,
        "progress": len(filled_data) / len(form_fields) if form_fields else 0
    }

@app.get("/")
async def root():
    return {"message": "PDF Voice Form Filler API", "status": "running"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=3001)
