// Homepage asks for the speed only once. This asks again every 15 seconds while the page is in view, and marks the rows of
// "Your requests" for custom.css. Their words come from requests/status.py.
setInterval(() => { if (!document.hidden) window.dispatchEvent(new Event("focus")); }, 15000);

function label() {
  for (const row of document.querySelectorAll('[data-name="Requests"] .service-container .flex-1')) {
    const status = row.lastElementChild.textContent;
    const percent = status.match(/ownloading (\d+)\s%/)?.[1];
    row.dataset.kind = percent ? "bar" : status.startsWith("!") ? "alert" : status.startsWith("Ready") ? "ready" : "";
    row.style.setProperty("--done", `${percent ?? 0}%`);
    row.target = "_self";   // like every other link here
  }
  const heading = document.querySelector(".services-group:nth-child(3) h2");
  const silent = [...document.querySelectorAll(".services-group:nth-child(3) .service:has(.bg-rose-500)")].map((app) => app.dataset.name);
  if (heading) heading.dataset.silent = silent.length ? `! No answer: ${silent.join(", ")}` : "";
  const bar = document.querySelector('meta[name="theme-color"]');   // the iPhone's status bar
  if (bar) bar.content = "#0e0f11";
}
new MutationObserver(label).observe(document.body, { childList: true, subtree: true, characterData: true, attributeFilter: ["class"] });
label();
