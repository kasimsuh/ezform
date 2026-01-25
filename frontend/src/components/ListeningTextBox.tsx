export default function ListeningTextBox() {
  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: "0.5rem",
      }}
    >
      <span className="listening-indicator">🎙️ Listening... Speak now!</span>
      <small style={{ color: "#666", fontSize: "0.85rem" }}>
        Check browser console (F12) for debugging info
      </small>
    </div>
  );
}
