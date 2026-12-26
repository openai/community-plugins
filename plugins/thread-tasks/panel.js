// The host supplies the current thread on each call. No thread IDs in UI state.
const main = document.querySelector("main");
const statusBar = document.createElement("div");
const notice = document.createElement("span");
statusBar.className = "connection";
notice.setAttribute("role", "status");
const retry = document.createElement("button");
retry.textContent = "Retry";
retry.hidden = true;
retry.onclick = () => ready ? sync() : connect();
statusBar.append(notice, retry);
main.before(statusBar);
main.textContent = "";
notice.textContent = "Loading tasks…";

let serial = 0, revision = "", busy = false, ready = false, stopped = false, timer;
const queue = new Map();
const toast = document.createElement("aside");
toast.hidden = true;
toast.setAttribute("aria-live", "polite");
document.body.append(toast);
let expiry;
function offerUndo(change) {
  clearTimeout(expiry);
  const title = document.createElement("span");
  const undo = document.createElement("button");
  title.textContent = change.done ? "Task completed" : "Task reopened";
  undo.textContent = "Undo";
  undo.onclick = () => {
    toast.hidden = true;
    sync({id: change.id, version: change.version + 1});
  };
  toast.replaceChildren(title, undo);
  toast.hidden = false;
  expiry = setTimeout(() => { if (!toast.matches(":focus-within,:hover")) toast.hidden = true; }, 8000);
}

function connectionError(text) {
  retry.hidden = false;
  notice.textContent = text;
}
const pending = new Map();
const send = data => window.parent.postMessage({jsonrpc: "2.0", ...data}, "*");
const find = document.querySelector("#find");
const query = document.querySelector("#query");
const noMatch = document.querySelector("#no-match");
const selected = () => document.querySelector("input[name=filter]:checked").id;
const saved = new Map();
function theme(context) {
  if (["dark", "light"].includes(context?.theme)) document.documentElement.style.colorScheme = context.theme;
}

// Keep the original folds when switching back from a search or a filtered view.
function filterTasks() {
  const term = query.value.trim().toLocaleLowerCase();
  const mode = selected();
  let found = 0;
  for (const group of main.querySelectorAll(".group")) {
    const head = group.querySelector("summary");
    const key = head.dataset.group;
    const rows = [...group.querySelectorAll(".task")];
    const matches = rows.filter(row => {
      const closed = row.matches(".done,.dropped");
      row.hidden = !!term && ![...row.querySelectorAll("b,p,small")].some(el =>
        el.textContent.toLocaleLowerCase().includes(term));
      return !row.hidden && (mode === "all" || closed === (mode === "closed"));
    });
    group.hidden = !matches.length;
    found += matches.length;
    if (term || mode !== "all") {
      if (!saved.has(key)) saved.set(key, group.open);
      group.open = true;
    } else if (saved.has(key)) {
      group.open = saved.get(key);
      saved.delete(key);
    }
    head.querySelector(".topic").textContent = matches[0]?.querySelector("b").textContent || "";
    const closed = matches.filter(row => row.matches(".done,.dropped")).length;
    head.querySelector(".subtotal").textContent = mode === "all" ? closed + " / " + matches.length : matches.length;
  }
  const earlier = main.querySelector("h3");
  if (earlier) earlier.hidden = !main.querySelector("h3 ~ .group:not([hidden])");
  noMatch.classList.toggle("visible", !!term && !found);
}

find.hidden = false;
find.onclick = () => {
  query.hidden = !query.hidden;
  find.setAttribute("aria-expanded", String(!query.hidden));
  if (query.hidden) {
    query.value = "";
    filterTasks();
    find.focus();
  } else query.focus();
};
query.oninput = filterTasks;
query.onkeydown = event => {
  if (event.key === "Escape") {
    event.preventDefault();
    find.click();
  }
};
document.querySelector(".filters").onchange = () => {
  filterTasks();
  window.scrollTo(0, 0);
};

function request(method, params) {
  const id = ++serial;
  return new Promise((resolve, reject) => {
    const timeout = setTimeout(() => {
      pending.delete(id);
      reject();
    }, 12000);
    pending.set(id, message => {
      clearTimeout(timeout);
      pending.delete(id);
      if (message.error) reject();
      else resolve(message.result);
    });
    send({id, method, params});
  });
}

function draw(result) {
  retry.hidden = true;
  if (result?._meta?.["thread-tasks/unchanged"]) {
    notice.textContent = "";
    return;
  }
  const view = result?._meta?.["thread-tasks/view"];
  if (!view) {
    connectionError(result?.content?.[0]?.text || "Could not reach Thread Tasks.");
    return;
  }
  notice.textContent = "";
  if (view.revision === revision) return;
  const key = summary => summary.dataset.group ? "group" + summary.dataset.group : "task" + summary.dataset.task;
  const open = new Map([...main.querySelectorAll("summary")].map(s => [key(s), s.parentNode.open]));
  const previous = main.querySelector("[data-group]");
  const keepHistory = previous?.parentNode.querySelector(".task[open]");
  const focus = document.activeElement.closest("summary");
  const buttonFocused = document.activeElement.matches("button");
  document.querySelector("h1 span").textContent = view.count;
  document.querySelector("progress").value = view.progress;
  // Only the escaped, server-rendered fragment from Thread Tasks goes here.
  main.innerHTML = view.groups;
  if (previous && !keepHistory && key(previous) !== key(main.querySelector("[data-group]") || previous)) {
    open.delete(key(previous));
    saved.delete(previous.dataset.group);
  }
  for (const s of main.querySelectorAll("summary")) {
    if (open.has(key(s))) s.parentNode.open = open.get(key(s));
    if (s.dataset.task) {
      const done = s.parentNode.matches(".done,.dropped");
      const button = document.createElement("button");
      button.type = "button";
      button.title = done ? "Reopen" : "Mark complete";
      const label = s.querySelector("b").textContent;
      s.setAttribute("aria-label", s.title + " — " + label);
      button.setAttribute("aria-label", button.title + " — " + label);
      const icon = s.querySelector("i");
      icon.replaceWith(button);
      button.append(icon);
      button.onclick = event => {
        event.preventDefault();
        sync({id: Number(s.dataset.task), version: Number(s.dataset.version), done: !done});
      };
    }
    if (focus && key(focus) === key(s)) {
      (buttonFocused ? s.querySelector("button") : s)
        .focus({preventScroll: true});
    }
  }
  filterTasks();
  revision = view.revision;
}

async function sync(change) {
  if (!ready || (!change && document.hidden)) return;
  if (busy) {
    if (change) queue.set(change.id, change);
    return;
  }
  busy = true;
  const first = !revision;
  const name = !change ? "refresh_tasks" : "done" in change ? "set_task" : "undo_tick";
  try {
    const result = await request("tools/call", {name, arguments: change || {revision}});
    if (stopped) return;
    draw(result);
    if (name === "set_task" && result?._meta?.["thread-tasks/view"]) offerUndo(change);
  } catch {
    connectionError(change ? "Could not confirm the change. Refresh the list." : "Could not reach Thread Tasks.");
  } finally {
    busy = false;
    const next = queue.values().next().value;
    if (next) {
      queue.delete(next.id);
      sync(next);
    } else if (first && revision) {
      // Acknowledge the first rendered revision, never an unmounted view.
      requestAnimationFrame(() => sync());
    }
  }
}

window.addEventListener("message", ({source, data}) => {
  if (source !== window.parent || data?.jsonrpc !== "2.0") return;
  if (!data.method) pending.get(data.id)?.(data);
  if (data.method === "ui/notifications/host-context-changed") theme(data.params);
  if (data.method === "ui/notifications/tool-result" && !revision) draw(data.params);
  if (data.method === "ui/resource-teardown") {
    stopped = true;
    ready = false;
    queue.clear();
    clearTimeout(expiry);
    clearInterval(timer);
    send({id: data.id, result: {}});
  }
});

async function connect() {
  retry.hidden = true;
  notice.textContent = "Loading tasks…";
  try {
    const host = await request("ui/initialize", {
      appInfo: {name: "thread-tasks", version: "@version"},
      appCapabilities: {availableDisplayModes: ["fullscreen"]},
      protocolVersion: "2026-01-26"
    });
    if (stopped) return;
    theme(host?.hostContext);
    ready = true;
    send({method: "ui/notifications/initialized", params: {}});
    sync();
    timer = setInterval(() => sync(), 6000);
    document.addEventListener("visibilitychange", () => sync());
  } catch {
    connectionError("Could not connect the panel.");
  }
}
connect();
