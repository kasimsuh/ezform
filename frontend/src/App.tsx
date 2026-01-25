import { useState, useRef, useEffect } from "react";
import Header from "./components/Header";
import Footer from "./components/Footer";
import ResetBtn from "./components/ResetBtn";

import "./App.css";
import DownloadBtn from "./components/DownloadBtn";
import FormProgress from "./components/FormProgress";
import CompletedFields from "./components/CompletedFields";
import VoiceControls from "./components/VoiceControls";
import UploadCard from "./components/UploadCard";

const API_BASE_URL = "http://localhost:8000";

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
      return;
    }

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
      let assistantText =
        assistantParts.length > 0
          ? assistantParts.join(" ")
          : "Thanks! Let's continue.";

      // If form is complete, append the completion message so it's spoken as one continuous message
      if (data.completed) {
        assistantText +=
          " Great! Your form is complete. You can now download the filled form using the download button.";
      }

      // Add assistant message
      const assistantMessage: ChatMessage = {
        role: "assistant",
        content: assistantText,
      };
      setMessages((prev) => [...prev, assistantMessage]);

      // Speak the response (single call, no interruption)
      speakMessage(assistantText);

      await refreshSessionStatus(currentSessionId);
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
    if ("webkitSpeechRecognition" in window || "SpeechRecognition" in window) {
      const SpeechRecognitionCtor =
        window.SpeechRecognition ?? window.webkitSpeechRecognition;
      if (!SpeechRecognitionCtor) {
        console.error("❌ Speech recognition constructor not available");
        return;
      }
      const recognition = new SpeechRecognitionCtor();
      recognitionRef.current = recognition;
      recognition.continuous = true; // Keep listening
      recognition.interimResults = true; // Show interim results
      recognition.lang = "en-US";

      recognition.onstart = () => {
        if (!isManuallyStoppedRef.current) {
          setIsListening(true);
          isListeningRef.current = true;
        }
      };

      recognition.onresult = (event: SpeechRecognitionEvent) => {
        // Get the current result index
        const currentIndex = event.resultIndex;
        const currentResult = event.results[currentIndex];
        const transcript = currentResult[0].transcript;
        const isFinal = currentResult.isFinal;

        if (isFinal && transcript.trim()) {
          handleUserMessage(transcript.trim());
        }
      };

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
          return;
        }
        if (event.error === "aborted") {
          // Was manually stopped, don't restart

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
        }
      };

      recognition.onend = () => {
        // Don't restart if we had a network error
        if (hasNetworkError) {
          setIsListening(false);
          isListeningRef.current = false;
          hasNetworkError = false; // Reset for next attempt
          return;
        }

        // Only restart if we're still supposed to be listening and it wasn't manually stopped
        if (isListeningRef.current && !isManuallyStoppedRef.current) {
          // Restart recognition if it ended unexpectedly
          // Use a longer delay to ensure the previous session is fully closed
          setTimeout(() => {
            if (
              isListeningRef.current &&
              !isManuallyStoppedRef.current &&
              !hasNetworkError &&
              recognitionRef.current
            ) {
              try {
                recognitionRef.current.start();
              } catch (e: unknown) {
                // Recognition might already be starting or stopped
                const errorMsg = e instanceof Error ? e.message : String(e);
                if (
                  errorMsg.includes("already started") ||
                  errorMsg.includes("started")
                ) {
                  // Already running, that's fine - update state
                  setIsListening(true);
                  isListeningRef.current = true;
                  return;
                }
                // If it's a different error, stop listening
                console.error("❌ Failed to restart, stopping");
                setIsListening(false);
                isListeningRef.current = false;
              }
            }
          }, 500); // Increased delay
        } else {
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
          console.error(e);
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
    if (!recognitionRef.current) {
      console.error("❌ recognitionRef.current is null!");
      alert(
        "Speech recognition is not available in your browser. Please use Chrome or Edge.",
      );
      return;
    }

    if (isListening) {
      return;
    }

    // Check internet connection
    if (!navigator.onLine) {
      alert(
        "No internet connection. Speech recognition requires an active internet connection to work.",
      );
      return;
    }

    // Request microphone permission first
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      // Permission granted, stop the stream (we just needed permission)
      stream.getTracks().forEach((track) => track.stop());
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

      recognitionRef.current.start();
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

  const resetApp = () => {
    if (sessionId) {
      fetch(`${API_BASE_URL}/api/forms/conversation/${sessionId}`, {
        method: "DELETE",
      }).catch(() => {});
    }
    setSessionId(null);
    setCompletedFields([]);
    setProgress({ completed: 0, total: 0 });
    setIsCompleted(false);
    setMessages([]);
    setUploadStatus("");
  };

  const agentSoundListener = (
    e: React.MouseEvent<HTMLButtonElement, MouseEvent>,
  ) => {
    e.preventDefault();
    if (isListening) {
      stopListening();
    } else {
      startListening();
    }
  };

  return (
    <div className="app">
      <Header resetToUpload={resetToUpload} />
      <main className="app-main">
        {!sessionId ? (
          <div className="upload-section">
            <UploadCard
              loading={loading}
              uploadStatus={uploadStatus}
              fileInputRef={fileInputRef}
              handleFileUpload={handleFileUpload}
            />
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

              <VoiceControls
                isListening={isListening}
                isSpeaking={isSpeaking}
                agentSoundListener={agentSoundListener}
              />

              <FormProgress progress={progress} />

              {completedFields.length > 0 && (
                <CompletedFields completedFields={completedFields} />
              )}

              <DownloadBtn onClick={downloadFilledPdf} enabled={isCompleted} />
              <ResetBtn onClick={resetApp} />
            </div>
          </div>
        )}
      </main>

      <Footer />
    </div>
  );
}

export default App;
