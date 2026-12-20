const $ = (id) => document.getElementById(id),
  canvas = $("map"),
  ctx = canvas.getContext("2d");
let config,
  points = [],
  kind = "Air",
  undo = [],
  plans = [],
  choice = 0,
  stamp = 0,
  frame = null,
  source = "",
  lastSave,
  toast,
  mediaURL;
const colors = ["#89cdff", "#ffab7a", "#e6abff", "#efdc99"];
function notify(t) {
  $("notice").textContent = t;
  $("notice").hidden = false;
  clearTimeout(toast);
  toast = setTimeout(() => ($("notice").hidden = true), 5500);
}
window.onunhandledrejection = (e) => notify(e.reason.message);
async function api(path, data = {}) {
  const res = await fetch("/" + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  const r = await res.json();
  if (!res.ok) throw Error(r.error || "Request failed");
  return r;
}
function button(parent, text, fn) {
  const el = document.createElement("button");
  el.textContent = text;
  el.onclick = fn;
  $(parent).append(el);
  return el;
}
function draw() {
  const c = ctx;
  c.fillStyle = "#101e2b";
  c.fillRect(0, 0, 960, 540);
  if (frame) c.drawImage(frame, 0, 0, 960, 540);
  else {
    c.save();
    c.translate(480, 255);
    c.scale(1, 0.56);
    c.rotate(Math.PI / 4);
    for (let x = -13; x < 13; x++)
      for (let y = -13; y < 13; y++) {
        c.fillStyle =
          Math.max(Math.abs(x + 0.5), Math.abs(y + 0.5)) < 9
            ? (x + y) % 2
              ? "#204b48"
              : "#204644"
            : "#172f36";
        c.fillRect(x * 31, y * 31, 30, 30);
      }
    c.restore();
  }
  c.textAlign = "center";
  c.textBaseline = "middle";
  c.font = "bold 18px monospace";
  for (const [key, [x, y]] of Object.entries(config.edges)) {
    const active = plans[choice]?.lane === key;
    c.fillStyle = active ? "#a3f3c7" : "#101724d9";
    c.fillRect(x * 960 - 27, y * 540 - 17, 54, 34);
    c.fillStyle = active ? "#112c27" : "#becada";
    c.fillText(key, x * 960, y * 540);
  }
  for (let [k, x, y] of points) {
    x *= 960;
    y *= 540;
    c.fillStyle = colors[config.kinds.indexOf(k)];
    c.strokeStyle = "#132033";
    c.lineWidth = 3;
    c.beginPath();
    c.arc(x, y, 16, 0, Math.PI * 2);
    c.fill();
    c.stroke();
    c.fillStyle = "#122335";
    c.fillText(k[0], x, y);
  }
}
function label(army) {
  return army
    .map((n, i) => (n ? n + " × " + config.units[i] : ""))
    .filter(Boolean)
    .join("  ·  ");
}
function select(i) {
  choice = i;
  draw();
  Array.from($("plans").children).forEach((b, j) =>
    b.classList.toggle("active", i === j),
  );
  $("basis").textContent = plans[i].support
    ? "Ranking uses similar recorded attacks and layout rules."
    : "Layout rules only. No close match in your records.";
}
function inputs() {
  return {
    n: +$("n").value,
    allowed: Array.from(
      $("allowed").querySelectorAll("input"),
      (e) => e.checked,
    ),
    points,
  };
}
async function rank() {
  const seq = ++stamp;
  plans = [];
  draw();
  $("export").disabled = true;
  $("plans").replaceChildren();
  $("basis").textContent = "";
  if (!points.some((p) => p[0] !== "Wall")) {
    $("basis").textContent = "Mark a defense to see the suggested attacks.";
    return;
  }
  const data = await api("rank", inputs());
  if (seq !== stamp) return;
  plans = data.plans;
  plans.forEach((p, i) => {
    const el = button("plans", "", () => select(i)),
      side = document.createElement("b");
    side.textContent = p.lane;
    el.append(side, label(p.army));
  });
  select(0);
  $("export").disabled = false;
}
function load(img, src, marks = []) {
  source = src;
  frame = img;
  undo = [];
  points = marks;
  $("detect").disabled = $("teach").disabled = !frame;
  if (frame) $("demo").value = "file";
  $("save").disabled = !frame;
  $("result").value = "";
  $("counts")
    .querySelectorAll("input")
    .forEach((el) => (el.value = 0));
  rank();
}
function replace(next) {
  undo.push(points);
  points = next;
  rank();
}
canvas.onclick = (e) => {
  const r = canvas.getBoundingClientRect(),
    x = (e.clientX - r.left) / r.width,
    y = (e.clientY - r.top) / r.height;
  const hit = points.findIndex(
    ([_, a, b]) => Math.hypot((x - a) * 960, (y - b) * 540) < 20,
  );
  if (hit >= 0) replace(points.filter((_, i) => i !== hit));
  else if (points.length < 80) replace([...points, [kind, x, y]]);
};
$("clear").onclick = () => replace([]);
$("restore").onclick = () => {
  if (undo.length) {
    points = undo.pop();
    rank();
  }
};
$("demo").onchange = () => {
  closeClip();
  load(null, "example", config.demos[+$("demo").value]);
};
$("n").onchange = rank;
function closeClip() {
  $("clip").pause();
  $("clip").hidden = $("capture").hidden = true;
  if (mediaURL) URL.revokeObjectURL(mediaURL);
  mediaURL = null;
}
async function openFrame(url, src) {
  const img = new Image();
  img.src = url;
  await img.decode();
  load(img, src);
}
$("file").onchange = async (e) => {
  const f = e.target.files[0];
  if (!f) return;
  closeClip();
  mediaURL = URL.createObjectURL(f);
  if (f.type.startsWith("video/")) {
    const clip = $("clip");
    clip.src = mediaURL;
    clip.hidden = $("capture").hidden = false;
    $("freeze").onclick = () => {
      clip.pause();
      const c = document.createElement("canvas");
      c.width = 960;
      c.height = 540;
      c.getContext("2d").drawImage(clip, 0, 0, 960, 540);
      load(c, f.name + "@" + clip.currentTime.toFixed(1));
    };
  } else await openFrame(mediaURL, f.name);
  e.target.value = "";
};
function image() {
  const c = document.createElement("canvas");
  c.width = 960;
  c.height = 540;
  c.getContext("2d").drawImage(frame, 0, 0, 960, 540);
  return c.toDataURL();
}
function stats() {
  $("stats").textContent =
    config.count + " results · " + config.patches + " templates";
}
$("teach").onclick = async () => {
  config.patches = (await api("teach", { image: image(), points })).patches;
  stats();
  notify("Saved marker samples locally.");
};
$("detect").onclick = async () => {
  const old = frame;
  const r = await api("detect", { image: image() });
  if (frame !== old) return;
  if (r.points.length) replace(r.points);
  else notify("No matching patches. Teach examples at this zoom first.");
};
$("save").onclick = async () => {
  if (!$("result").value) throw Error("Enter a verified result.");
  const army = Array.from(
    $("counts").querySelectorAll("input"),
    (el) => +el.value,
  );
  const r = await api("record", {
    ...inputs(),
    army,
    source,
    lane: $("side").value,
    result: +$("result").value,
  });
  lastSave = r.id;
  config.count++;
  stats();
  $("undo").hidden = false;
  notify("Result saved. Rankings updated.");
  rank();
};
$("undo").onclick = async () => {
  await api("undo", { id: lastSave });
  $("undo").hidden = true;
  config.count--;
  stats();
  rank();
};
$("export").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob(
      [
        JSON.stringify(
          { ...plans[choice], points, units: config.units },
          null,
          2,
        ),
      ],
      { type: "application/json" },
    ),
  );
  a.download = "plan.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
};
const video = () => config.queue[$("queue").selectedIndex];
function watch() {
  $("watch").href =
    "https://www.youtube.com/watch?v=" +
    video().id +
    "&t=" +
    Math.max(0, Math.floor(+$("time").value)) +
    "s";
}
function picks() {
  const v = video();
  $("picks").replaceChildren();
  $("strip").replaceChildren();
  for (const t of v.picks || []) button("picks", clock(t), () => preview(t));
  for (const c of v.chapters)
    button("picks", clock(c.t) + " " + c.label, () => preview(c.t));
  $("time").value = v.picks?.[0] || 0;
  watch();
}
function clock(t) {
  return Math.floor(t / 60) + ":" + String(Math.floor(t % 60)).padStart(2, "0");
}
function queue() {
  $("queue").replaceChildren();
  config.queue.forEach((v) => $("queue").add(new Option(v.title, v.id)));
  $("queue").onchange = picks;
  picks();
}
async function preview(time) {
  const v = video();
  notify("Loading preview…");
  const r = await api("preview", { id: v.id, time: Math.max(0, time) });
  if (video() !== v) return;
  closeClip();
  $("time").value = r.time;
  watch();
  await openFrame(r.image, v.id + "@" + r.time);
  notify("Loaded " + clock(r.time) + ". Check the stage before marking.");
  canvas.scrollIntoView({ block: "center" });
}
$("time").oninput = watch;
$("preview").onclick = () => preview(+$("time").value);
$("prev").onclick = () => preview(+$("time").value - 10);
$("next").onclick = () => preview(+$("time").value + 10);
$("scan").onclick = async () => {
  const v = video();
  $("scan").disabled = true;
  try {
    notify("Looking for attack frames…");
    v.picks = (await api("scan", { id: v.id })).picks;
    if (video() !== v) return;
    picks();
    notify(v.picks.length + " candidate frames. Review each before labeling.");
    for (const t of v.picks) {
      if (video() !== v) break;
      const r = await api("preview", { id: v.id, time: t });
      if (video() !== v) break;
      const b = button("strip", clock(t), () => preview(t)),
        im = new Image();
      im.src = r.image;
      b.append(im);
    }
  } finally {
    $("scan").disabled = false;
  }
};
$("refresh").onclick = async () => {
  $("refresh").disabled = true;
  try {
    const r = await api("refresh");
    config.queue = r.queue;
    queue();
    notify(r.count + " search matches. Duplicates merged.");
  } finally {
    $("refresh").disabled = false;
  }
};
async function init() {
  config = await api("init");
  stats();
  config.kinds.forEach((k, i) => {
    const b = button("markers", k, () => {
      kind = k;
      for (const el of $("markers").children)
        el.classList.toggle("active", el === b);
    });
    if (!i) b.classList.add("active");
  });
  config.units.forEach((name) => {
    for (const id of ["allowed", "counts"]) {
      const l = document.createElement("label"),
        x = document.createElement("input");
      if (id === "allowed") {
        x.type = "checkbox";
        x.checked = true;
        x.onchange = rank;
        l.append(x, " " + name);
      } else {
        x.type = "number";
        x.min = 0;
        x.max = 6;
        x.value = 0;
        l.append(name, x);
      }
      $(id).append(l);
    }
  });
  Object.keys(config.edges).forEach((side) =>
    $("side").add(new Option(side, side)),
  );
  queue();
  $("demo").onchange();
}
init();
