document.addEventListener("submit", (event) => {
  const button = event.submitter;
  //download forms stay on the page, so their buttons must keep working
  if (!button || event.target.method.toLowerCase() !== "post") {
    return;
  }
  button.disabled = true;
});

const voiceButton = document.getElementById("voice-button");
const detailsBox = document.getElementById("details");
const voiceStatus = document.getElementById("voice-status");

const SpeechRecognition =
  window.SpeechRecognition || window.webkitSpeechRecognition;

if (voiceButton && detailsBox && SpeechRecognition) {
  const recognition = new SpeechRecognition();

  recognition.lang = "en-US";
  recognition.interimResults = false;
  recognition.continuous = false;

  voiceButton.addEventListener("click", () => {
    recognition.start();
    voiceButton.disabled = true;
    voiceStatus.textContent = "Listening...";
  });

  recognition.addEventListener("result", (event) => {
    const spokenText = event.results[0][0].transcript;

    if (detailsBox.value.trim()) {
      detailsBox.value += " " + spokenText;
    } else {
      detailsBox.value = spokenText;
    }

    voiceStatus.textContent = "Your words were added.";
  });

  recognition.addEventListener("error", () => {
    voiceStatus.textContent =
      "Voice typing was not available. You can type the details instead.";
  });

  recognition.addEventListener("end", () => {
    voiceButton.disabled = false;
  });
} else if (voiceButton) {
  voiceButton.hidden = true;
}