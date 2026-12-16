// Запуск: node --test tests/widget.test.js
// Виджет исполняется целиком с заглушками API Scriptable.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const source = fs.readFileSync(path.join(__dirname, "../widgets/scriptable/daily-word.js"), "utf8");
const { cases } = JSON.parse(fs.readFileSync(path.join(__dirname, "vectors.json"), "utf8"));
const AsyncFunction = (async () => {}).constructor;
const WORD = { en: "reluctant", level: "B2", pos: "adjective", ru: "неохотный", ipa: "/rɪˈlʌktənt/", ex: "She was reluctant to go." };

class Stack {
  constructor() { this.items = []; }
  addText(text) { const item = { text }; this.items.push(item); return item; }
  addStack() { const item = new Stack(); this.items.push(item); return item; }
  addSpacer() {}
  setPadding() {}
  centerAlignContent() {}
  bottomAlignContent() {}
}
class ButtonStack extends Stack {
  addButton(title, options) { this.items.push({ button: title, id: options.id }); }
}

function texts(node) {
  return (node.items || []).flatMap((item) => [item.text, item.button, ...texts(item)]).filter(Boolean);
}
function find(node, check) {
  for (const item of node.items || []) {
    const hit = check(item) ? item : find(item, check);
    if (hit) return hit;
  }
  return null;
}

async function run(options = {}) {
  const { hour = 7, family = "medium", inWidget = true, parameter = "b2", query = {}, action = null,
    online = true, files = {}, buttons = true, words = [WORD] } = options;
  const out = { files, spoken: [], requests: [], widget: null, preview: null, html: null, view: null };
  class FakeDate extends Date {
    constructor(...values) { super(...(values.length ? values : [2026, 11, 12, hour, 0])); }
  }
  const Root = buttons ? ButtonStack : Stack;
  const env = {
    Date: FakeDate,
    console: { error() {}, log() {} },
    args: { widgetParameter: parameter, queryParameters: query, widgetAction: action },
    config: { widgetFamily: inWidget ? family : null, runsInWidget: inWidget },
    Color: class { constructor(hex) { assert.match(hex, /^#[0-9A-F]{6}$/); this.hex = hex; } },
    Font: new Proxy({}, { get: (_, name) => {
      assert.ok(["boldRoundedSystemFont", "systemFont", "mediumSystemFont", "italicSystemFont"].includes(name));
      return (size) => ({ name, size });
    } }),
    ListWidget: class extends Root {
      addStack() { const item = new Root(); this.items.push(item); return item; }
      async presentMedium() { out.preview = this; }
    },
    Script: { name: () => "Слово дня", setWidget: (widget) => { out.widget = widget; }, complete() {} },
    Speech: { speak: (text) => out.spoken.push(text) },
    FileManager: { local: () => ({
      documentsDirectory: () => "/docs", joinPath: (a, b) => `${a}/${b}`,
      fileExists: (p) => p in files, readString: (p) => files[p], writeString: (p, text) => { files[p] = text; },
    }) },
    Request: class {
      constructor(url) { out.requests.push(url); }
      async loadJSON() { if (!online) throw new Error("offline"); return words; }
    },
    WebView: class {
      constructor() { out.view = this; }
      async loadHTML(html) { out.html = html; }
      async present() {}
    },
  };
  out.api = await new AsyncFunction(...Object.keys(env), `${source}\nreturn { wordIndex, nextRefresh, parseLevel };`)(...Object.values(env));
  return out;
}

test("формула совпадает с Python на контрольных датах", async () => {
  const { api } = await run();
  for (const { date, hour, length, index } of cases) {
    const [year, month, day] = date.split("-").map(Number);
    assert.equal(api.wordIndex(year, month - 1, day, hour, length), index, `${date} ${hour}`);
  }
});

test("медиум: слово без перевода, кнопка в виджете, обновление при смене слова", async () => {
  const { widget } = await run();
  assert.deepEqual(texts(widget), ["B2 · adjective", "12 дек", "reluctant", "/rɪˈlʌktənt/", "Показать перевод"]);
  assert.equal(widget.backgroundColor.hex, "#26215C");
  assert.match(widget.url, /^scriptable:\/\/\/run\/%D0.*\?action=card&level=b2$/);
  assert.equal(widget.refreshAfterDate.getHours(), 12);
  assert.equal(widget.refreshAfterDate.getMinutes(), 1);
});

test("нажатие кнопки открывает перевод до следующего слова", async () => {
  const first = await run({ action: { id: "reveal" } });
  assert.ok(texts(first.widget).includes("неохотный"));
  assert.ok(texts(first.widget).includes("She was reluctant to go."));
  assert.ok(!texts(first.widget).includes("Показать перевод"));
  const second = await run({ files: first.files });
  assert.ok(texts(second.widget).includes("неохотный"));
  const other = await run({ files: first.files, parameter: "a1" });
  assert.ok(!texts(other.widget).includes("неохотный"));
  const nextSlot = await run({ files: first.files, hour: 12 });
  assert.ok(!texts(nextSlot.widget).includes("неохотный"));
});

test("старый Scriptable без кнопок: таблетка со ссылкой на карточку", async () => {
  const { widget } = await run({ buttons: false });
  const pill = find(widget, (item) => item.url);
  assert.match(pill.url, /action=card&level=b2$/);
});

test("без нажатия перевод не открывается сам ни в какой час", async () => {
  for (let hour = 0; hour < 24; hour++) {
    for (const family of ["small", "medium", "accessoryRectangular", "accessoryInline"]) {
      const { widget } = await run({ hour, family });
      assert.ok(!texts(widget).join().includes("неохотный"), `${family} ${hour}`);
    }
    const { widget } = await run({ hour });
    assert.ok(widget.refreshAfterDate.getTime() > new Date(2026, 11, 12, hour).getTime());
  }
  assert.equal((await run({ hour: 21 })).widget.refreshAfterDate.getDate(), 13);
});

test("маленький виджет и экран блокировки", async () => {
  assert.deepEqual(texts((await run({ family: "small" })).widget), ["B2", "reluctant", "/rɪˈlʌktənt/"]);
  assert.deepEqual(texts((await run({ family: "accessoryRectangular" })).widget), ["reluctant", "B2 · /rɪˈlʌktənt/"]);
  assert.deepEqual(texts((await run({ family: "accessoryInline" })).widget), ["reluctant · B2"]);
  // После нажатия на среднем виджете перевод виден и в остальных размерах того же уровня.
  const { files } = await run({ action: { id: "reveal" } });
  assert.deepEqual(texts((await run({ files, family: "small" })).widget), ["B2", "reluctant", "/rɪˈlʌktənt/", "неохотный"]);
  assert.deepEqual(texts((await run({ files, family: "accessoryRectangular" })).widget), ["reluctant", "неохотный"]);
  assert.deepEqual(texts((await run({ files, family: "accessoryInline" })).widget), ["reluctant — неохотный"]);
});

test("слово без транскрипции и примера не ломает виджет", async () => {
  const words = [{ en: "word", level: "B2", pos: "noun", ru: "слово" }];
  for (const family of ["small", "medium", "accessoryRectangular", "accessoryInline"]) {
    for (const action of [null, { id: "reveal" }]) {
      assert.ok(!texts((await run({ words, family, action })).widget).join().includes("undefined"));
    }
  }
});

test("кэш: свежий не перекачивается, старый выручает без сети, без кэша — «Нет связи»", async () => {
  const { files } = await run();
  assert.equal((await run({ files })).requests.length, 0);
  const cache = JSON.parse(files["/docs/daily-word-b2.json"]);
  cache.savedAt -= 8 * 86400000;
  files["/docs/daily-word-b2.json"] = JSON.stringify(cache);
  const stale = await run({ files, online: false });
  assert.equal(stale.requests.length, 1);
  assert.ok(texts(stale.widget).includes("reluctant"));
  assert.ok(texts((await run({ online: false })).widget).includes("Нет связи"));
  assert.deepEqual(texts((await run({ online: false, family: "accessoryInline" })).widget), ["Нет связи"]);
});

test("карточка, озвучка и превью в приложении", async () => {
  const card = await run({ inWidget: false, parameter: null, query: { action: "card", level: "b2" } });
  assert.match(card.requests[0], /dict\/b2\.json$/);
  assert.match(card.html, /reluctant/);
  assert.match(card.html, /#26215C/);
  assert.equal(card.view.shouldAllowRequest({ url: "scriptable:///speak" }), false);
  assert.deepEqual(card.spoken, ["reluctant"]);
  assert.equal(card.view.shouldAllowRequest({ url: "about:blank" }), true);
  assert.deepEqual((await run({ inWidget: false, query: { action: "speak" } })).spoken, ["reluctant"]);
  assert.ok((await run({ inWidget: false })).preview);
});

test("уровень: регистр и пробелы прощаются, мусор — уровень по умолчанию", async () => {
  const { api } = await run();
  assert.equal(api.parseLevel(" B2 "), "b2");
  assert.equal(api.parseLevel("z9"), "b1");
  assert.equal(api.parseLevel(null), "b1");
});
