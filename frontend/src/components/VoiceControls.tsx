import ListeningTextBox from "./ListeningTextBox";
import SpeakingIndicator from "./SpeakingIndicator";

type VoiceControlsProps = {
  isListening: boolean;
  isSpeaking: boolean;
  agentSoundListener: (
    e: React.MouseEvent<HTMLButtonElement, MouseEvent>,
  ) => void;
};

export default function VoiceControls({
  isListening,
  isSpeaking,
  agentSoundListener,
}: VoiceControlsProps) {
  return (
    <div className="voice-controls">
      <button
        className={`voice-button ${isListening ? "listening" : ""}`}
        onClick={(e) => agentSoundListener(e)}
        disabled={isSpeaking}
      >
        {isListening ? "🛑 Stop Listening" : "🎤 Start Voice Input"}
      </button>
      {isListening && <ListeningTextBox />}
      {isSpeaking && <SpeakingIndicator />}
    </div>
  );
}
