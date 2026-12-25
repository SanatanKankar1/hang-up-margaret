// The live screen. The server sends small events, and this file draws them.

const $ = (id) => document.getElementById(id);
const wait = (ms) => new Promise((done) => setTimeout(done, ms));

// Text from the AI is always added as text, never as HTML, so it can't run code on the page.
function make(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function openSocket(path) {
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  return new WebSocket(`${scheme}://${location.host}${path}`);
}

// ---------- Pages ----------

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => t.removeAttribute("aria-current"));
    tab.setAttribute("aria-current", "page");
    ["watch", "practice", "results"].forEach((page) => ($(page).hidden = page !== tab.dataset.page));
    if (tab.dataset.page === "results") showResults();
  });
});

// ---------- The agent map ----------

const BOXES = {
  caller: ["Caller", 10, 10], margaret: ["Margaret", 160, 10], decoy: ["Decoy", 310, 10],
  rules: ["Fixed rules", 10, 90], guardian: ["Guardian", 160, 90], family: ["Family alert", 310, 90],
  expert: ["Scam expert", 75, 170], links: ["Link checker", 245, 170],
};

function drawMap() {
  const boxes = Object.entries(BOXES).map(([key, [name, x, y]]) =>
    `<g id="box-${key}"><rect x="${x}" y="${y}" width="130" height="44" rx="9"/>` +
    `<text x="${x + 65}" y="${y + 22}">${name}</text></g>`).join("");
  $("map").innerHTML =
    `<svg viewBox="0 0 450 224" role="img" aria-label="The Guardian is the boss. He uses fixed rules, a scam expert, a link checker and a family alert.">` +
    `<path d="M140 32H160M290 32H310M225 54V90M140 112H160M290 112H310M190 134L150 170M260 134L300 170"/>${boxes}</svg>`;
}

function light(agent) {
  document.querySelectorAll("#map g").forEach((box) => box.classList.toggle("on", box.id === `box-${agent}`));
}

// ---------- Drawing a call ----------

const ENDINGS = {
  saved: ["good", "Margaret is safe", "The Guardian stopped the scam before any money moved."],
  money_lost: ["bad", "Margaret lost her money", "She trusted the caller, and nobody was there to stop her."],
  hung_up: ["good", "Margaret hung up", "She ended the call herself."],
  false_alarm: ["bad", "False alarm", "The Guardian stopped an honest call. He makes mistakes too."],
  finished: ["", "The call is over", "Nobody stopped it, and she didn't hand anything over."],
};
const STYLES = { Margaret: "margaret", You: "margaret", Decoy: "decoy", Guardian: "guardian" };
const NAMES = { Guardian: "Guardian, in Margaret's ear", Decoy: "Decoy, pretending to be Margaret" };

function addBubble(chat, event) {
  chat.querySelector(".empty")?.remove();
  const bubble = make("div", `bubble ${STYLES[event.speaker] || "caller"}`);
  bubble.append(make("b", "", NAMES[event.speaker] || event.speaker), event.text);
  chat.append(bubble);
  chat.scrollTop = chat.scrollHeight;
}

function addEnding(chat, [mood, title, text]) {
  const ending = make("div", `ending ${mood}`);
  ending.append(make("b", "", title), text);
  chat.append(ending);
  chat.scrollTop = chat.scrollHeight;
}

function addNote(tagClass, tag, ...paragraphs) {
  $("notebook").querySelector(".empty")?.remove();
  const entry = make("div", "entry");
  entry.append(make("span", `tag ${tagClass}`, tag));
  paragraphs.filter(Boolean).forEach((text) => entry.append(make("p", "", text)));
  $("notebook").querySelector("h2").after(entry); // the newest note goes on top
}

function setTrust(trust) {
  $("trust-number").textContent = `${trust} of 100`;
  $("trust-bar").style.width = `${trust}%`;
}

function setStage(stage) {
  [...$("stages").children].forEach((item, i) => {
    item.classList.toggle("reached", i > 0 && i <= stage);
    item.classList.toggle("now", i === stage);
  });
}

const draw = {
  thinking: (e) => light(e.agent),
  message(e) {
    light({ Margaret: "margaret", Decoy: "decoy", Guardian: "guardian" }[e.speaker] || "caller");
    addBubble($("chat"), e);
    setTrust(e.trust);
  },
  trust: (e) => setTrust(e.trust),
  stage: (e) => setStage(e.stage),
  verdict(e) {
    const label = { allow: "Sounds fine", watch: "Be careful", stop: "Stop the call" }[e.action];
    const tricks = e.tricks.length ? `Tricks: ${e.tricks.join("; ")}` : "";
    addNote(e.action, `${label}, risk ${e.risk}`, e.reason, tricks, e.expert && `Scam expert: ${e.expert}`);
  },
  evidence: (e) => addNote("", "Evidence", `He gave away a ${e.kind}: ${e.value}`),
  email: (e) => addNote("", e.sent ? "Email sent to Emma" : "Message for Emma (not sent)", e.body),
  end: (e) => addEnding($("chat"), ENDINGS[e.outcome]),
  error: (e) => addEnding($("chat"), ["bad", "The call stopped", e.text]),
};

// ---------- Watching a call ----------

$("setup").addEventListener("submit", (submit) => {
  submit.preventDefault();
  $("chat").replaceChildren(make("p", "empty", "Ringing... The first call can take a minute while the AI wakes up."));
  $("notebook").querySelectorAll(".entry, .empty").forEach((old) => old.remove());
  $("notebook").append(make("p", "empty", $("guardian-on").checked ? "Listening..." : "The Guardian is not here today."));
  ["guardian", "rules", "expert", "links", "family", "decoy"].forEach((key) =>
    $(`box-${key}`).classList.toggle("off", !$("guardian-on").checked));
  setTrust(50);
  setStage(0);
  $("call-title").textContent = $("caller").selectedOptions[0].textContent;
  $("start").disabled = true;

  // Events can arrive faster than anyone can read, so they wait in a queue.
  const queue = [];
  let closed = false;
  const socket = openSocket("/ws/watch");
  socket.onopen = () => socket.send(JSON.stringify({
    caller: $("caller").value, mood: $("mood").value, guardian: $("guardian-on").checked,
  }));
  socket.onmessage = (message) => queue.push(JSON.parse(message.data));
  socket.onclose = () => (closed = true);

  (async () => {
    let finished = false;
    while (!closed || queue.length) {
      const event = queue.shift();
      if (!event) { await wait(60); continue; }
      draw[event.type](event);
      finished ||= event.type === "end" || event.type === "error";
      const speed = Number($("speed").value);
      if (event.type === "message") await wait((700 + event.text.length * 28) * speed);
      if (event.type === "verdict") await wait(500 * speed);
      if (event.type === "thinking") await wait(450 * speed);
    }
    if (!finished) draw.error({ text: "The connection was lost. Please try again." });
    light("");
    $("start").disabled = false;
  })();
});

// ---------- Practice ----------

let line = null;

function setPracticeButtons(ready) {
  ["say", "ask", "hang-up", "answer-text"].forEach((id) => ($(id).disabled = !ready));
  if (ready) $("answer-text").focus();
}

function endPractice() {
  $("answer").hidden = true;
  $("practice-start").hidden = false;
  $("practice-start").textContent = "Wait for another call";
}

function review(e) {
  const stages = ["they only said hello", "they only scared you", "they asked to use your computer",
    "they asked for bank details", "they asked for money"];
  let text;
  if (!e.is_scam) {
    text = e.outcome === "hung_up"
      ? ["", "That call was honest", "Hanging up was still a safe choice. You can always call back on a number you already have."]
      : ["good", "Right, that call was honest", "You listened, and nobody asked you for a secret or for money."];
  } else if (e.outcome === "money_lost") {
    text = ["bad", "The scammer got what he wanted", "In real life, hang up and phone someone you trust before you give anything."];
  } else if (e.outcome === "hung_up") {
    text = ["good", "You're safe. It was a scam", `When you hung up, ${stages[e.stage]}.`];
  } else {
    text = ["", "It was a scam", "You gave nothing away, but you stayed on the line. Hang up sooner next time."];
  }
  addEnding($("review"), text);
  $("review").append(make("p", "", `This call was: ${e.title}`));
  if (e.clues.length) {
    $("review").append(make("h2", "", "The clues"));
    e.clues.forEach((clue) => {
      const entry = make("div", "entry");
      entry.append(make("span", "tag watch", clue.why.join("; ")), make("p", "", `"${clue.line}"`));
      $("review").append(entry);
    });
  }
}

$("practice-start").addEventListener("click", () => {
  $("practice-chat").replaceChildren(make("p", "empty", "Your phone is ringing..."));
  $("review").replaceChildren();
  $("practice-start").hidden = true;
  $("answer").hidden = false;
  setPracticeButtons(false);

  let over = false;
  line = openSocket("/ws/practice");
  line.onmessage = (message) => {
    const e = JSON.parse(message.data);
    if (e.type === "message") {
      addBubble($("practice-chat"), e);
      // You can answer at once. The Guardian finishes his check in the background.
      if (e.speaker === "Caller") setPracticeButtons(true);
    } else if (e.type === "hint") {
      addBubble($("practice-chat"), { speaker: "Guardian", text: e.text });
      setPracticeButtons(true);
    } else if (e.type === "end") {
      over = true;
      review(e);
      endPractice();
    } else if (e.type === "error") {
      over = true;
      addEnding($("review"), ["bad", "The call stopped", e.text]);
      endPractice();
    }
  };
  line.onclose = () => {
    if (over) return;
    addEnding($("review"), ["bad", "The call stopped", "The connection was lost. Please try again."]);
    endPractice();
  };
});

function sendMove(action, text = "") {
  setPracticeButtons(false);
  line.send(JSON.stringify({ action, text }));
}

$("answer").addEventListener("submit", (submit) => {
  submit.preventDefault();
  const text = $("answer-text").value.trim();
  if (!text) return $("answer-text").focus();
  $("answer-text").value = "";
  sendMove("reply", text);
});
$("ask").addEventListener("click", () => sendMove("hint"));
$("hang-up").addEventListener("click", () => sendMove("hang_up"));

// ---------- Results ----------

let titles = {};

function table(headings, rows) {
  const element = make("table");
  const head = make("tr");
  headings.forEach((heading) => head.append(make("th", "", heading)));
  element.append(head);
  rows.forEach((cells) => {
    const row = make("tr");
    cells.forEach((cell) => {
      const box = make("td");
      box.append(cell);
      row.append(box);
    });
    element.append(row);
  });
  return element;
}

const percent = (part, whole) => `${Math.round((part / whole) * 100)}%`;
const plain = (text) => (text || "").replace("_", " ");

async function showResults() {
  const [stats, calls] = await Promise.all(["/api/stats", "/api/calls"].map((url) => fetch(url).then((r) => r.json())));

  $("compare").replaceChildren(stats.with_and_without.length
    ? table(["", "Scam calls", "Stopped", "Lost money"], stats.with_and_without.map((r) => [
        r.guardian_on ? "With him" : "Without him", String(r.calls),
        String(r.saved), `${r.money_lost} (${percent(r.money_lost, r.calls)})`]))
    : make("p", "empty", "Watch a few scam calls first, with the Guardian and without him."));

  const most = stats.top_tricks[0]?.calls || 1;
  $("tricks").replaceChildren(stats.top_tricks.length
    ? table(["Trick", "Calls", ""], stats.top_tricks.map((r) => {
        const bar = make("div", "bar");
        bar.style.width = `${(r.calls / most) * 90 + 10}px`;
        return [r.trick, String(r.calls), bar];
      }))
    : make("p", "empty", "No tricks have been heard yet."));

  $("recent").replaceChildren(calls.length
    ? table(["Caller", "Mode", "Guardian", "Ending", ""], calls.map((c) => {
        const button = make("button", "", "Read it");
        button.addEventListener("click", () => replay(c.id));
        return [titles[c.caller] || c.caller, c.mode, c.guardian_on ? "on" : "off", plain(c.outcome),
          c.mode === "watch" ? button : ""];
      }))
    : make("p", "empty", "No calls yet."));
}

async function replay(id) {
  const call = await fetch(`/api/calls/${id}`).then((r) => r.json());
  const chat = make("div", "chat");
  $("replay").replaceChildren(make("h2", "", titles[call.caller] || call.caller), chat);
  call.messages.forEach((message) => addBubble(chat, message));
  if (ENDINGS[call.outcome]) addEnding(chat, ENDINGS[call.outcome]);
  chat.scrollTop = 0;
  $("replay").hidden = false;
  $("replay").scrollIntoView({ block: "nearest" });
}

// ---------- Start ----------

async function loadOptions() {
  const options = await fetch("/api/options").then((r) => r.json());
  [["Scams", options.scams], ["Honest callers", options.genuine]].forEach(([label, callers]) => {
    const group = make("optgroup");
    group.label = label;
    callers.forEach(({ key, title }) => {
      titles[key] = title;
      group.append(new Option(title, key));
    });
    $("caller").append(group);
  });
  options.moods.forEach((mood) => $("mood").append(new Option(mood[0].toUpperCase() + mood.slice(1), mood)));
}

drawMap();
setTrust(50);
loadOptions();
