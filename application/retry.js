// Keep the original request ID and revision until the server acknowledges them.
(() => {
  const panel = document.querySelector("#turn-recovery");
  if (!panel) return;
  const prefix = "caldris.turn." + panel.dataset.campaign + ".";
  let storage;
  try {
    storage = window.localStorage;
    if (panel.dataset.ack) storage.removeItem(prefix + panel.dataset.ack);
  } catch {
    return;
  }

  function pending() {
    return Object.keys(storage).find(key => key.startsWith(prefix));
  }
  function refresh() {
    panel.hidden = !pending();
  }
  refresh();
  window.addEventListener("pageshow", refresh);
  window.addEventListener("storage", refresh);

  document.addEventListener("submit", event => {
    if (event.target.method !== "post") return;
    const data = new FormData(event.target, event.submitter);
    if (pending()) {
      event.preventDefault();
      refresh();
      panel.querySelector("button").focus();
      return;
    }
    try {
      storage.setItem(prefix + data.get("id"), JSON.stringify(Array.from(data.entries())));
    } catch {
      // Full or unavailable storage: the standard form can still submit.
    }
  });
  panel.querySelector("button").addEventListener("click", () => {
    const key = pending();
    if (!key) return refresh();
    const form = document.createElement("form");
    form.method = "post";
    form.action = "/";
    for (const [name, value] of JSON.parse(storage.getItem(key))) {
      const field = document.createElement("input");
      field.type = "hidden";
      field.name = name;
      field.value = value;
      form.append(field);
    }
    document.body.append(form);
    form.submit();
  });
})();
