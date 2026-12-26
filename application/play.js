const log = document.querySelector(".log");
log.scrollTop = log.scrollHeight;
const play = document.querySelector(".play");
const tabs = document.querySelectorAll("[data-tab]");
let active;
function closePanel() {
  if (!active) return;
  const trigger = active;
  document.getElementById(trigger.getAttribute("aria-controls")).hidden = true;
  trigger.setAttribute("aria-expanded", "false");
  active = null;
  play.inert = false;
  trigger.focus();
}
for (const tab of tabs) {
  tab.addEventListener("click", () => {
    const toggleOff = active === tab;
    closePanel();
    if (toggleOff) return;
    active = tab;
    tab.setAttribute("aria-expanded", "true");
    const panel = document.getElementById(tab.getAttribute("aria-controls"));
    panel.hidden = false;
    play.inert = true;
    panel.querySelector("button").focus();
  });
}
for (const close of document.querySelectorAll(".drawer header button")) {
  close.addEventListener("click", closePanel);
}
document.addEventListener("keydown", event => {
  if (event.key === "Escape") closePanel();
});

document.querySelector(".resident-link")?.addEventListener("click", () => {
  document.querySelector('[aria-controls="panel-journal"]').click();
});
