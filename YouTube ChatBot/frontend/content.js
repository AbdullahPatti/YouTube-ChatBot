(function () {
  const ROOT_ID = "yt-caption-chat-root";
  const DEFAULT_API_BASE = "http://127.0.0.1:8765";

  const state = {
    apiBase: DEFAULT_API_BASE,
    currentVideoId: null,
    available: false,
    checking: false,
    messages: [],
    root: null,
    panel: null,
    fab: null,
    status: null,
    messagesEl: null,
    form: null,
    input: null,
    submit: null,
  };

  function getVideoId() {
    try {
      const url = new URL(window.location.href);
      return url.pathname === "/watch" ? url.searchParams.get("v") : null;
    } catch {
      return null;
    }
  }

  function getApiBase() {
    return new Promise((resolve) => {
      if (!chrome.storage || !chrome.storage.sync) {
        resolve(DEFAULT_API_BASE);
        return;
      }
      chrome.storage.sync.get({ apiBase: DEFAULT_API_BASE }, (items) => {
        resolve(String(items.apiBase || DEFAULT_API_BASE).replace(/\/+$/, ""));
      });
    });
  }

  function ensureRoot() {
    if (state.root) {
      return;
    }

    const root = document.createElement("div");
    root.id = ROOT_ID;
    root.className = "ytcc-hidden";
    root.innerHTML = `
      <button class="ytcc-fab" type="button" title="Ask about this video">Ask captions</button>
      <section class="ytcc-panel ytcc-hidden" role="dialog" aria-label="YouTube caption chat">
        <header class="ytcc-header">
          <div class="ytcc-title">
            <strong>Caption Chat</strong>
            <span>Ask about this video's English captions</span>
          </div>
          <button class="ytcc-icon-button" type="button" title="Close" aria-label="Close">&times;</button>
        </header>
        <div class="ytcc-status">Checking captions...</div>
        <div class="ytcc-messages" aria-live="polite"></div>
        <form class="ytcc-form">
          <textarea class="ytcc-input" rows="3" maxlength="1200" placeholder="Ask a question about the video"></textarea>
          <button class="ytcc-submit" type="submit">Send</button>
        </form>
      </section>
    `;

    document.documentElement.appendChild(root);
    state.root = root;
    state.fab = root.querySelector(".ytcc-fab");
    state.panel = root.querySelector(".ytcc-panel");
    state.status = root.querySelector(".ytcc-status");
    state.messagesEl = root.querySelector(".ytcc-messages");
    state.form = root.querySelector(".ytcc-form");
    state.input = root.querySelector(".ytcc-input");
    state.submit = root.querySelector(".ytcc-submit");

    state.fab.addEventListener("click", openPanel);
    root.querySelector(".ytcc-icon-button").addEventListener("click", closePanel);
    state.form.addEventListener("submit", submitQuestion);
    state.input.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        state.form.requestSubmit();
      }
    });
  }

  function openPanel() {
    state.panel.classList.remove("ytcc-hidden");
    state.fab.classList.add("ytcc-hidden");
    state.input.focus();
    scrollMessages();
  }

  function closePanel() {
    state.panel.classList.add("ytcc-hidden");
    if (state.available) {
      state.fab.classList.remove("ytcc-hidden");
    }
  }

  function showAvailable(status) {
    ensureRoot();
    state.available = true;
    state.root.classList.remove("ytcc-hidden");
    state.fab.classList.remove("ytcc-hidden");
    state.status.textContent = `${status.chunkCount} caption sections loaded`;
    if (!state.messages.length) {
      addMessage(
        "assistant",
        "English captions are available. Ask a question or request a summary."
      );
    }
  }

  function hideUnavailable() {
    ensureRoot();
    state.available = false;
    state.root.classList.add("ytcc-hidden");
    state.panel.classList.add("ytcc-hidden");
    state.messages = [];
    renderMessages();
  }

  async function checkVideo() {
    const videoId = getVideoId();
    if (!videoId) {
      state.currentVideoId = null;
      hideUnavailable();
      return;
    }

    if (videoId === state.currentVideoId || state.checking) {
      return;
    }

    ensureRoot();
    state.checking = true;
    state.currentVideoId = videoId;
    state.messages = [];
    renderMessages();
    state.root.classList.add("ytcc-hidden");

    try {
      state.apiBase = await getApiBase();
      const response = await fetch(`${state.apiBase}/api/videos/${encodeURIComponent(videoId)}/status`);
      if (!response.ok) {
        throw new Error(`Backend returned ${response.status}`);
      }
      const status = await response.json();
      if (status.available) {
        showAvailable(status);
      } else {
        hideUnavailable();
      }
    } catch (error) {
      hideUnavailable();
      console.debug("YouTube Caption Chat is unavailable:", error);
    } finally {
      state.checking = false;
    }
  }

  function addMessage(role, content, sources) {
    state.messages.push({ role, content, sources: sources || [] });
    renderMessages();
  }

  function renderMessages() {
    if (!state.messagesEl) {
      return;
    }

    state.messagesEl.textContent = "";
    for (const message of state.messages) {
      const messageEl = document.createElement("div");
      messageEl.className = `ytcc-message ytcc-message-${message.role}`;
      messageEl.textContent = message.content;

      if (message.sources && message.sources.length) {
        const sources = document.createElement("div");
        sources.className = "ytcc-sources";
        for (const source of message.sources) {
          const link = document.createElement("a");
          link.className = "ytcc-source";
          link.href = `https://www.youtube.com/watch?v=${encodeURIComponent(state.currentVideoId)}&t=${source.start}s`;
          link.textContent = `${source.label} - ${source.text}`;
          sources.appendChild(link);
        }
        messageEl.appendChild(sources);
      }

      state.messagesEl.appendChild(messageEl);
    }
    scrollMessages();
  }

  function scrollMessages() {
    if (state.messagesEl) {
      state.messagesEl.scrollTop = state.messagesEl.scrollHeight;
    }
  }

  async function submitQuestion(event) {
    event.preventDefault();
    const question = state.input.value.trim();
    if (!question || !state.currentVideoId) {
      return;
    }

    addMessage("user", question);
    state.input.value = "";
    setLoading(true);

    try {
      const history = state.messages
        .filter((message) => message.role === "user" || message.role === "assistant")
        .slice(-8)
        .map((message) => ({ role: message.role, content: message.content }));

      const response = await fetch(`${state.apiBase}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          videoId: state.currentVideoId,
          question,
          history,
        }),
      });

      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.detail || `Backend returned ${response.status}`);
      }

      addMessage("assistant", payload.answer, payload.sources || []);
    } catch (error) {
      addMessage(
        "error",
        `Could not answer this question. ${error.message || "Check that the local backend is running."}`
      );
    } finally {
      setLoading(false);
    }
  }

  function setLoading(isLoading) {
    state.submit.disabled = isLoading;
    state.input.disabled = isLoading;
    state.submit.textContent = isLoading ? "Thinking..." : "Send";
  }

  function startNavigationWatcher() {
    let lastUrl = window.location.href;
    setInterval(() => {
      if (window.location.href !== lastUrl) {
        lastUrl = window.location.href;
        window.setTimeout(checkVideo, 400);
      }
    }, 800);

    window.addEventListener("yt-navigate-finish", () => window.setTimeout(checkVideo, 400));
    window.addEventListener("popstate", () => window.setTimeout(checkVideo, 400));
  }

  ensureRoot();
  startNavigationWatcher();
  checkVideo();
})();
