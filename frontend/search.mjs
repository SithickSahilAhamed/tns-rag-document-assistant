const COMMON = new Set((
  "a about an and are as at be both by can compare could did do does for from has have how i in is it its " +
  "make may me of on once or our please s so tell than that the their them there these they this to us was " +
  "were what when where which who why will with would you your"
).split(" "));

const WORDS = {
  around: "orbit", axial: "axis", called: "name", causes: "cause", circles: "orbit",
  colors: "color", colour: "color", composed: "material", consist: "material", contains: "contain",
  hotter: "hot", hottest: "hot", length: "long", looks: "look", made: "material", makeup: "material",
  melted: "melt", names: "name", named: "name", orbits: "orbit", orbiting: "orbit", period: "long",
  reddish: "red", rotates: "rotation", rotating: "rotation", spin: "rotation", spins: "rotation",
  speed: "fast", speeds: "fast", supersonic: "fast", takes: "long", tilted: "tilt", tilting: "tilt",
  travel: "orbit", travels: "orbit", windiest: "wind", year: "orbit", years: "orbit",
};

function terms(text) {
  const normalized = text.toLowerCase().replace(/\bmakes?\s+up\b/g, "material");
  return (normalized.match(/[a-z\d]+/g) ?? [])
    .filter((word) => !COMMON.has(word))
    .map((word) => WORDS[word] ?? (word.length > 4 && /[^su]s$/.test(word) ? word.slice(0, -1) : word));
}

function topicFilter(config) {
  const greeting = new RegExp(config.greeting, "i");
  const astronomy = new RegExp(config.astronomy, "i");
  const ambiguous = new RegExp(config.ambiguous, "gi");
  return (message) => {
    const question = message.trim().replace(greeting, "").trim();
    if (/^orbit[.!?]*$/i.test(question) && greeting.test(message.trim())) return "";
    return astronomy.test(question.replace(ambiguous, "")) ? question : "";
  };
}

function splitPassages(library) {
  return library.flatMap((entry) => entry.preview.trim().split(/\n\s*\n/).map((text, index) => ({
    planet: entry.name.toLowerCase(),
    title: entry.title,
    location: `${entry.filename}, passage ${index + 1}`,
    url: entry.url,
    text: text.replace(/\s+/g, " "),
  })));
}

function dot(left, right) {
  return left.reduce((score, value, index) => score + value * right[index], 0);
}

export function createSearch(catalog) {
  const filter = topicFilter(catalog.topic);
  const passages = splitPassages(catalog.library);
  const passageWords = passages.map((passage) => new Set(terms(passage.text)));
  const planetNames = new Set(passages.map((passage) => passage.planet));
  const weights = new Map();
  for (const word of new Set(passageWords.flatMap((words) => [...words]))) {
    const frequency = passageWords.filter((words) => words.has(word)).length;
    weights.set(word, Math.log1p((passages.length - frequency + 0.5) / (frequency + 0.5)));
  }

  // Download the optional semantic model after the page is interactive.
  // The local search is available immediately and remains usable if the download fails.
  let semantic;
  async function warm() {
    try {
      const { env, pipeline } = await import("https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.8.1");
      env.allowLocalModels = false;
      env.backends.onnx.wasm.numThreads = 1;
      const encode = await pipeline("feature-extraction", "Xenova/all-MiniLM-L6-v2", { device: "wasm", dtype: "q8" });
      const options = { pooling: "mean", normalize: true };
      const vectors = (await encode(passages.map(({ title, text }) => `${title}\n${text}`), options)).tolist();
      semantic = { encode, options, vectors };
      return true;
    } catch {
      return false;
    }
  }

  async function ask(message) {
    const question = filter(message);
    if (!question) return { answer: catalog.redirect, sources: [] };

    const query = new Set(terms(question.replace(/\bEarth\s+(?=(?:days?|hours?|years?)\b)/gi, "")));
    const targets = [...query].filter((word) => planetNames.has(word));
    const clues = [...query].filter((word) => !planetNames.has(word) && word !== "planet");
    const weight = (word) => weights.get(word) ?? 2.5;
    const clueWeight = clues.reduce((sum, word) => sum + weight(word), 0);
    let similarities = [];
    if (semantic) {
      try {
        const [vector] = (await semantic.encode(question, semantic.options)).tolist();
        similarities = semantic.vectors.map((passage) => dot(vector, passage));
      } catch {
        semantic = undefined;
      }
    }

    const ranked = passages.map((passage, index) => {
      const words = passageWords[index];
      const matched = clues.filter((word) => words.has(word));
      const coverage = clueWeight ? matched.reduce((sum, word) => sum + weight(word), 0) / clueWeight : 0;
      const similarity = similarities[index] ?? 0;
      const supported = !clues.length ? targets.includes(passage.planet) : coverage >= 0.36 || similarity >= 0.43;
      return { passage, score: coverage + similarity * 0.7, supported };
    }).sort((left, right) => right.score - left.score);

    const best = targets.length
      ? targets.map((planet) => ranked.find((item) => item.supported && item.passage.planet === planet))
      : ranked.filter((item) => item.supported).slice(0, 1);
    if (!best.length || best.some((item) => !item)) return { answer: catalog.abstention, sources: [] };

    const sources = best.map(({ passage }, index) => ({ ...passage, number: index + 1 }));
    return { answer: sources.map(({ text }) => text).join("\n\n"), sources };
  }

  return { ask, warm };
}
