"use strict";
const $ = s => document.querySelector(s);
const token = location.hash.slice(1);
const mac = window.webkit?.messageHandlers?.folder;

// Line icons, drawn for this app on a 24 by 24 grid.
const paths = {
  phone: '<rect x="6.5" y="2.5" width="11" height="19" rx="2.5"/><path d="M10.5 18.5h3"/>',
  drive: '<path d="M3 13.5 5.6 5.8A2 2 0 0 1 7.5 4.5h9a2 2 0 0 1 1.9 1.3L21 13.5"/><rect x="3" y="13.5" width="18" height="6" rx="1.8"/><path d="M16.5 16.5h.01M13.5 16.5h.01"/>',
  chat: '<path d="M4 5.5h16v11h-8.5L7 20.5v-4H4z"/><path d="M8 9.5h8M8 12.5h5"/>',
  undo: '<path d="M4.5 9.5h10a5 5 0 0 1 0 10H9"/><path d="m8.5 5.5-4 4 4 4"/>',
  save: '<path d="M12 3.5v11m-4-4 4 4 4-4"/><path d="M4 16v3a1.5 1.5 0 0 0 1.5 1.5h13A1.5 1.5 0 0 0 20 19v-3"/>',
  restore: '<path d="M12 14.5v-11m-4 4 4-4 4 4"/><path d="M4 16v3a1.5 1.5 0 0 0 1.5 1.5h13A1.5 1.5 0 0 0 20 19v-3"/>',
  driver: '<rect x="8" y="9" width="8" height="8" rx="2"/><path d="M10 9V4.5h4V9M12 17v4"/>',
  check: '<path d="M12 3 19.5 6v5.5c0 4.6-3.1 7.8-7.5 9.5-4.4-1.7-7.5-4.9-7.5-9.5V6z"/><path d="m8.7 12 2.3 2.3 4.4-4.6"/>',
  eye: '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>',
  hide: '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/><path d="M4 20 20 4"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.7h.01"/>',
  link: '<path d="M13.5 4.5h6v6M19.5 4.5 11 13"/><path d="M17.5 14v4a1.5 1.5 0 0 1-1.5 1.5H6A1.5 1.5 0 0 1 4.5 18V8A1.5 1.5 0 0 1 6 6.5h4"/>',
  ok: '<circle cx="12" cy="12" r="9"/><path d="m8 12.3 2.8 2.7L16 9.5"/>',
  bad: '<circle cx="12" cy="12" r="9"/><path d="M12 7.5v5.5M12 16.3h.01"/>',
};
const icon = n => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths[n]}</svg>`;
const put = (el, text) => { if (el.textContent !== text) el.textContent = text; };
const setIcon = (el, n) => { if (el.dataset.n !== n) { el.dataset.n = n; el.innerHTML = icon(n); } };
const size = b => b >= 1e12 ? (b / 1e12).toFixed(1) + " TB" : b >= 1e9 ? (b / 1e9).toFixed(b < 1e10 ? 1 : 0) + " GB" : Math.max(1, Math.round(b / 1e6)) + " MB";
const when = t => new Date(t).toLocaleString([], { day: "numeric", month: "long", year: "numeric", hour: "numeric", minute: "2-digit" });

let S = null, shownQuestion = null, lost = 0;

async function api(name, body) {
  const r = await fetch("/api/" + name, body === undefined ? { headers: { "X-Token": token } }
    : { method: "POST", headers: { "X-Token": token }, body: JSON.stringify(body) });
  const d = await r.json();
  if (d.error) { toast(d.error); throw new Error(d.error); }
  return d;
}
const act = (name, body = {}) => api(name, body).then(refresh, () => {});
let toastTimer;
function toast(text) {
  put($("#toast"), text); $("#toast").hidden = false;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => $("#toast").hidden = true, 9000);
}

/* ---- dialogs: resolves to the form's data, or null when dismissed */
function dialog({ title, build, yes, no = "Cancel", check }) {
  return new Promise(done => {
    const d = $("#dlg"), f = d.querySelector("form"), [bNo, bYes] = f.querySelectorAll(".buttons button");
    const body = f.querySelector(".body"), err = f.querySelector(".err");
    put(f.querySelector("h2"), title); body.replaceChildren(...build()); put(err, "");
    put(bYes, yes); put(bNo, no); bNo.hidden = !no;
    let out = null;
    f.onsubmit = e => {
      e.preventDefault();
      const v = Object.fromEntries(new FormData(f)), bad = check?.(v);
      if (bad) return put(err, bad);
      out = v; d.close();
    };
    bNo.onclick = () => d.close();
    d.onclose = () => { body.replaceChildren(); done(out); };
    d.showModal();
    (body.querySelector("input[type=password]") || bYes).focus();
  });
}
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const text = t => el("p", { textContent: t });
let fieldId = 0;
function password(name, label) {   // with a button that shows or hides what was typed
  const input = el("input", { type: "password", name, id: `f${++fieldId}`, autocomplete: "off", spellcheck: false });
  input.autocapitalize = "off";
  const b = el("button", { type: "button", className: "eye" });
  const draw = () => {
    const hidden = input.type === "password";
    b.innerHTML = icon(hidden ? "eye" : "hide"); b.append(hidden ? "Show" : "Hide");
    b.setAttribute("aria-label", `${hidden ? "Show" : "Hide"}: ${label}`);
  };
  b.onclick = () => { input.type = input.type === "password" ? "text" : "password"; draw(); input.focus(); };
  draw();
  return el("div", { className: "field" }, el("label", { htmlFor: input.id, textContent: label }), el("div", { className: "secret" }, input, b));
}
const pick = (type, name, value, label, small, checked = false) =>
  el("label", { className: "pick" }, el("input", { type, name, value, checked }), el("span", {}, label, el("small", { textContent: small })));

async function startBackup() {
  const keep = pick("checkbox", "keep", "1", "Keep the full iPhone copy", "Makes the next backup faster, but uses as much space as the iPhone's data.", S.keep);
  let v;
  if (S.phone.encrypted) {
    v = await dialog({
      title: "Back up WhatsApp", yes: "Start backup", check: v => v.password ? "" : "Enter the backup password.",
      build: () => [text("This iPhone already has a backup password. Enter it so the WhatsApp data can be separated."), password("password", "Backup password"), keep],
    });
    if (v) act("backup", { password: v.password, keep: !!v.keep });
  } else {
    v = await dialog({
      title: "Protect this backup", yes: "Start backup",
      build: () => {
        const p = el("div", {}, password("p1", "New backup password"), password("p2", "Type it again"),
          text("Write it down. Nobody can open the backup without it. It stays set on the iPhone and applies to Finder and iTunes backups too."));
        p.style.display = "grid"; p.style.gap = "12px";
        const a = pick("radio", "protect", "yes", "Use a password (recommended)", "The chats cannot be read by someone who finds the drive.", true);
        const b = pick("radio", "protect", "no", "No password", "Anyone who can open this location can read the chats.");
        a.onchange = b.onchange = () => { p.hidden = !a.querySelector("input").checked; };
        return [a, p, b, keep];
      },
      check: v => v.protect === "no" ? "" : v.p1.length < 4 ? "Use at least 4 characters." : v.p1 !== v.p2 ? "The two passwords are different." : "",
    });
    if (v) act("backup", { new_password: v.protect === "yes" ? v.p1 : "", keep: !!v.keep });
  }
}

const step = (title, where, why) => el("li", {}, el("b", { textContent: title }), el("span", { textContent: where }), el("small", { textContent: why }));
async function startRestore(b) {
  const ok = await dialog({
    title: "Get the iPhone ready", yes: "These are done",
    build: () => [el("ol", { className: "steps" },
      step("Install WhatsApp", "Get it from the App Store on the iPhone.", "The chats need the app to be there. If they are from WhatsApp Business, install that app."),
      step("Turn off Stolen Device Protection", "Settings > Face ID & Passcode > Stolen Device Protection",
        "Why: away from familiar places such as home or work, it can make you wait an hour before Find My can be turned off."),
      step("Turn off Find My iPhone", "Settings > your name > Find My > Find My iPhone",
        "Why: iOS refuses every restore while it is on, so that a thief cannot overwrite a stolen iPhone.")),
      text("Turn both on again after the restore. They protect the iPhone if it is lost or stolen.")],
  });
  if (!ok) return;
  const v = await dialog({
    title: "Restore this backup", yes: "Continue",
    build: () => [text(`${when(b.created)}, from ${b.device}.`),
      pick("radio", "chats", "no", "The iPhone is new or was just erased", "WhatsApp is installed but has no chats yet."),
      pick("radio", "chats", "yes", "The iPhone has WhatsApp chats now", "They are saved first, so you can go back to them. This takes longer."),
      ...(b.encrypted ? [password("password", "Password of this backup")] : []),
      pick("checkbox", "check", "1", "Check every file first", "Finds damage before anything is changed. Slow on some drives.", true)],
    check: v => !v.chats ? "Say whether the iPhone has WhatsApp chats now." : b.encrypted && !v.password ? "Enter the password of this backup." : "",
  });
  if (v) act("restore", { name: b.name, has_chats: v.chats === "yes", password: v.password || "", check: !!v.check });
}

async function startVerify(b) {
  const v = !b.encrypted ? {} : await dialog({
    title: "Check this backup", yes: "Check", check: v => v.password ? "" : "Enter the password of this backup.",
    build: () => [text("Reads every file and opens the saved chats. The iPhone is not needed."), password("password", "Password of this backup")],
  });
  if (v) act("verify", { name: b.name, password: v.password || "" });
}

async function chooseFolder() {
  if (mac) mac.postMessage("choose"); else act("choose");
}
window.folderChosen = path => act("folder", { path });   // called by the Mac window

/* ---- drawing */
function tile(id, look, ic, title, detail, button, onclick) {
  const t = $(id), b = t.querySelector("button");
  t.className = "tile " + look; setIcon(t.querySelector(".ic"), ic);
  put(t.querySelector("h2"), title); put(t.querySelector("p"), detail);
  t.querySelector("h2").title = title;
  b.hidden = !button; if (button) put(b, button); b.onclick = onclick;
}

function damagedItem(b) {   // no Check or Restore: both need the details
  const ic = el("span", { className: "ic bad" }); setIcon(ic, "bad");
  return el("li", {}, ic, el("div", {}, el("b", { textContent: b.created ? when(b.created) : b.name }),
    text("Damaged: the details of this backup (snapshot.json) cannot be read, so it cannot be checked or restored. Nothing was deleted, and your other backups are not affected.")));
}

function drawHome() {
  const p = S.phone, loc = S.location;
  if (!S.driver) tile("#phone", "warn", "driver", "iPhone driver needed", "Windows needs Apple's driver to see the iPhone.", "Install", installDriver);
  else {
    const [look, title, detail, button] = {
      none: ["idle", "No iPhone connected", "Connect it with a USB cable and unlock it."],
      many: ["warn", "Several devices connected", "Leave only one iPhone connected."],
      trust: ["warn", "Tap Trust on the iPhone", "Unlock it, tap Trust and enter the passcode."],
      denied: ["warn", "The iPhone was not trusted", "Try again, then tap Trust on the iPhone.", "Try again"],
      locked: ["warn", "Unlock the iPhone", "Enter the passcode on the iPhone."],
      error: ["warn", "The iPhone cannot be checked", p.text || "Disconnect it and connect it again."],
      ready: ["", p.name, `Connected, iOS ${p.ios}`],
    }[p.state];
    tile("#phone", look, "phone", title, detail, button, () => act("pair"));
  }
  if (!loc) tile("#place", "idle", "drive", "No backup location", "Choose a folder or an external drive.", "Choose", chooseFolder);
  else if (!loc.ok) tile("#place", "warn", "drive", "Location not available", `Connect the drive: ${loc.path}`, "Change", chooseFolder);
  else tile("#place", "", "drive", loc.path.split(/[\\/]/).filter(Boolean).pop() || loc.path, `${size(loc.free)} free`, "Change", chooseFolder);
  $("#place h2").title = loc?.path || "";

  const ready = S.driver && p.state === "ready", ok = loc?.ok;
  $("#backup").disabled = !(ready && ok);
  put($("#backup-why"), !S.driver ? "Install the iPhone driver first." : !ready && !ok ? "Connect the iPhone and choose a backup location first."
    : !ready ? "Connect the iPhone first." : !ok ? "Choose a backup location first."
      : "The iPhone is copied first, then only the WhatsApp data is kept.");
  $("#reveal").hidden = !ok;

  const key = JSON.stringify([S.backups, ready]);
  if ($("#list").dataset.key !== key) {
    $("#list").dataset.key = key;
    $("#list").replaceChildren(...S.backups.map(b => {
      if (b.damaged) return damagedItem(b);
      const ic = el("span", { className: "ic" }); setIcon(ic, b.label === "before-restore" ? "undo" : "chat");
      const c = b.counts, bits = [c && `${c.chats.toLocaleString()} chats`, c && `${c.messages.toLocaleString()} messages`, size(b.bytes), b.device,
        b.label === "before-restore" && "saved before a restore", !b.encrypted && "no password"].filter(Boolean);
      const check = el("button", { className: "plain", textContent: "Check", onclick: () => startVerify(b) });
      const go = el("button", { className: "plain", onclick: () => startRestore(b), disabled: !ready });
      go.innerHTML = icon("restore"); go.append("Restore");
      if (!ready) go.title = "Connect the iPhone first";
      return el("li", {}, ic, el("div", {}, el("b", { textContent: when(b.created) }), text(bits.join(", "))), check, go);
    }));
  }
  $("#empty").hidden = S.backups.length > 0;
  put($("#empty"), ok ? "None here yet. Your first backup will appear in this list." : "Choose a backup location to see its backups.");
}

async function installDriver() {
  const v = await dialog({ title: "Install Apple's iPhone driver?", yes: "Install", build: () => [
    text("The app downloads Apple Mobile Device Support (about 40 MB) from Apple's own server and checks that it is the genuine file."),
    text("Windows will then ask for permission. Choose Yes.")] });
  if (v) act("driver");
}

window.showAbout = async () => {   // also called by the Mac menu
  if ($("#dlg").open) return;
  const link = el("button", { type: "button", className: "plain", onclick: () => act("github") });
  link.innerHTML = icon("link"); link.append("github.com/prabhatdash");
  await dialog({ title: "About", yes: "Close", no: "", build: () => [
    el("div", { className: "author" }, el("img", { src: "author.png", alt: "Photo of Prabhat Das", width: 84, height: 84 }),
      el("div", {}, el("small", { textContent: "Developed by" }), el("b", { textContent: "Prabhat Das" }), link)),
    text(`Chat Backup for iPhone, version ${S?.version || ""}. Free, without warranty. Use it only for your own iPhone, or with the owner's permission.`),
    text("Not made by or connected with WhatsApp or Apple. Includes open source programs; their licenses are installed with the app.")] });
};

const taskIcon = { backup: "save", restore: "restore", verify: "check", driver: "driver" };
function drawTask(j) {
  const run = j.state === "running", failed = j.state === "failed";
  setIcon($("#t-icon"), run ? taskIcon[j.kind] : j.state === "done" ? "ok" : "bad");
  $("#t-icon").classList.toggle("bad", failed);
  put($("#t-title"), run ? j.title : j.result.title || ""); put($("#t-detail"), run ? j.detail : j.result.text || "");
  const bar = $("#t-bar"), f = j.fraction, pc = f === null ? null : Math.floor(f * 100);
  bar.hidden = $("#t-num").hidden = $("#t-hint").hidden = !run;
  bar.classList.toggle("wait", f === null); bar.firstElementChild.style.width = f === null ? "" : f * 100 + "%";
  if (pc === null) bar.removeAttribute("aria-valuenow"); else bar.setAttribute("aria-valuenow", pc);
  const m = Math.floor(j.seconds / 60), t = m < 1 ? "less than a minute" : m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${m % 60} min`;
  $("#t-pc").hidden = !run; put($("#t-pc"), pc === null ? "" : pc + "%");
  put($("#t-num"), `Running for ${t}`);
  put($("#t-hint"), j.hint);
  if ($("#t-notes").children.length !== j.notes.length) $("#t-notes").replaceChildren(...j.notes.map(n => el("li", { textContent: n })));
  const b = $("#t-button"); b.className = run ? "plain" : "primary"; put(b, run ? "Stop" : "Done");
  b.onclick = run ? stopTask : () => act("dismiss");

  const q = j.question, d = $("#dlg");
  if (q && q.id !== shownQuestion && !d.open) {
    shownQuestion = q.id;
    const pw = q.kind === "password";
    dialog({ title: pw ? "Backup password" : "Before you continue", yes: "Continue", no: "Stop", check: v => pw && !v.password ? "Enter the password." : "",
      build: () => [text(q.text), ...(pw ? [password("password", "Password")] : [])],
    }).then(v => v ? act("answer", { id: q.id, value: pw ? v.password : true }) : act("cancel"));
  }
}
async function stopTask() {
  const risky = S.job.kind === "restore" && S.job.title.startsWith("Restoring");
  const v = await dialog({ title: risky ? "Stop the restore?" : "Stop now?", yes: "Stop", no: "Keep going", build: () => [text(
    risky ? "The iPhone may be left with some of the chats missing. You would need to restore again."
      : S.job.kind === "backup" ? "Files already copied are kept, so the next backup can continue from them." : "Nothing on the iPhone has been changed.")] });
  if (v) act("cancel");
}

async function refresh() {
  try { S = await api("state"); lost = 0; }
  catch { if (++lost === 4) toast("The app stopped responding. Close this window and open the app again."); return; }
  $("#home").hidden = !!S.job; $("#task").hidden = !S.job;
  S.job ? drawTask(S.job) : drawHome();
}
$("#backup").innerHTML = icon("save"); $("#backup").append("Back up now"); $("#backup").onclick = startBackup;
$("#reveal").textContent = navigator.userAgent.includes("Windows") ? "Show in File Explorer" : "Show in Finder";
$("#about").innerHTML = icon("info"); $("#about").append("About"); $("#about").onclick = window.showAbout;
$("#reveal").onclick = () => act("reveal");
document.addEventListener("contextmenu", e => e.target.matches("input") || e.preventDefault());
(async function loop() { await refresh(); setTimeout(loop, 1200); })();
