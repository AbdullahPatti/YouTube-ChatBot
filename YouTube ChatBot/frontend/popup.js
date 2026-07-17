const DEFAULT_API_BASE = "http://127.0.0.1:8765";
const statusEl = document.getElementById("status");
const detailEl = document.getElementById("detail");

chrome.storage.sync.get({ apiBase: DEFAULT_API_BASE }, async ({ apiBase }) => {
  const base = String(apiBase || DEFAULT_API_BASE).replace(/\/+$/, "");

  try {
    const response = await fetch(`${base}/health`);
    if (!response.ok) {
      statusEl.textContent = "Backend responded with an error.";
      detailEl.textContent = "Restart the backend and try again.";
      return;
    }
  } catch {
    statusEl.textContent = "Backend is not running. Start it on port 8765.";
    detailEl.textContent = "";
    return;
  }

  const tab = await getActiveTab();
  const videoId = getYouTubeVideoId(tab && tab.url);

  if (!videoId) {
    statusEl.textContent = "Backend is running.";
    detailEl.textContent = "Open a YouTube watch page, then reopen this popup.";
    return;
  }

  try {
    const response = await fetch(`${base}/api/videos/${encodeURIComponent(videoId)}/status`);
    const payload = await response.json();

    if (response.ok && payload.available) {
      statusEl.textContent = "English captions found.";
      detailEl.textContent = "Use the Ask captions button on the YouTube page.";
      return;
    }

    statusEl.textContent = "No English captions found for this video.";
    detailEl.textContent = payload.reason || "Try a video with English captions enabled.";
  } catch {
    statusEl.textContent = "Could not check this video's captions.";
    detailEl.textContent = "Refresh the YouTube tab and make sure the backend is still running.";
  }
});

function getActiveTab() {
  return new Promise((resolve) => {
    chrome.tabs.query({ active: true, currentWindow: true }, ([tab]) => resolve(tab || null));
  });
}

function getYouTubeVideoId(url) {
  if (!url) {
    return null;
  }

  try {
    const parsed = new URL(url);
    const host = parsed.hostname.replace(/^www\./, "");

    if (host === "youtube.com" && parsed.pathname === "/watch") {
      return parsed.searchParams.get("v");
    }

    if (host === "youtu.be") {
      return parsed.pathname.slice(1) || null;
    }
  } catch {
    return null;
  }

  return null;
}
