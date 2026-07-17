const DEFAULT_API_BASE = "http://127.0.0.1:8765";
const form = document.getElementById("settings-form");
const input = document.getElementById("api-base");
const saved = document.getElementById("saved");

chrome.storage.sync.get({ apiBase: DEFAULT_API_BASE }, ({ apiBase }) => {
  input.value = apiBase || DEFAULT_API_BASE;
});

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const apiBase = input.value.trim().replace(/\/+$/, "");
  chrome.storage.sync.set({ apiBase }, () => {
    saved.textContent = "Saved.";
    window.setTimeout(() => {
      saved.textContent = "";
    }, 1800);
  });
});
