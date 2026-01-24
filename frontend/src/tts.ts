export function speak(text: string) {
  if (!window.speechSynthesis) {
    alert("Sorry, your browser does not support speech synthesis.");
    return;
  }

  const utterance = new SpeechSynthesisUtterance(text);

  // Optional: choose a voice
  const voices = window.speechSynthesis.getVoices();
  utterance.voice = voices.find(voice => voice.lang.startsWith("en")) || null;

  // Optional: adjust pitch, rate, volume
  utterance.pitch = 1; // 0 to 2
  utterance.rate = 1;  // 0.1 to 10
  utterance.volume = 1; // 0 to 1

  window.speechSynthesis.speak(utterance);
}
