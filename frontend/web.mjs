import renderOrbit from "./workspace.js";
import { createSearch } from "./search.mjs";

const parentElement = document.querySelector("#orbit-web");
const startup = document.querySelector(".startup");

async function start() {
  const response = await fetch("./catalog.json");
  if (!response.ok) throw new Error("Could not load the reference catalog.");
  const catalog = await response.json();
  const search = createSearch(catalog);
  const data = {
    sample: true, hosted: true, library: catalog.library, examples: catalog.examples,
    limit: catalog.limit, turns: [], notice: "", revision: 0,
  };

  async function handleAction(_event, action) {
    data.notice = "";
    try {
      if (action.kind === "reset") {
        data.turns = [];
      } else {
        const { question } = action;
        data.turns.push({ question, ...await search.ask(question) });
      }
    } catch {
      data.notice = "The library search could not finish. Try asking again.";
    }
    data.revision += 1;
    renderOrbit({ parentElement, data, setTriggerValue: handleAction });
  }

  parentElement.hidden = false;
  startup.hidden = true;
  renderOrbit({ parentElement, data, setTriggerValue: handleAction });
  const warm = () => { void search.warm(); };
  if ("requestIdleCallback" in window) window.requestIdleCallback(warm, { timeout: 2500 });
  else window.setTimeout(warm, 1000);
}

start().catch(() => {
  parentElement.hidden = true;
  startup.hidden = false;
  startup.textContent = "The planet library could not load. Refresh to try again.";
});
