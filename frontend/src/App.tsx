import { useState } from 'react';
import { speak } from './tts'; // import the TTS function

function App() {
  const [question, setQuestion] = useState("What is your name?");

  const handleSpeak = () => {
    speak(question);
  };

  return (
    <div style={{ textAlign: 'center', marginTop: '50px' }}>
      <h1>AI Voice Question</h1>
      <p>{question}</p>
      <button onClick={handleSpeak}>Speak Question</button>
    </div>
  );
}

export default App;
