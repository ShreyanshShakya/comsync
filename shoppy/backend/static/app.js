(() => {
  "use strict";

  const $ = (selector) => document.querySelector(selector);
  const log = $("#conversation-log");
  const micButton = $("#mic-button");
  const micCaption = $("#mic-caption");
  const voiceHint = $("#voice-hint");
  const form = $("#message-form");
  const input = $("#message-input");
  const sendButton = $("#send-button");
  const languageSelect = $("#language-select");
  const speakToggle = $("#speak-toggle");
  const connectionDot = $("#connection-dot");
  const connectionLabel = $("#connection-label");

  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  let recognition = null;
  let isListening = false;
  let isBusy = false;
  let recognitionResultReceived = false;

  function setState(state, hint) {
    const labels = {
      idle: ["TAP TO SPEAK", "Tap the microphone and speak naturally"],
      listening: ["LISTENING", "I’m listening… tap again to stop"],
      processing: ["WORKING", "Shoppy is processing your request…"],
      responding: ["RESPONDING", "Here’s what I found"]
    };
    const [caption, defaultHint] = labels[state] || labels.idle;
    micCaption.textContent = caption;
    voiceHint.textContent = hint || defaultHint;
    micButton.classList.toggle("listening", state === "listening");
    micButton.setAttribute("aria-pressed", String(state === "listening"));
    micButton.setAttribute("aria-label", state === "listening" ? "Stop listening" : "Start listening");
    micButton.disabled = state === "processing" || state === "responding";
    sendButton.disabled = isBusy;
    input.disabled = isBusy;
  }

  function addMessage(text, sender) {
    const article = document.createElement("article");
    article.className = `message ${sender === "user" ? "user-message" : "assistant-message"}`;
    const avatar = document.createElement("span");
    avatar.className = "message-avatar";
    avatar.setAttribute("aria-hidden", "true");
    avatar.textContent = sender === "user" ? "Y" : "S";
    const content = document.createElement("div");
    content.className = "message-content";
    const author = document.createElement("span");
    author.className = "message-author";
    author.append(document.createTextNode(sender === "user" ? "YOU" : "SHOPPY"));
    const time = document.createElement("time");
    time.textContent = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    author.append(time);
    const paragraph = document.createElement("p");
    paragraph.textContent = text;
    content.append(author, paragraph);
    article.append(avatar, content);
    log.append(article);
    log.scrollTop = log.scrollHeight;
  }

  function speak(text) {
    if (!speakToggle.checked || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = languageSelect.value;
    utterance.rate = 0.94;
    utterance.onend = () => setState("idle");
    utterance.onerror = () => setState("idle");
    window.speechSynthesis.speak(utterance);
  }

  async function sendMessage(rawText) {
    const message = rawText.trim();
    if (!message || isBusy) return;
    isBusy = true;
    if (recognition && isListening) recognition.stop();
    isListening = false;
    window.speechSynthesis?.cancel();
    addMessage(message, "user");
    input.value = "";
    setState("processing");

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message })
      });
      let payload;
      try { payload = await response.json(); }
      catch { throw new Error("The server returned an unreadable response."); }
      if (!response.ok) {
        throw new Error(payload.message || payload.detail || `Request failed (${response.status}).`);
      }
      const reply = payload.message || "Your request has been processed.";
      addMessage(reply, "assistant");
      isBusy = false;
      setState("responding");
      speak(reply);
      if (!speakToggle.checked || !("speechSynthesis" in window)) setState("idle");
    } catch (error) {
      const messageText = error instanceof TypeError
        ? "I couldn’t reach Shoppy. Check that the server is running and try again."
        : (error.message || "Something went wrong. Please try again.");
      addMessage(messageText, "assistant");
      isBusy = false;
      setState("idle");
    } finally {
      isBusy = false;
      sendButton.disabled = false;
      input.disabled = false;
      input.focus();
    }
  }

  function startListening() {
    if (!recognition || isBusy) return;
    try {
      recognition.lang = languageSelect.value;
      recognitionResultReceived = false;
      recognition.start();
    } catch (error) {
      if (error.name !== "InvalidStateError") {
        addMessage("I couldn’t start the microphone. Please check browser permissions or type your request.", "assistant");
      }
    }
  }

  if (SpeechRecognition) {
    recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    recognition.onstart = () => {
      isListening = true;
      setState("listening");
    };
    recognition.onresult = (event) => {
      recognitionResultReceived = true;
      const transcript = event.results?.[0]?.[0]?.transcript?.trim();
      isListening = false;
      if (transcript) sendMessage(transcript);
      else setState("idle", "I didn’t catch that. Please try again.");
    };
    recognition.onerror = (event) => {
      isListening = false;
      if (event.error === "not-allowed" || event.error === "service-not-allowed") {
        setState("idle", "Microphone access is blocked. Allow it in browser settings or type instead.");
      } else if (event.error !== "no-speech" && event.error !== "aborted") {
        setState("idle", "Voice input had a problem. You can type your request instead.");
      } else {
        setState("idle", "No speech detected. Tap the microphone to try again.");
      }
    };
    recognition.onend = () => {
      const wasListening = isListening;
      isListening = false;
      if (!isBusy && !recognitionResultReceived && wasListening) setState("idle");
    };
  } else {
    micButton.disabled = true;
    micCaption.textContent = "VOICE NOT SUPPORTED";
    voiceHint.textContent = "Use Chrome or Edge for voice input. You can still type below.";
    $("#support-note").textContent = "Voice input unavailable in this browser — typing works";
  }

  micButton.addEventListener("click", () => {
    if (isBusy || !recognition) return;
    if (isListening) {
      recognition.stop();
      isListening = false;
      setState("idle");
    } else {
      startListening();
    }
  });

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    sendMessage(input.value);
  });

  document.querySelectorAll("[data-prompt]").forEach((button) => {
    button.addEventListener("click", () => sendMessage(button.dataset.prompt || ""));
  });

  languageSelect.addEventListener("change", () => {
    if (recognition) recognition.lang = languageSelect.value;
  });

  fetch("/api/health")
    .then((response) => {
      if (!response.ok) throw new Error("API unavailable");
      return response.json();
    })
    .then((health) => {
      connectionDot.classList.add("online");
      connectionLabel.textContent = health.database === "connected" ? "Your shop is connected" : "Database unavailable";
    })
    .catch(() => {
      connectionLabel.textContent = "Can’t connect to your shop";
      connectionDot.classList.remove("online");
    });
})();