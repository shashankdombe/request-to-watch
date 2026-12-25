// Homepage reads its download widgets only once and shows progress as a bar. This asks again every 15 seconds
// while the page is in view, and gives custom.css the percent, the time left and the names of silent apps as text.
setInterval(() => { if (!document.hidden) window.dispatchEvent(new Event("focus")); }, 15000);

const WORDS = {
  queued: "Waiting for its turn", paused: "Paused", delay: "Waiting for its turn", warning: "Stuck for now",
  downloadClientUnavailable: "qBittorrent is not answering", failed: "Failed", "failed pending": "Failed",
  completed: "Adding to the library", "import pending": "Adding to the library", importing: "Adding to the library",
  "import blocked": "Downloaded, import it by hand (see docs/MAINTENANCE.md)",
};

function timeLeft(text) {   // "00:48:12", or "1.02:03:04" from one day up
  if (!text) return "Time left not known yet";
  if (text.includes(".")) return "More than a day left";
  const [hours, minutes] = text.split(":").map(Number);
  if (hours) return `${hours} h ${minutes} min left`;
  return minutes ? `${minutes} min left` : "Less than a minute left";
}

function label() {
  for (const row of document.querySelectorAll('[data-name="Films"] .service-card > .h-5, [data-name="Shows"] .service-card > .h-5')) {
    const [state, time] = row.lastElementChild.textContent.split(" - ");
    const percent = Math.floor(parseFloat(row.firstElementChild.style.width));
    row.dataset.percent = `${percent}%`;
    // Radarr and Sonarr count once a minute; in the first minute their time left is far off
    row.lastElementChild.dataset.text = state !== "downloading" ? (WORDS[state] ?? state) : percent ? timeLeft(time) : "Just started";
  }
  const heading = document.querySelector(".services-group:nth-child(3) h2");
  const silent = [...document.querySelectorAll(".services-group:nth-child(3) .service:has(.bg-rose-500)")].map((app) => app.dataset.name);
  if (heading) heading.dataset.silent = silent.length ? `! No answer: ${silent.join(", ")}` : "";
  const bar = document.querySelector('meta[name="theme-color"]');   // the iPhone's status bar
  if (bar) bar.content = "#0e0f11";
}
new MutationObserver(label).observe(document.body, { childList: true, subtree: true, characterData: true, attributeFilter: ["style", "class"] });
label();
