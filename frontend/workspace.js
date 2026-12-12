function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function button(className, text) {
  const node = element("button", className, text);
  node.type = "button";
  return node;
}

function glyph(className, text) {
  const node = element("span", className, text);
  node.setAttribute("aria-hidden", "true");
  return node;
}

function originalLink(url) {
  if (!url) return null;
  try {
    const parsed = new URL(url);
    if (parsed.protocol !== "https:") return null;
    const link = element("a", "original-source", "Open original source ↗");
    link.href = parsed.href;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    return link;
  } catch {
    return null;
  }
}

export default function renderOrbit({ parentElement, data, setTriggerValue }) {
  if (!data) return;
  const root = parentElement.querySelector(".orbit");
  const find = (selector) => root.querySelector(selector);
  const input = find("textarea");
  const form = find("form");
  const send = find(".send");
  const scroll = find(".chat-scroll");
  const timeline = find(".conversation");
  const sources = find(".sources-body");
  const overlay = find(".panel-overlay");
  const libraryToggle = find(".library-toggle");
  const sourcesToggle = find(".sources-toggle");
  const reset = find(".new-chat");
  const state = root.orbitState ??= { revision: -1, pending: null, selectedKey: "", panel: "" };
  const updated = state.revision !== data.revision;
  const submitted = updated ? state.pending : null;
  if (updated) {
    state.revision = data.revision;
    state.pending = null;
    const latest = data.turns.length - 1;
    state.selectedKey = data.turns[latest]?.sources.length ? `citation-${latest}-0` : "";
  }

  root.classList.toggle("sample", data.sample);
  find(".workspace-mode").textContent = data.hosted ? "Web workspace" : "Local workspace";
  find(".workspace-name").textContent = data.sample ? "Solar system" : "Documents";
  find(".hero-label-text").textContent = data.sample ? "THE SOLAR SYSTEM" : "DOCUMENT LIBRARY";
  const heading = find("h1");
  heading.replaceChildren(...(data.sample ? ["Ask the", element("br"), "solar system."] : ["Ask your documents."]));
  find(".hero-description").textContent = data.sample
    ? "Explore eight planets through NASA reference documents and inspect the passages behind each answer."
    : "Ask a question about your library and inspect the passages behind each answer.";
  for (const selector of [".hero-image", ".photo-credit", ".library-footer"]) find(selector).hidden = !data.sample;
  find(".library-count").textContent = data.library.length;
  find(".suggestions").hidden = !data.examples.length;
  input.placeholder = data.sample ? "Ask about planets or space…" : "Ask a question about your documents…";
  input.maxLength = data.limit;

  function setPanel(panel, trigger) {
    const previous = state.panel;
    state.panel = panel;
    root.classList.toggle("library-open", panel === "library");
    root.classList.toggle("sources-open", panel === "sources");
    libraryToggle.setAttribute("aria-expanded", String(panel === "library"));
    sourcesToggle.setAttribute("aria-expanded", String(panel === "sources"));
    overlay.hidden = !panel;
    if (panel && panel !== previous) {
      state.panelTrigger = trigger;
      find(panel === "library" ? ".new-chat" : ".close-sources").focus();
    } else if (!panel && previous) {
      const origin = state.panelTrigger;
      (origin?.getClientRects().length ? origin : libraryToggle).focus();
    }
  }

  function showSource(key, source, count, trigger) {
    state.selectedKey = key;
    const countNode = find(".source-count");
    countNode.hidden = count === null;
    countNode.textContent = count ?? "";
    for (const control of root.querySelectorAll("[data-source-key]")) {
      control.setAttribute("aria-pressed", String(control.dataset.sourceKey === key));
    }

    if (!source) {
      const empty = element("div", "source-empty");
      const hasAnswer = data.turns.length > 0;
      empty.append(
        glyph("source-symbol", "☷"),
        element("h3", "", hasAnswer ? "No passages cited" : "No citations yet"),
        element("p", "", hasAnswer
          ? "Select a document in the library to inspect its reference."
          : "Ask a question to see the cited passages, or select a document from the library."),
      );
      sources.replaceChildren(empty);
    } else {
      const detail = element("article", "source-detail");
      detail.append(element("h3", "", source.title), element("p", "source-location", source.location));
      if (source.text) detail.append(element("p", "source-text", source.text));
      const link = originalLink(source.url);
      if (link) detail.append(link);
      if (!source.text && !link) detail.append(element("p", "source-location", "Ask a question about this document to see matching passages."));
      sources.replaceChildren(detail);
    }
    if (trigger && matchMedia("(max-width: 970px)").matches) setPanel("sources", trigger);
  }

  const selections = new Map();
  const documents = data.library.map((entry, index) => {
    const key = `document-${index}`;
    const source = { title: entry.title, location: entry.filename, text: entry.preview, url: entry.url };
    const control = button("document-link");
    control.dataset.sourceKey = key;
    control.append(glyph(`planet ${data.sample ? entry.name.toLowerCase() : ""}`), element("span", "document-name", entry.name), glyph("document-arrow", "›"));
    control.onclick = () => showSource(key, source, null, control);
    selections.set(key, { source, count: null });
    const row = element("li");
    row.append(control);
    return row;
  });
  find(".document-list").replaceChildren(...documents);

  function answerBlock(text, pending) {
    const answer = element("article", "answer");
    const content = element("div", "answer-main");
    content.append(element("p", "answer-name", "Orbit"), element("p", pending ? "answer-text pending-text" : "answer-text", text));
    answer.append(glyph("assistant-mark", "✦"), content);
    return { answer, content };
  }

  function renderChat() {
    const hasChat = data.turns.length || state.pending;
    timeline.hidden = !hasChat;
    find(".welcome").hidden = Boolean(hasChat);
    const messages = [];
    data.turns.forEach((turn, turnIndex) => {
      const { answer, content } = answerBlock(turn.answer, false);
      if (turn.sources.length) {
        const chips = element("div", "citation-list");
        turn.sources.forEach((source, index) => {
          const key = `citation-${turnIndex}-${index}`;
          const control = button("citation", `[${source.number}] ${source.title}`);
          control.dataset.sourceKey = key;
          control.onclick = () => showSource(key, source, turn.sources.length, control);
          selections.set(key, { source, count: turn.sources.length });
          chips.append(control);
        });
        content.append(chips);
      }
      messages.push(element("p", "question", turn.question), answer);
    });
    if (state.pending?.question) {
      messages.push(element("p", "question", state.pending.question), answerBlock("Searching your library…", true).answer);
    }
    timeline.replaceChildren(...messages);
    if (updated || state.pending) scroll.scrollTop = scroll.scrollHeight;
  }

  function updateComposer() {
    input.style.height = "auto";
    input.style.height = `${Math.min(input.scrollHeight, 112)}px`;
    input.disabled = Boolean(state.pending) || !data.library.length;
    send.disabled = input.disabled || !input.value.trim();
    reset.disabled = Boolean(state.pending);
  }

  function ask(question) {
    question = question.trim();
    if (!question || state.pending || !data.library.length) return;
    state.pending = { question };
    input.value = "";
    find(".notice").hidden = true;
    updateComposer();
    renderChat();
    setTriggerValue("action", { kind: "ask", question });
  }

  find(".suggestion-grid").replaceChildren(...data.examples.map(({ planet, question }) => {
    const suggestion = button("suggestion-card");
    const icon = glyph("suggestion-icon");
    icon.append(glyph(`planet ${planet.toLowerCase()}`));
    const label = element("span");
    label.append(element("strong", "", planet), element("small", "", question));
    suggestion.append(icon, label, glyph("suggestion-arrow", "↗"));
    suggestion.onclick = () => ask(question);
    return suggestion;
  }));

  input.oninput = updateComposer;
  input.onkeydown = (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      ask(input.value);
    }
  };
  form.onsubmit = (event) => { event.preventDefault(); ask(input.value); };
  reset.onclick = () => {
    if (state.pending) return;
    input.value = "";
    setPanel("");
    setTriggerValue("action", { kind: "reset" });
  };
  libraryToggle.onclick = () => setPanel("library", libraryToggle);
  sourcesToggle.onclick = () => setPanel("sources", sourcesToggle);
  overlay.onclick = find(".close-sources").onclick = () => setPanel("");
  root.onkeydown = (event) => {
    if (event.key === "Escape" && state.panel) setPanel("");
  };

  if (submitted && data.notice) input.value = submitted.question;
  const notice = find(".notice");
  notice.textContent = data.notice;
  notice.hidden = !data.notice;
  updateComposer();
  renderChat();
  const selection = selections.get(state.selectedKey);
  showSource(state.selectedKey, selection?.source, selection ? selection.count : 0);
  if (submitted) input.focus();
}
