
document.addEventListener("DOMContentLoaded", () => {
  const userVideo = document.getElementById("user-video");
  const recordBtn = document.getElementById("record-btn");
  const endBtn = document.getElementById("end-btn");
  const statusIndicator = document.getElementById("status-indicator");
  const sessionData = document.getElementById("session-data");
  const timerDisplay = document.getElementById("timer");
  const transcriptContainer = document.getElementById("transcript-container");

  let mediaRecorder;
  let audioChunks = [];
  let timerInterval;

  function startTimer() {
    const durationInMinutes = parseInt(sessionData.dataset.duration, 10);
    let totalSeconds = durationInMinutes * 60;
    if (timerInterval) clearInterval(timerInterval);
    timerInterval = setInterval(() => {
      if (totalSeconds <= 0) {
        clearInterval(timerInterval);
        endInterview(); 
        return;
      }
      totalSeconds--;
      const minutes = Math.floor(totalSeconds / 60);
      const seconds = totalSeconds % 60;
      timerDisplay.textContent = `${String(minutes).padStart(2, "0")}:${String(
        seconds
      ).padStart(2, "0")}`;
    }, 1000);
  }

  function updateTranscript(speaker, text) {
    const messageDiv = document.createElement("div");
    messageDiv.classList.add("transcript-msg", speaker);
    messageDiv.textContent = text;
    transcriptContainer.appendChild(messageDiv);
    transcriptContainer.scrollTop = transcriptContainer.scrollHeight;
  }

  async function handleConversationTurn(message) {
    statusIndicator.textContent = "Processing...";
    recordBtn.disabled = true;
    const sessionId = sessionData.dataset.sessionId;
    try {
      const response = await fetch("/api/interview-turn/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, message: message }),
      });
      const data = await response.json();
      if (data.status === "success") {
        updateTranscript("ai", data.ai_text);
        const audio = new Audio(data.audio_url);
        statusIndicator.textContent = "Interviewer is speaking...";
        audio.play();
        audio.onended = () => {
          statusIndicator.textContent = "Your turn to speak";
          recordBtn.disabled = false;
        };
      } else {
        throw new Error(data.message || "API error");
      }
    } catch (error) {
      console.error("Error in conversation turn:", error);
      statusIndicator.textContent = "Sorry, an error occurred.";
      recordBtn.disabled = false;
    }
  }

  async function setupCameraAndMic() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: true,
        audio: true,
      });
      userVideo.srcObject = stream;

      mediaRecorder = new MediaRecorder(stream);

      mediaRecorder.ondataavailable = (event) => audioChunks.push(event.data);

      mediaRecorder.onstop = async () => {
        statusIndicator.textContent = "Transcribing your answer...";
        recordBtn.disabled = true;
        const audioBlob = new Blob(audioChunks, { type: "audio/webm" });

        const formData = new FormData();
        formData.append("audio", audioBlob, "user_audio.webm");

        try {
          const response = await fetch("/api/transcribe/", {
            method: "POST",
            body: formData,
          });
          const data = await response.json();

          if (data.status === "success" && data.text.trim() !== "") {
            const userText = data.text;
            updateTranscript("user", userText);
            handleConversationTurn(userText);
          } else {
            throw new Error(data.message || "Transcription failed");
          }
        } catch (error) {
          console.error("Error transcribing audio:", error);
          statusIndicator.textContent = "Sorry, could not understand audio.";
          recordBtn.disabled = false;
        }
      };

      recordBtn.disabled = false;
    } catch (error) {
      console.error("Error accessing media devices.", error);
      statusIndicator.textContent =
        "Error: Could not access camera or microphone.";
      recordBtn.querySelector("span").textContent = "Mic/Cam Error";
    }
  }

  recordBtn.addEventListener("click", () => {
    if (mediaRecorder && mediaRecorder.state === "inactive") {
      audioChunks = [];
      mediaRecorder.start();
      recordBtn.classList.add("recording");
      recordBtn.querySelector("span").textContent = "Stop Speaking";
      statusIndicator.textContent = "Listening...";
    } else if (mediaRecorder && mediaRecorder.state === "recording") {
      mediaRecorder.stop();
      recordBtn.classList.remove("recording");
      recordBtn.querySelector("span").textContent = "Start Speaking";
    }
  });

  async function endInterview() {
    console.log("Interview ended. Starting analysis...");
    clearInterval(timerInterval);

    recordBtn.disabled = true;
    endBtn.disabled = true;
    statusIndicator.textContent =
      "Interview complete. Analyzing your performance, please wait...";

    if (mediaRecorder && mediaRecorder.state === "recording") {
      mediaRecorder.stop();
    }
    if (userVideo.srcObject) {
      userVideo.srcObject.getTracks().forEach((track) => track.stop());
    }

    const sessionId = sessionData.dataset.sessionId;

    try {
      const response = await fetch(`/api/analyze-interview/${sessionId}/`, {
        method: "POST",
      });
      const data = await response.json();

      if (data.status === "success") {
        window.location.href = `/results/${sessionId}/`;
      } else {
        throw new Error(data.message || "Analysis failed");
      }
    } catch (error) {
      console.error("Error during analysis:", error);
      alert("Could not generate your analysis. Redirecting to home.");
      window.location.href = "/home/";
    }
  }

  endBtn.addEventListener("click", endInterview); 

  async function initializePage() {
    recordBtn.disabled = true;

    const initialDuration = parseInt(sessionData.dataset.duration, 10) || 10;
    timerDisplay.textContent = `${String(initialDuration).padStart(2, "0")}:00`;

    await setupCameraAndMic();

    const urlParams = new URLSearchParams(window.location.search);
    if (urlParams.get("start") === "true") {
      startTimer();
      handleConversationTurn("INTERVIEW_START");
    } else {
      recordBtn.disabled = false;
    }
  }

  initializePage();
});