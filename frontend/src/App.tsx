import { useState, useRef, useEffect } from "react";
import { Loader2 } from "lucide-react";

import "./App.css";
import logo from "./assets/EZ Form.png";

const API_BASE_URL = "http://localhost:8000";

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

function App() {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [completedFields, setCompletedFields] = useState<string[]>([]);
  const [progress, setProgress] = useState({ completed: 0, total: 0 });
  const [isCompleted, setIsCompleted] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [uploadStatus, setUploadStatus] = useState<string>("");
  const [loading, setLoading] = useState(false);

  const resetToUpload = () => {
    setSessionId(null);
    setCompletedFields([]);
    setProgress({ completed: 0, total: 0 });
    setIsCompleted(false);
    setMessages([]);
    setUploadStatus("");
  };

  const recognitionRef = useRef<SpeechRecognition | null>(null);
  const synthRef = useRef<SpeechSynthesis | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const isListeningRef = useRef(false);
  const isManuallyStoppedRef = useRef(false);
  const sessionIdRef = useRef<string | null>(null);

  // Update sessionId ref whenever sessionId changes
  useEffect(() => {
    sessionIdRef.current = sessionId;
  }, [sessionId]);

  const refreshSessionStatus = async (currentSessionId: string) => {
    try {
      const response = await fetch(
        `${API_BASE_URL}/api/forms/conversation/${currentSessionId}/status`,
      );
      if (!response.ok) return;
      const data = await response.json();
      if (Array.isArray(data.completed_fields)) {
        setCompletedFields(data.completed_fields);
      }
      if (typeof data.total_fields === "number") {
        setProgress({
          completed: data.completed_fields?.length || 0,
          total: data.total_fields,
        });
      }
      if (typeof data.completed === "boolean") {
        setIsCompleted(data.completed);
      }
    } catch (error) {
      console.error("Status refresh error:", error);
    }
  };

  const startConversation = async (newFormId: string) => {
    const response = await fetch(
      `${API_BASE_URL}/api/forms/${newFormId}/start-conversation`,
      {
        method: "POST",
      },
    );

    if (!response.ok) {
      throw new Error("Failed to start conversation");
    }

    const data = await response.json();
    setSessionId(data.session_id);
    setMessages([{ role: "assistant", content: data.first_question }]);
    speakMessage(data.first_question);
    await refreshSessionStatus(data.session_id);
  };

  const handleUserMessage = async (message: string) => {
    const currentSessionId = sessionIdRef.current;
    if (!currentSessionId || !message.trim()) {
      console.log(
        "⚠️ Cannot process message - no sessionId or empty message. sessionId:",
        currentSessionId,
      );
      return;
    }

    console.log("📨 Processing user message:", message);

    // Add user message to chat
    const userMessage: ChatMessage = { role: "user", content: message };
    setMessages((prev) => [...prev, userMessage]);

    try {
      const response = await fetch(
        `${API_BASE_URL}/api/forms/conversation/${currentSessionId}/message`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ message }),
        },
      );

      if (!response.ok) {
        throw new Error("Chat request failed");
      }

      const data = await response.json();
      if (typeof data.completed === "boolean") {
        setIsCompleted(data.completed);
      }

      const assistantParts = [
        data.confirmation,
        data.next_question,
        data.message,
      ].filter(Boolean);
      const assistantText =
        assistantParts.length > 0
          ? assistantParts.join(" ")
          : "Thanks! Let's continue.";

      // Add assistant message
      const assistantMessage: ChatMessage = {
        role: "assistant",
        content: assistantText,
      };
      setMessages((prev) => [...prev, assistantMessage]);

      // Speak the response
      speakMessage(assistantText);

      await refreshSessionStatus(currentSessionId);

      // If form is complete, offer to download
      if (data.completed) {
        setTimeout(() => {
          speakMessage(
            "Great! Your form is complete. Would you like me to download the filled form for you?",
          );
        }, 2000);
      }
    } catch (error) {
      console.error("Chat error:", error);
      const errorMessage: ChatMessage = {
        role: "assistant",
        content: "I'm sorry, I encountered an error. Please try again.",
      };
      setMessages((prev) => [...prev, errorMessage]);
      speakMessage("I'm sorry, I encountered an error. Please try again.");
    }
  };

  // Initialize speech recognition
  useEffect(() => {
    console.log(
      "🔵 useEffect running - checking for speech recognition support...",
    );
    console.log(
      "webkitSpeechRecognition in window:",
      "webkitSpeechRecognition" in window,
    );
    console.log("SpeechRecognition in window:", "SpeechRecognition" in window);

    if ("webkitSpeechRecognition" in window || "SpeechRecognition" in window) {
      console.log("✅ Speech recognition is supported!");
      const SpeechRecognitionCtor =
        window.SpeechRecognition ?? window.webkitSpeechRecognition;
      if (!SpeechRecognitionCtor) {
        console.error("❌ Speech recognition constructor not available");
        return;
      }
      console.log("Creating new SpeechRecognition instance...");
      const recognition = new SpeechRecognitionCtor();
      recognitionRef.current = recognition;
      console.log(
        "✅ SpeechRecognition instance created:",
        recognitionRef.current,
      );

      recognition.continuous = true; // Keep listening
      recognition.interimResults = true; // Show interim results
      recognition.lang = "en-US";
      console.log("✅ Speech recognition configured");

      recognition.onstart = () => {
        console.log(
          "✅ Speech recognition started successfully - ONSTART event fired",
        );
        if (!isManuallyStoppedRef.current) {
          setIsListening(true);
          isListeningRef.current = true;
          console.log("✅ Listening state updated to true");
        } else {
          console.log("⚠️ Not updating state - manually stopped flag is set");
        }
      };

      recognition.onresult = (event: SpeechRecognitionEvent) => {
        console.log(
          "🎤 Speech recognition result received. Results count:",
          event.results.length,
        );

        // Get the current result index
        const currentIndex = event.resultIndex;
        const currentResult = event.results[currentIndex];
        const transcript = currentResult[0].transcript;
        const confidence = currentResult[0].confidence;
        const isFinal = currentResult.isFinal;

        console.log("📝 Current result:", {
          transcript,
          isFinal,
          confidence,
          index: currentIndex,
        });

        // Process final results immediately
        if (isFinal && transcript.trim()) {
          console.log("✅ Processing FINAL transcript:", transcript.trim());
          handleUserMessage(transcript.trim());
        } else if (!isFinal) {
          // Log interim results for debugging
          console.log("⏳ Interim result:", transcript);
        }
      };

      // Track if we've had a network error to prevent restart loops
      let hasNetworkError = false;

      recognition.onerror = (event: SpeechRecognitionErrorEvent) => {
        console.error(
          "❌ Speech recognition error:",
          event.error,
          "Full event:",
          event,
        );

        // Don't stop on all errors - some are recoverable
        if (event.error === "no-speech") {
          // No speech detected, but keep listening
          console.log("⚠️ No speech detected, continuing to listen...");
          return;
        }
        if (event.error === "aborted") {
          // Was manually stopped, don't restart
          if (!isManuallyStoppedRef.current) {
            console.log("⚠️ Recognition aborted unexpectedly");
          }
          setIsListening(false);
          isListeningRef.current = false;
        } else if (event.error === "not-allowed") {
          console.error("❌ Microphone access denied");
          setIsListening(false);
          isListeningRef.current = false;
          hasNetworkError = false; // Reset flag
          alert(
            "Microphone access denied. Please:\n1. Click the lock icon in your browser address bar\n2. Allow microphone access\n3. Refresh the page and try again",
          );
        } else if (event.error === "network") {
          console.error(
            "❌ Network error in speech recognition - check your internet connection",
          );
          hasNetworkError = true; // Set flag to prevent restart loop
          setIsListening(false);
          isListeningRef.current = false;
          alert(
            "Network error: Speech recognition requires an active internet connection. Please check your connection and try again.",
          );
        } else if (event.error === "audio-capture") {
          console.error("❌ No microphone found");
          setIsListening(false);
          isListeningRef.current = false;
          hasNetworkError = false; // Reset flag
          alert(
            "No microphone found. Please connect a microphone and try again.",
          );
        } else if (event.error === "service-not-allowed") {
          console.error("❌ Speech recognition service not allowed");
          setIsListening(false);
          isListeningRef.current = false;
          hasNetworkError = false; // Reset flag
          alert(
            "Speech recognition service is not available. Please use Chrome or Edge browser.",
          );
        } else {
          console.error(
            "❌ Other recognition error:",
            event.error,
            "Full error:",
            event,
          );
          // Don't stop on unknown errors, just log them
        }
      };

      recognition.onend = () => {
        console.log(
          "🛑 Speech recognition ended. isListeningRef:",
          isListeningRef.current,
          "isManuallyStopped:",
          isManuallyStoppedRef.current,
          "hasNetworkError:",
          hasNetworkError,
        );

        // Don't restart if we had a network error
        if (hasNetworkError) {
          console.log("❌ Not restarting due to network error");
          setIsListening(false);
          isListeningRef.current = false;
          hasNetworkError = false; // Reset for next attempt
          return;
        }

        // Only restart if we're still supposed to be listening and it wasn't manually stopped
        if (isListeningRef.current && !isManuallyStoppedRef.current) {
          // Restart recognition if it ended unexpectedly
          // Use a longer delay to ensure the previous session is fully closed
          console.log("🔄 Will attempt to restart in 500ms...");
          setTimeout(() => {
            if (
              isListeningRef.current &&
              !isManuallyStoppedRef.current &&
              !hasNetworkError &&
              recognitionRef.current
            ) {
              try {
                console.log("🔄 Attempting to restart speech recognition...");
                recognitionRef.current.start();
                console.log("✅ Restart command sent");
              } catch (e: unknown) {
                // Recognition might already be starting or stopped
                const errorMsg = e instanceof Error ? e.message : String(e);
                console.log("⚠️ Could not restart recognition:", errorMsg);
                if (
                  errorMsg.includes("already started") ||
                  errorMsg.includes("started")
                ) {
                  // Already running, that's fine - update state
                  console.log("✅ Recognition already running, updating state");
                  setIsListening(true);
                  isListeningRef.current = true;
                  return;
                }
                // If it's a different error, stop listening
                console.error("❌ Failed to restart, stopping");
                setIsListening(false);
                isListeningRef.current = false;
              }
            } else {
              console.log(
                "⚠️ Not restarting - conditions not met. isListeningRef:",
                isListeningRef.current,
                "isManuallyStopped:",
                isManuallyStoppedRef.current,
                "hasNetworkError:",
                hasNetworkError,
              );
            }
          }, 500); // Increased delay
        } else {
          console.log("✅ Not restarting - manually stopped or not listening");
          setIsListening(false);
          isListeningRef.current = false;
        }
      };
    } else {
      console.error("❌ Speech recognition not supported in this browser!");
      console.error("Please use Chrome or Edge browser.");
    }

    synthRef.current = window.speechSynthesis;

    return () => {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.stop();
        } catch (e: unknown) {
          console.log(e);
          // Ignore errors on cleanup
        }
      }
      if (synthRef.current) {
        synthRef.current.cancel();
      }
    };
  }, []); // Empty deps - we use refs for current values

  const handleFileUpload = async (
    event: React.ChangeEvent<HTMLInputElement>,
  ) => {
    const file = event.target.files?.[0];
    if (!file) return;

    setUploadStatus("Uploading PDF...");
    const formData = new FormData();
    formData.append("file", file);

    setLoading(true);

    try {
      const response = await fetch(`${API_BASE_URL}/api/forms/upload`, {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        throw new Error("Failed to upload PDF");
      }

      const data = await response.json();
      if (typeof data.total_fields === "number") {
        setProgress({ completed: 0, total: data.total_fields });
      }
      setCompletedFields([]);
      setIsCompleted(false);
      setMessages([]);
      setUploadStatus(data.message || "PDF uploaded successfully!");

      await startConversation(data.form_id);
    } catch (error) {
      console.error("Upload error:", error);
      setUploadStatus("Failed to upload PDF. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  const speakMessage = (text: string) => {
    if (!synthRef.current) return;

    // Cancel any ongoing speech
    synthRef.current.cancel();

    const utterance = new SpeechSynthesisUtterance(text);
    utterance.rate = 0.9;
    utterance.pitch = 1;
    utterance.volume = 1;

    utterance.onstart = () => setIsSpeaking(true);
    utterance.onend = () => setIsSpeaking(false);
    utterance.onerror = () => setIsSpeaking(false);

    synthRef.current.speak(utterance);
  };

  const startListening = async () => {
    console.log("🔵 startListening function called!");

    if (!recognitionRef.current) {
      console.error("❌ recognitionRef.current is null!");
      alert(
        "Speech recognition is not available in your browser. Please use Chrome or Edge.",
      );
      return;
    }

    console.log("✅ recognitionRef.current exists");

    if (isListening) {
      console.log("⚠️ Already listening");
      return;
    }

    // Check internet connection
    if (!navigator.onLine) {
      alert(
        "No internet connection. Speech recognition requires an active internet connection to work.",
      );
      return;
    }

    console.log("🚀 Starting voice input...");

    // Request microphone permission first
    try {
      console.log("Requesting microphone permission...");
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      // Permission granted, stop the stream (we just needed permission)
      stream.getTracks().forEach((track) => track.stop());
      console.log("✅ Microphone permission granted");
    } catch (permissionError: unknown) {
      console.error("❌ Microphone permission denied:", permissionError);
      alert(
        "Microphone access is required. Please allow microphone access and try again.",
      );
      return;
    }

    try {
      // Reset the manual stop flag
      isManuallyStoppedRef.current = false;
      isListeningRef.current = true;
      // Set state optimistically
      setIsListening(true);

      console.log("Starting speech recognition...");
      recognitionRef.current.start();
      console.log("Speech recognition start() called");
    } catch (error: unknown) {
      console.error("❌ Error starting speech recognition:", error);
      setIsListening(false);
      isListeningRef.current = false;
      const errorMsg = error instanceof Error ? error.message : String(error);
      console.error("Error details:", errorMsg);

      if (
        errorMsg.includes("already started") ||
        errorMsg.includes("started")
      ) {
        // Already running, that's fine
        console.log("Recognition already started, updating state");
        setIsListening(true);
        isListeningRef.current = true;
      } else {
        alert(
          "Could not start voice input: " +
            errorMsg +
            "\n\nPlease check:\n1. Microphone is connected\n2. Browser permissions are granted\n3. You are using Chrome or Edge",
        );
      }
    }
  };

  const stopListening = () => {
    if (recognitionRef.current && isListening) {
      try {
        isManuallyStoppedRef.current = true;
        isListeningRef.current = false;
        recognitionRef.current.stop();
        setIsListening(false);
        console.log("Speech recognition stopped manually");
      } catch (error) {
        console.error("Error stopping speech recognition:", error);
        setIsListening(false);
        isListeningRef.current = false;
      }
    }
  };

  const downloadFilledPdf = async () => {
    if (!sessionId) return;

    try {
      const response = await fetch(
        `${API_BASE_URL}/api/forms/conversation/${sessionId}/download`,
      );

      if (!response.ok) {
        throw new Error("Failed to generate filled PDF");
      }

      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "filled-form.pdf";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.URL.revokeObjectURL(url);

      speakMessage("Your filled form has been downloaded successfully!");
    } catch (error) {
      console.error("Download error:", error);
      speakMessage("Sorry, I couldn't download the form. Please try again.");
    }
  };

  return (
    <div className="app">
      <header className="app-header">
        <img 
          src={logo} 
          alt="EzForm Logo" 
          className="app-logo" 
          onClick={resetToUpload}
          style={{ cursor: "pointer" }}
        />
        <p>
          Fill out PDF forms just by chatting - no typing or reading necessary!
        </p>
      </header>

      <main className="app-main">
        {!sessionId ? (
          <div className="upload-section">
            <div className="upload-card">
              <h2>Upload Your PDF Form</h2>
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf"
                onChange={handleFileUpload}
                style={{ display: "none" }}
              />
              <button
                className="upload-button"
                disabled={loading}
                onClick={() => fileInputRef.current?.click()}
              >
                {loading ? (
                  <Loader2 className="animate-spin" />
                ) : (
                  "📄 Choose PDF File"
                )}
              </button>
              {uploadStatus && <p className="upload-status">{uploadStatus}</p>}
            </div>
          </div>
        ) : (
          <div className="form-section">
            <div className="chat-container">
              <div className="messages">
                {messages.map((msg, idx) => (
                  <div key={idx} className={`message ${msg.role}`}>
                    <div className="message-content">{msg.content}</div>
                  </div>
                ))}
              </div>

              <div className="voice-controls">
                <button
                  className={`voice-button ${isListening ? "listening" : ""}`}
                  onClick={(e) => {
                    console.log("🔵 Button clicked! isListening:", isListening);
                    e.preventDefault();
                    if (isListening) {
                      stopListening();
                    } else {
                      startListening();
                    }
                  }}
                  disabled={isSpeaking}
                >
                  {isListening ? "🛑 Stop Listening" : "🎤 Start Voice Input"}
                </button>
                {isListening && (
                  <div
                    style={{
                      display: "flex",
                      flexDirection: "column",
                      alignItems: "center",
                      gap: "0.5rem",
                    }}
                  >
                    <span className="listening-indicator">
                      🎙️ Listening... Speak now!
                    </span>
                    <small style={{ color: "#666", fontSize: "0.85rem" }}>
                      Check browser console (F12) for debugging info
                    </small>
                  </div>
                )}
                {isSpeaking && (
                  <span className="speaking-indicator">🔊 Speaking...</span>
                )}
              </div>

              <div className="form-progress">
                <h3>Form Progress</h3>
                <div className="progress-bar">
                  <div
                    className="progress-fill"
                    style={{
                      width:
                        progress.total > 0
                          ? `${(progress.completed / progress.total) * 100}%`
                          : "0%",
                    }}
                  />
                </div>
                <p>
                  {progress.completed} of {progress.total} fields filled
                </p>
              </div>

              {completedFields.length > 0 && (
                <div className="filled-fields">
                  <h3>Completed Fields</h3>
                  <ul>
                    {completedFields.map((field) => (
                      <li key={field}>{field}</li>
                    ))}
                  </ul>
                </div>
              )}

              <button
                className="download-button"
                onClick={downloadFilledPdf}
                disabled={!isCompleted}
              >
                📥 Download Filled PDF
              </button>

              <button
                className="reset-button"
                onClick={() => {
                  if (sessionId) {
                    fetch(
                      `${API_BASE_URL}/api/forms/conversation/${sessionId}`,
                      { method: "DELETE" },
                    ).catch(() => {});
                  }
                  setSessionId(null);
                  setCompletedFields([]);
                  setProgress({ completed: 0, total: 0 });
                  setIsCompleted(false);
                  setMessages([]);
                  setUploadStatus("");
                }}
              >
                🔄 Start Over
              </button>
            </div>
          </div>
        )}
      </main>

      <footer className="app-footer">
        <p>Powered by Google Gemini AI • Voice-enabled form filling</p>
      </footer>
    </div>
  );
}

export default App;
