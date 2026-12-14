(() => {
  const style = document.createElement("style");
  style.textContent = `
    .ab-fab {
      position: fixed; right: 1.2rem; bottom: 5.2rem; z-index: 45;
      display: inline-flex; align-items: center; gap: 0.55rem;
      padding: 0.65rem 1.05rem; border-radius: 999px; border: none;
      background: linear-gradient(135deg, #0ea5e9 0%, #6366f1 52%, #ec4899 100%);
      color: #ffffff; font-weight: 800; font-size: 0.88rem; cursor: pointer;
      box-shadow: 0 10px 26px rgba(99, 102, 241, 0.45);
      transition: transform 0.16s ease, box-shadow 0.16s ease;
    }
    .ab-fab:hover { transform: translateY(-2px); box-shadow: 0 14px 30px rgba(99, 102, 241, 0.55); }
    .ab-orb {
      width: 24px; height: 24px; border-radius: 50%;
      background: radial-gradient(circle at 30% 30%, #ffffff, #38bdf8 45%, #a855f7 100%);
      box-shadow: 0 0 12px rgba(56, 189, 248, 0.9);
      flex-shrink: 0;
    }
    .ab-panel {
      position: fixed; right: 1.2rem; bottom: 5.2rem; z-index: 60;
      width: min(430px, calc(100vw - 1.4rem)); max-height: 84vh;
      background: #0f172a; color: #f8fafc; border-radius: 22px;
      border: 1px solid rgba(148, 163, 184, 0.22);
      box-shadow: 0 20px 50px rgba(15, 23, 42, 0.5);
      display: none; flex-direction: column; overflow: hidden;
    }
    .ab-panel.open { display: flex; }
    .ab-head {
      padding: 0.9rem 1rem; display: flex; align-items: center; justify-content: space-between;
      background: linear-gradient(135deg, #1e1b4b, #312e81 60%, #4c1d95);
      border-bottom: 1px solid rgba(255, 255, 255, 0.12);
    }
    .ab-head-left { display: flex; align-items: center; gap: 0.6rem; }
    .ab-title { font-size: 0.96rem; font-weight: 800; }
    .ab-sub { font-size: 0.72rem; color: #bae6fd; display: block; }
    .ab-head-btns { display: flex; gap: 0.4rem; }
    .ab-icon-btn {
      background: rgba(255, 255, 255, 0.14); color: #ffffff; border: none;
      border-radius: 8px; padding: 0.35rem 0.6rem; font-size: 0.76rem; font-weight: 700; cursor: pointer;
    }
    .ab-icon-btn:hover { background: rgba(255, 255, 255, 0.25); }
    .ab-messages {
      padding: 0.9rem; overflow-y: auto; flex: 1;
      display: flex; flex-direction: column; gap: 0.65rem; min-height: 230px;
    }
    .ab-msg {
      max-width: 95%; padding: 0.68rem 0.88rem; border-radius: 14px;
      font-size: 0.84rem; line-height: 1.44;
    }
    .ab-msg.bot {
      align-self: flex-start; background: #1e293b; color: #f1f5f9;
      border: 1px solid rgba(148, 163, 184, 0.18);
    }
    .ab-msg.user {
      align-self: flex-end;
      background: linear-gradient(135deg, #0ea5e9, #6366f1); color: #ffffff;
    }
    .ab-kcard {
      margin-top: 0.6rem; background: #0b1220;
      border: 1px solid rgba(99, 102, 241, 0.45); border-radius: 14px;
      overflow: hidden; display: flex; flex-direction: column;
    }
    .ab-kcard-hero {
      width: 100%; height: 145px; object-fit: cover; display: block;
      background: #162033; border-bottom: 1px solid rgba(148, 163, 184, 0.18);
    }
    .ab-kcard-body {
      padding: 0.68rem 0.75rem; display: flex; flex-direction: column; gap: 0.38rem;
    }
    .ab-kcard-badge {
      align-self: flex-start; font-size: 0.65rem; font-weight: 800;
      text-transform: uppercase; letter-spacing: 0.04em;
      color: #c4b5fd; background: rgba(99, 102, 241, 0.24);
      padding: 0.15rem 0.48rem; border-radius: 999px;
    }
    .ab-kcard-title { font-size: 0.92rem; font-weight: 800; color: #ffffff; }
    .ab-kcard-sub { font-size: 0.73rem; color: #7dd3fc; font-weight: 700; }
    .ab-kcard-list {
      margin: 0.12rem 0 0; padding-left: 1.1rem; font-size: 0.74rem; color: #cbd5e1;
    }
    .ab-kcard-link {
      align-self: flex-start; font-size: 0.72rem; font-weight: 700;
      color: #38bdf8; text-decoration: none; margin-top: 0.15rem;
    }
    .ab-kcard-link:hover { text-decoration: underline; }
    .ab-hist-table {
      width: 100%; border-collapse: collapse; margin-top: 0.55rem;
      font-size: 0.74rem; background: #0f172a; border-radius: 8px; overflow: hidden;
    }
    .ab-hist-table th, .ab-hist-table td {
      padding: 0.32rem 0.46rem; text-align: left;
      border-bottom: 1px solid rgba(148, 163, 184, 0.16);
    }
    .ab-hist-table th { color: #7dd3fc; font-weight: 800; background: #162033; }
    .ab-web-list {
      margin-top: 0.55rem; display: flex; flex-direction: column; gap: 0.38rem;
    }
    .ab-web-card {
      display: flex; align-items: flex-start; gap: 0.5rem;
      text-decoration: none; background: #0f172a;
      border: 1px solid rgba(56, 189, 248, 0.24); border-radius: 10px;
      padding: 0.45rem 0.58rem; color: #e2e8f0;
    }
    .ab-web-card:hover { border-color: #38bdf8; background: #132038; }
    .ab-web-icon {
      width: 22px; height: 22px; border-radius: 6px; flex-shrink: 0; margin-top: 2px;
      background: #1e293b;
    }
    .ab-web-title {
      display: block; font-size: 0.75rem; font-weight: 800; color: #7dd3fc;
    }
    .ab-web-snip {
      display: block; font-size: 0.7rem; color: #94a3b8; margin-top: 0.15rem;
    }
    .ab-chips {
      display: flex; flex-wrap: wrap; gap: 0.4rem; padding: 0 0.9rem 0.65rem;
    }
    .ab-chip {
      background: #1e293b; color: #7dd3fc; border: 1px solid rgba(56, 189, 248, 0.32);
      border-radius: 999px; padding: 0.32rem 0.68rem; font-size: 0.75rem; font-weight: 700; cursor: pointer;
    }
    .ab-chip:hover { background: #334155; }
    .ab-input-bar {
      padding: 0.7rem 0.8rem; display: flex; align-items: center; gap: 0.45rem;
      background: #0b1220; border-top: 1px solid rgba(148, 163, 184, 0.16);
    }
    .ab-input {
      flex: 1; margin: 0 !important; background: #1e293b !important; color: #ffffff !important;
      border: 1px solid #334155 !important; border-radius: 999px !important;
      padding: 0.55rem 0.9rem !important; font-size: 0.85rem !important;
    }
    .ab-mic {
      width: 38px; height: 38px; border-radius: 50%; border: none; flex-shrink: 0;
      background: linear-gradient(135deg, #06b6d4, #6366f1); color: #ffffff;
      font-size: 1rem; cursor: pointer; display: inline-flex; align-items: center; justify-content: center;
    }
    .ab-mic.listening {
      background: #ef4444;
      animation: abPulse 1.1s infinite;
    }
    .ab-send {
      padding: 0.52rem 0.85rem; border-radius: 999px; border: none;
      background: #0c831f; color: #ffffff; font-size: 0.8rem; font-weight: 800; cursor: pointer;
    }
    @keyframes abPulse {
      0% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0.75); }
      70% { box-shadow: 0 0 0 12px rgba(239, 68, 68, 0); }
      100% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0); }
    }
  `;
  document.head.appendChild(style);

  const root = document.createElement("div");
  root.innerHTML = `
    <button id="abFab" class="ab-fab" aria-label="Open Ask Balla voice assistant">
      <span class="ab-orb"></span>
      <span>Ask Balla +</span>
    </button>

    <section id="abPanel" class="ab-panel" aria-label="Ask Balla Assistant">
      <div class="ab-head">
        <div class="ab-head-left">
          <span class="ab-orb"></span>
          <div>
            <span class="ab-title">Ask Balla +</span>
            <span id="abStatus" class="ab-sub">Visual Knowledge, Web &amp; Shopping</span>
          </div>
        </div>
        <div class="ab-head-btns">
          <button id="abVoiceToggle" class="ab-icon-btn" title="Toggle spoken replies">Voice: ON</button>
          <button id="abClose" class="ab-icon-btn">Close</button>
        </div>
      </div>

      <div id="abMessages" class="ab-messages"></div>
      <div id="abChips" class="ab-chips"></div>

      <form id="abForm" class="ab-input-bar">
        <button id="abMic" type="button" class="ab-mic" title="Tap to speak">&#127908;</button>
        <input id="abInput" class="ab-input" type="text" placeholder="Ask anything — every answer shows a visual card..." autocomplete="off" />
        <button type="submit" class="ab-send">Send</button>
      </form>
    </section>
  `;
  document.body.appendChild(root);

  const fab = document.getElementById("abFab");
  const panel = document.getElementById("abPanel");
  const closeBtn = document.getElementById("abClose");
  const voiceToggle = document.getElementById("abVoiceToggle");
  const statusEl = document.getElementById("abStatus");
  const msgsEl = document.getElementById("abMessages");
  const chipsEl = document.getElementById("abChips");
  const formEl = document.getElementById("abForm");
  const inputEl = document.getElementById("abInput");
  const micBtn = document.getElementById("abMic");

  let voiceEnabled = true;
  let listening = false;
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  let recognition = null;

  if (SpeechRec) {
    recognition = new SpeechRec();
    recognition.lang = "en-IN";
    recognition.interimResults = false;
    recognition.continuous = false;

    recognition.onstart = () => {
      listening = true;
      micBtn.classList.add("listening");
      statusEl.textContent = "Listening... speak now";
    };
    recognition.onend = () => {
      listening = false;
      micBtn.classList.remove("listening");
      statusEl.textContent = "Visual Knowledge, Web & Shopping";
    };
    recognition.onerror = (evt) => {
      statusEl.textContent = `Mic error (${evt.error}) — type below`;
    };
    recognition.onresult = (evt) => {
      const transcript = evt.results?.[0]?.[0]?.transcript || "";
      if (transcript.trim()) {
        sendToBalla(transcript.trim());
      }
    };
  } else {
    micBtn.title = "Voice input requires Chrome, Edge, or Safari";
  }

  function speak(text) {
    if (!voiceEnabled || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = "en-IN";
    utter.rate = 1.02;
    window.speechSynthesis.speak(utter);
  }

  function renderKnowledgeCard(card) {
    const box = document.createElement("div");
    box.className = "ab-kcard";

    if (
      card.image_url &&
      (card.image_url.startsWith("http") || card.image_url.startsWith("data:image/"))
    ) {
      const img = document.createElement("img");
      img.className = "ab-kcard-hero";
      img.src = card.image_url;
      img.alt = card.title || "Visual card";
      img.onerror = () => {
        img.style.display = "none";
      };
      box.appendChild(img);
    }

    const body = document.createElement("div");
    body.className = "ab-kcard-body";

    const badge = document.createElement("span");
    badge.className = "ab-kcard-badge";
    badge.textContent = card.source_name || "Visual Card";

    const title = document.createElement("div");
    title.className = "ab-kcard-title";
    title.textContent = card.title || "";

    const sub = document.createElement("div");
    sub.className = "ab-kcard-sub";
    sub.textContent = card.subtitle || "";

    body.append(badge, title, sub);

    if (Array.isArray(card.highlights) && card.highlights.length > 0) {
      const ul = document.createElement("ul");
      ul.className = "ab-kcard-list";
      card.highlights.forEach((h) => {
        const li = document.createElement("li");
        li.textContent = h;
        ul.appendChild(li);
      });
      body.appendChild(ul);
    }

    if (card.source_url && card.source_url.startsWith("http")) {
      const link = document.createElement("a");
      link.className = "ab-kcard-link";
      link.href = card.source_url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = `Open full source on ${card.source_name || "Web"} ->`;
      body.appendChild(link);
    }

    box.appendChild(body);
    return box;
  }

  function addMessage(sender, text, payload) {
    const bubble = document.createElement("div");
    bubble.className = `ab-msg ${sender}`;

    const textDiv = document.createElement("div");
    textDiv.textContent = text;
    bubble.appendChild(textDiv);

    if (payload && payload.knowledge_card) {
      bubble.appendChild(renderKnowledgeCard(payload.knowledge_card));
    }

    const historyRows = payload && payload.price_history;
    if (Array.isArray(historyRows) && historyRows.length > 0) {
      const table = document.createElement("table");
      table.className = "ab-hist-table";
      const thead = document.createElement("thead");
      thead.innerHTML = "<tr><th>Year / Item</th><th>Market Trend</th><th>Store</th></tr>";
      table.appendChild(thead);

      const tbody = document.createElement("tbody");
      historyRows.forEach((r) => {
        const tr = document.createElement("tr");
        const c1 = document.createElement("td");
        const c2 = document.createElement("td");
        const c3 = document.createElement("td");
        c1.textContent = r.year || "";
        c2.textContent = r.market_inr || "";
        c3.textContent = r.store_inr || "";
        tr.append(c1, c2, c3);
        tbody.appendChild(tr);
      });
      table.appendChild(tbody);
      bubble.appendChild(table);
    }

    const webResults = payload && payload.web_results;
    if (Array.isArray(webResults) && webResults.length > 0) {
      const list = document.createElement("div");
      list.className = "ab-web-list";
      webResults.forEach((item) => {
        if (!item.url || !item.url.startsWith("http")) return;
        const card = document.createElement("a");
        card.className = "ab-web-card";
        card.href = item.url;
        card.target = "_blank";
        card.rel = "noopener noreferrer";

        try {
          const host = new URL(item.url).hostname;
          const icon = document.createElement("img");
          icon.className = "ab-web-icon";
          icon.src = `https://www.google.com/s2/favicons?domain=${encodeURIComponent(host)}&sz=64`;
          icon.alt = host;
          icon.onerror = () => {
            icon.style.display = "none";
          };
          card.appendChild(icon);
        } catch (_) {}

        const textWrap = document.createElement("div");
        const titleEl = document.createElement("span");
        titleEl.className = "ab-web-title";
        titleEl.textContent = item.title || item.url;

        const snipEl = document.createElement("span");
        snipEl.className = "ab-web-snip";
        snipEl.textContent = item.snippet || "";

        textWrap.append(titleEl, snipEl);
        card.appendChild(textWrap);
        list.appendChild(card);
      });
      bubble.appendChild(list);
    }

    msgsEl.appendChild(bubble);
    msgsEl.scrollTop = msgsEl.scrollHeight;
  }

  function renderChips(items) {
    chipsEl.innerHTML = "";
    (items || []).forEach((label) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "ab-chip";
      btn.textContent = label;
      btn.onclick = () => sendToBalla(label);
      chipsEl.appendChild(btn);
    });
  }

  function runAction(action) {
    if (!action || !action.type) return;
    if (action.type === "add_to_cart" && typeof addToCart === "function") {
      const qty = Math.max(1, Number(action.quantity || 1));
      for (let i = 0; i < qty; i += 1) addToCart(action.product_id);
    } else if (action.type === "open_cart" && typeof openCart === "function") {
      openCart();
    } else if (action.type === "open_orders" && typeof openOrders === "function") {
      openOrders();
    } else if (action.type === "filter_category" && typeof selectCategoryByIndex === "function") {
      const idx = Array.isArray(categoryList) ? categoryList.indexOf(action.category) : 0;
      selectCategoryByIndex(idx >= 0 ? idx : 0);
    } else if (action.type === "search" && typeof loadProducts === "function") {
      const box = document.getElementById("searchInput");
      if (box) {
        box.value = action.query || "";
        loadProducts();
      }
    }
  }

  async function sendToBalla(text) {
    addMessage("user", text);
    statusEl.textContent = "Building visual card & live search...";
    try {
      const res = await fetch("/api/ask-balla", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: text,
          cart: typeof cart !== "undefined" ? cart : [],
        }),
      });
      const data = await res.json();
      addMessage("bot", data.reply || "Done!", data);
      renderChips(data.suggestions);
      runAction(data.action);
      speak(data.reply || "");
    } catch (_) {
      addMessage("bot", "Could not reach Ask Balla right now. Please try again.");
    } finally {
      statusEl.textContent = "Visual Knowledge, Web & Shopping";
    }
  }

  fab.onclick = () => {
    panel.classList.add("open");
    fab.style.display = "none";
    if (!msgsEl.childElementCount) {
      addMessage(
        "bot",
        "Hi! I'm Ask Balla +. Every question—science, history, produce nutrition, 2021-2026 market prices, or store items—displays a full visual card."
      );
      renderChips([
        "What is quantum computing?",
        "Price of bread",
        "Yearly price list all items",
        "Mango origin & calories",
      ]);
    }
  };

  closeBtn.onclick = () => {
    panel.classList.remove("open");
    fab.style.display = "inline-flex";
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
  };

  voiceToggle.onclick = () => {
    voiceEnabled = !voiceEnabled;
    voiceToggle.textContent = voiceEnabled ? "Voice: ON" : "Voice: OFF";
    if (!voiceEnabled && "speechSynthesis" in window) window.speechSynthesis.cancel();
  };

  micBtn.onclick = () => {
    if (!recognition) {
      addMessage("bot", "Voice input is supported in Chrome, Edge, and Safari. Type your request below.");
      return;
    }
    if (listening) {
      recognition.stop();
    } else {
      if ("speechSynthesis" in window) window.speechSynthesis.cancel();
      recognition.start();
    }
  };

  formEl.onsubmit = (e) => {
    e.preventDefault();
    const val = inputEl.value.trim();
    if (!val) return;
    inputEl.value = "";
    sendToBalla(val);
  };
})();
