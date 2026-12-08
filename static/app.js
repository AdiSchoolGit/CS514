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

const readDashboardButton =
  document.getElementById("read-dashboard");

const speechStatus =
  document.getElementById("speech-status");

const dashboardSummary =
  document.querySelector(".page-header .summary");

const focusTitle =
  document.querySelector(".focus h2");

const focusDetails =
  document.querySelector(".focus .meta");

if (
  readDashboardButton &&
  "speechSynthesis" in window
) {
  readDashboardButton.addEventListener("click", () => {
    if (window.speechSynthesis.speaking) {
      window.speechSynthesis.cancel();
      readDashboardButton.textContent =
        "Read dashboard aloud";
      speechStatus.textContent = "Reading stopped.";
      return;
    }

    const parts = [];

    if (dashboardSummary) {
      parts.push(dashboardSummary.textContent.trim());
    }

    if (focusTitle) {
      parts.push(
        "Do this next: " + focusTitle.textContent.trim()
      );
    }

    if (focusDetails) {
      parts.push(focusDetails.textContent.trim());
    }

    const message = parts.join(". ");
    const speech = new SpeechSynthesisUtterance(message);

    speech.rate = 0.9;
    speech.pitch = 1;

    speech.addEventListener("start", () => {
      readDashboardButton.textContent =
        "Stop reading";
      speechStatus.textContent =
        "Reading the dashboard aloud.";
    });

    speech.addEventListener("end", () => {
      readDashboardButton.textContent =
        "Read dashboard aloud";
      speechStatus.textContent =
        "Finished reading.";
    });

    window.speechSynthesis.speak(speech);
  });
} else if (readDashboardButton) {
  readDashboardButton.hidden = true;
}