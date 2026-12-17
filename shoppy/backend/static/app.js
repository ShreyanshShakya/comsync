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
  let dashboardLoaded = false;
  let inventoryCache = [];

  const money = (value) => new Intl.NumberFormat("en-IN", {
    style: "currency", currency: "INR", maximumFractionDigits: 2
  }).format(Number(value || 0));
  const number = (value) => new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 }).format(Number(value || 0));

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
        body: JSON.stringify({ message, request_id: crypto.randomUUID() })
      });
      const payload = await response.json().catch(() => {
        throw new Error("The server returned an unreadable response.");
      });
      if (!response.ok) throw new Error(payload.message || payload.detail || `Request failed (${response.status}).`);
      const reply = payload.message || "Your request has been processed.";
      addMessage(reply, "assistant");
      isBusy = false;
      setState("responding");
      speak(reply);
      if (!speakToggle.checked || !("speechSynthesis" in window)) setState("idle");
      if (payload.success) refreshDashboard({ quiet: true });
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
    recognition.onstart = () => { isListening = true; setState("listening"); };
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
    if (isListening) { recognition.stop(); isListening = false; setState("idle"); }
    else startListening();
  });
  form.addEventListener("submit", (event) => { event.preventDefault(); sendMessage(input.value); });
  document.querySelectorAll("[data-prompt]").forEach((button) => {
    button.addEventListener("click", () => sendMessage(button.dataset.prompt || ""));
  });
  languageSelect.addEventListener("change", () => { if (recognition) recognition.lang = languageSelect.value; });

  function setView(viewId) {
    document.querySelectorAll(".app-view").forEach((view) => {
      const active = view.id === viewId;
      view.hidden = !active;
      view.classList.toggle("active-view", active);
    });
    document.querySelectorAll(".nav-button").forEach((button) => {
      const active = button.dataset.view === viewId;
      button.classList.toggle("active", active);
      button.setAttribute("aria-pressed", String(active));
    });
    if (viewId === "dashboard-view" && !dashboardLoaded) refreshDashboard();
  }
  document.querySelectorAll(".nav-button").forEach((button) => {
    button.addEventListener("click", () => setView(button.dataset.view));
  });

  async function apiGet(path) {
    const response = await fetch(path, { headers: { Accept: "application/json" } });
    const payload = await response.json();
    if (!response.ok || payload.success === false) {
      throw new Error(payload.message || payload.detail || `Could not load ${path}`);
    }
    return payload;
  }

  function renderInventory(products) {
    const body = $("#inventory-body");
    body.replaceChildren();
    $("#inventory-count").textContent = `${products.length} items`;
    if (!products.length) {
      body.innerHTML = '<tr><td colspan="4" class="empty-state">No products found.</td></tr>';
      return;
    }
    products.forEach((product) => {
      const low = Number(product.quantity) <= Number(product.low_stock_threshold);
      const row = document.createElement("tr");
      const name = document.createElement("td");
      name.textContent = product.name;
      const stock = document.createElement("td");
      stock.textContent = `${number(product.quantity)} ${product.unit}`;
      const price = document.createElement("td");
      price.textContent = money(product.price);
      const status = document.createElement("td");
      const badge = document.createElement("span");
      badge.className = `stock-badge ${low ? "stock-low" : "stock-ok"}`;
      badge.textContent = low ? "Low stock" : "In stock";
      status.append(badge);
      row.append(name, stock, price, status);
      body.append(row);
    });
  }

  function renderLowStock(products) {
    const list = $("#low-stock-list");
    list.replaceChildren();
    if (!products.length) {
      const empty = document.createElement("p");
      empty.className = "empty-state";
      empty.textContent = "All products are above their stock thresholds.";
      list.append(empty);
      return;
    }
    products.forEach((product) => {
      const item = document.createElement("div");
      item.className = "compact-item";
      const info = document.createElement("div");
      const name = document.createElement("strong");
      name.textContent = product.name;
      const detail = document.createElement("small");
      detail.textContent = `Threshold: ${number(product.low_stock_threshold)} ${product.unit}`;
      info.append(name, detail);
      const value = document.createElement("span");
      value.className = "compact-value";
      value.textContent = `${number(product.quantity)} ${product.unit} left`;
      item.append(info, value);
      list.append(item);
    });
  }

  function renderTransactions(transactions) {
    const body = $("#transactions-body");
    body.replaceChildren();
    if (!transactions.length) {
      body.innerHTML = '<tr><td colspan="4" class="empty-state">No transactions recorded yet.</td></tr>';
      return;
    }
    transactions.slice(0, 8).forEach((transaction) => {
      const row = document.createElement("tr");
      const product = document.createElement("td");
      product.textContent = transaction.product_name;
      const type = document.createElement("td");
      const badge = document.createElement("span");
      const isSale = transaction.transaction_type === "SALE";
      badge.className = `type-badge ${isSale ? "type-sale" : "type-restock"}`;
      badge.textContent = isSale ? "Sale" : "Restock";
      type.append(badge);
      const quantity = document.createElement("td");
      quantity.textContent = number(transaction.quantity);
      const amount = document.createElement("td");
      amount.textContent = money(transaction.total_amount);
      row.append(product, type, quantity, amount);
      body.append(row);
    });
  }

  function renderReminders(reminders) {
    const list = $("#reminder-list");
    list.replaceChildren();
    if (!reminders.length) {
      const empty = document.createElement("p");
      empty.className = "empty-state";
      empty.textContent = "No purchase reminders yet.";
      list.append(empty);
      return;
    }
    reminders.forEach((reminder) => {
      const item = document.createElement("div");
      item.className = "compact-item";
      const info = document.createElement("div");
      const name = document.createElement("strong");
      name.textContent = reminder.product_name;
      const detail = document.createElement("small");
      detail.textContent = `Buy ${number(reminder.requested_quantity)}`;
      info.append(name, detail);
      const badge = document.createElement("span");
      badge.className = "reminder-badge";
      badge.textContent = reminder.status;
      item.append(info, badge);
      list.append(item);
    });
  }

  function populateReminderProducts(products) {
    const select = $("#reminder-product");
    const current = select.value;
    select.replaceChildren();
    const placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = "Choose a product";
    select.append(placeholder);
    products.forEach((product) => {
      const option = document.createElement("option");
      option.value = product.name;
      option.textContent = product.name;
      select.append(option);
    });
    if (products.some((product) => product.name === current)) select.value = current;
  }

  async function refreshDashboard(options = {}) {
    const status = $("#dashboard-status");
    const refreshButton = $("#refresh-dashboard");
    if (refreshButton) refreshButton.disabled = true;
    if (!options.quiet) status.textContent = "Refreshing shop data…";
    try {
      const [analytics, inventory, lowStock, transactions, reminders] = await Promise.all([
        apiGet("/api/analytics/daily"),
        apiGet("/api/inventory"),
        apiGet("/api/inventory/low-stock"),
        apiGet("/api/transactions?limit=8"),
        apiGet("/api/reminders?pending_only=true")
      ]);
      const summary = analytics.data || {};
      inventoryCache = inventory.data || [];
      $("#metric-sales").textContent = money(summary.total_sales_amount);
      $("#metric-transactions").textContent = number(summary.total_transactions);
      $("#metric-units").textContent = number(summary.total_quantity_sold);
      $("#metric-low-stock").textContent = number(lowStock.count);
      $("#metric-date").textContent = summary.date ? new Date(`${summary.date}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "Today";
      renderInventory(inventoryCache);
      renderLowStock(lowStock.data || []);
      renderTransactions(transactions.data || []);
      renderReminders(reminders.data || []);
      populateReminderProducts(inventoryCache);
      status.textContent = `Updated just now · ${inventoryCache.length} products tracked`;
      dashboardLoaded = true;
    } catch (error) {
      status.textContent = `Dashboard could not load: ${error.message}. Check the API and refresh.`;
    } finally {
      if (refreshButton) refreshButton.disabled = false;
    }
  }

  $("#refresh-dashboard").addEventListener("click", () => refreshDashboard());
  $("#reminder-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const productName = $("#reminder-product").value;
    const quantity = Number($("#reminder-quantity").value);
    const feedback = $("#reminder-feedback");
    const button = event.currentTarget.querySelector("button[type=submit]");
    if (!productName || !Number.isFinite(quantity) || quantity <= 0) return;
    button.disabled = true;
    feedback.classList.remove("error");
    feedback.textContent = "Saving reminder…";
    try {
      const response = await fetch("/api/reminders", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ product_name: productName, quantity })
      });
      const payload = await response.json();
      if (!response.ok || payload.success === false) {
        throw new Error(payload.detail || payload.message || "Could not save reminder.");
      }
      $("#reminder-quantity").value = "";
      feedback.textContent = `Reminder added for ${productName}.`;
      await refreshDashboard({ quiet: true });
    } catch (error) {
      feedback.classList.add("error");
      feedback.textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });

  fetch("/api/health")
    .then((response) => { if (!response.ok) throw new Error("API unavailable"); return response.json(); })
    .then((health) => {
      connectionDot.classList.add("online");
      connectionLabel.textContent = health.database === "connected" ? "Your shop is connected" : "Database unavailable";
    })
    .catch(() => {
      connectionLabel.textContent = "Can’t connect to your shop";
      connectionDot.classList.remove("online");
    });
})();