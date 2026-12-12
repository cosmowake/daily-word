// Variables used by Scriptable.
// These must be at the very top of the file. Do not edit.
// icon-color: deep-blue; icon-glyph: book;

// «Слово дня» — виджет EN→RU. Новое слово каждые 6 часов: в 00:00, 06:00, 12:00 и 18:00.
// Первые 3 часа видно только слово, потом открывается перевод. Раньше — по кнопке.
// Уровень задаётся в настройках виджета, поле Parameter: a1, a2, b1, b2, c1, c2.
// Инструкция: https://github.com/cosmowake/daily-word

const BASE_URL = "https://cosmowake.github.io/daily-word/";
const DEFAULT_LEVEL = "b1";
// Через сколько часов после смены слова перевод открывается сам (меньше 6).
const REVEAL_AFTER_HOURS = 3;
const CACHE_DAYS = 7;
// true — перевод открывается прямо в виджете (Scriptable с поддержкой кнопок, iOS 17+).
// false — таблетка «Показать перевод» открывает карточку в Scriptable.
const REVEAL_IN_WIDGET = true;

const COLORS = {
  a1: { bg: "#173404", text: "#EAF3DE", dim: "#97C459", pill: "#27500A" },
  a2: { bg: "#04342C", text: "#E1F5EE", dim: "#5DCAA5", pill: "#085041" },
  b1: { bg: "#042C53", text: "#E6F1FB", dim: "#85B7EB", pill: "#0C447C" },
  b2: { bg: "#26215C", text: "#EEEDFE", dim: "#AFA9EC", pill: "#3C3489" },
  c1: { bg: "#4B1528", text: "#FBEAF0", dim: "#ED93B1", pill: "#72243E" },
  c2: { bg: "#4A1B0C", text: "#FAECE7", dim: "#F0997B", pill: "#712B13" },
};
const MONTHS = ["янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"];

// ---------- Чистые функции (проверяются в tests/widget.test.js) ----------

// Как часто меняется слово. Должно совпадать со SLOT_HOURS в scripts/wordofday.py.
const SLOT_HOURS = 6;

// Общая формула, та же, что в scripts/wordofday.py. Менять только вместе.
function wordIndex(year, month, day, hour, length) {
  const ordinal = Math.floor(Date.UTC(year, month, day) / 86400000) + 719163;
  const prime = length % 7919 !== 0 ? 7919 : 7907;
  const slot = ordinal * (24 / SLOT_HOURS) + Math.floor(hour / SLOT_HOURS);
  return (slot * prime) % length;
}

function pickWord(pool, now) {
  return pool[wordIndex(now.getFullYear(), now.getMonth(), now.getDate(), now.getHours(), pool.length)];
}

function parseLevel(value) {
  const level = String(value || "").trim().toLowerCase();
  return COLORS[level] ? level : DEFAULT_LEVEL;
}

// Начало текущего отрезка: 00:00, 06:00, 12:00 или 18:00.
function slotStart(now) {
  const hour = Math.floor(now.getHours() / SLOT_HOURS) * SLOT_HOURS;
  return new Date(now.getFullYear(), now.getMonth(), now.getDate(), hour);
}

function slotKey(now) {
  const start = slotStart(now);
  return `${start.getFullYear()}-${start.getMonth() + 1}-${start.getDate()}-${start.getHours()}`;
}

function isRevealTime(now) {
  return now.getHours() % SLOT_HOURS >= REVEAL_AFTER_HOURS;
}

// Ближайшее из: открытие перевода, следующее слово + 1 минута.
function nextRefresh(now) {
  const start = slotStart(now);
  const at = (hours, minutes) =>
    new Date(start.getFullYear(), start.getMonth(), start.getDate(), start.getHours() + hours, minutes);
  return isRevealTime(now) ? at(SLOT_HOURS, 1) : at(REVEAL_AFTER_HOURS, 0);
}

function escapeHtml(text) {
  const map = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  return String(text || "").replace(/[&<>"']/g, (char) => map[char]);
}

// ---------- Данные ----------

function storagePath(name) {
  const files = FileManager.local();
  return files.joinPath(files.documentsDirectory(), name);
}

function readJson(name) {
  const files = FileManager.local();
  const path = storagePath(name);
  if (!files.fileExists(path)) return null;
  try {
    return JSON.parse(files.readString(path));
  } catch (error) {
    return null;
  }
}

function writeJson(name, data) {
  FileManager.local().writeString(storagePath(name), JSON.stringify(data));
}

// Словарь уровня: свежий кэш -> сеть -> старый кэш -> null.
async function loadWords(level, now) {
  const name = `daily-word-${level}.json`;
  const cache = readJson(name);
  const usable = cache && Array.isArray(cache.words) && cache.words.length > 0;
  if (usable && now.getTime() - cache.savedAt < CACHE_DAYS * 86400000) return cache.words;
  try {
    const request = new Request(`${BASE_URL}dict/${level}.json`);
    request.timeoutInterval = 15;
    const words = await request.loadJSON();
    if (!Array.isArray(words) || words.length === 0) throw new Error("Пустой словарь");
    writeJson(name, { savedAt: now.getTime(), words });
    return words;
  } catch (error) {
    console.error(error);
    return usable ? cache.words : null;
  }
}

// ---------- Виджет ----------

function runUrl(action, level) {
  return `scriptable:///run/${encodeURIComponent(Script.name())}?action=${action}&level=${level}`;
}

function addLabel(parent, text, font, color, options = {}) {
  const label = parent.addText(text);
  label.font = font;
  if (color) label.textColor = new Color(color);
  label.lineLimit = options.lines || 1;
  label.minimumScaleFactor = options.scale || 0.6;
  return label;
}

function addPill(parent, text, colors, size = 11) {
  const pill = parent.addStack();
  pill.backgroundColor = new Color(colors.pill);
  pill.cornerRadius = size;
  pill.setPadding(4, 10, 4, 10);
  addLabel(pill, text, Font.mediumSystemFont(size), colors.dim);
  return pill;
}

function addHeader(widget, word, colors, now) {
  const row = widget.addStack();
  row.centerAlignContent();
  addPill(row, word.pos ? `${word.level} · ${word.pos}` : word.level, colors);
  row.addSpacer();
  addLabel(row, `${now.getDate()} ${MONTHS[now.getMonth()]}`, Font.systemFont(12), colors.dim);
}

function addRevealButton(widget, level, colors) {
  const row = widget.addStack();
  if (REVEAL_IN_WIDGET && typeof row.addButton === "function") {
    row.addButton("Показать перевод", { id: "reveal" });
    return;
  }
  const pill = addPill(row, "Показать перевод", colors, 13);
  pill.url = runUrl("card", level);
}

function buildMedium(widget, word, level, colors, revealed, now) {
  widget.setPadding(14, 16, 14, 16);
  addHeader(widget, word, colors, now);
  widget.addSpacer();
  if (!revealed) {
    addLabel(widget, word.en, Font.boldRoundedSystemFont(28), colors.text, { scale: 0.5 });
    if (word.ipa) addLabel(widget, word.ipa, Font.systemFont(14), colors.dim);
    widget.addSpacer();
    addRevealButton(widget, level, colors);
    return;
  }
  const row = widget.addStack();
  row.bottomAlignContent();
  row.spacing = 8;
  addLabel(row, word.en, Font.boldRoundedSystemFont(24), colors.text, { scale: 0.5 });
  if (word.ipa) addLabel(row, word.ipa, Font.systemFont(13), colors.dim);
  widget.addSpacer(4);
  addLabel(widget, word.ru, Font.systemFont(16), colors.text, { lines: 2, scale: 0.7 });
  if (word.ex) {
    widget.addSpacer(4);
    addLabel(widget, word.ex, Font.italicSystemFont(13), colors.dim, { lines: 2, scale: 0.8 });
  }
  widget.addSpacer();
}

function buildSmall(widget, word, colors, revealed) {
  widget.setPadding(14, 14, 14, 14);
  addPill(widget, word.level, colors);
  widget.addSpacer();
  addLabel(widget, word.en, Font.boldRoundedSystemFont(22), colors.text, { scale: 0.4 });
  if (word.ipa) addLabel(widget, word.ipa, Font.systemFont(12), colors.dim, { scale: 0.5 });
  if (revealed) {
    widget.addSpacer(4);
    addLabel(widget, word.ru, Font.systemFont(13), colors.text, { lines: 2, scale: 0.6 });
  }
  widget.addSpacer();
}

// На экране блокировки цвета задаёт iOS.
function buildRectangular(widget, word, revealed) {
  addLabel(widget, word.en, Font.boldRoundedSystemFont(17), null, { scale: 0.5 });
  const second = revealed ? word.ru : [word.level, word.ipa].filter(Boolean).join(" · ");
  addLabel(widget, second, Font.systemFont(13), null, { lines: revealed ? 2 : 1, scale: 0.6 });
}

function buildWidget(word, level, family, revealed, now) {
  const widget = new ListWidget();
  widget.url = runUrl("card", level);
  widget.refreshAfterDate = nextRefresh(now);
  if (family === "accessoryInline") {
    widget.addText(revealed ? `${word.en} — ${word.ru}` : `${word.en} · ${word.level}`);
    return widget;
  }
  if (family === "accessoryRectangular") {
    buildRectangular(widget, word, revealed);
    return widget;
  }
  const colors = COLORS[level];
  widget.backgroundColor = new Color(colors.bg);
  if (family === "small") buildSmall(widget, word, colors, revealed);
  else buildMedium(widget, word, level, colors, revealed, now);
  return widget;
}

function buildOffline(level, family, now) {
  const widget = new ListWidget();
  widget.refreshAfterDate = new Date(now.getTime() + 15 * 60000);
  if (String(family).startsWith("accessory")) {
    widget.addText("Нет связи");
    return widget;
  }
  const colors = COLORS[level];
  widget.backgroundColor = new Color(colors.bg);
  addLabel(widget, "Нет связи", Font.boldRoundedSystemFont(20), colors.text);
  widget.addSpacer(4);
  addLabel(widget, "Словарь загрузится, когда появится интернет", Font.systemFont(13), colors.dim, { lines: 3 });
  return widget;
}

// ---------- Карточка внутри Scriptable ----------

function cardHtml(word, level) {
  const colors = COLORS[level];
  const badge = word.pos ? `${word.level} · ${word.pos}` : word.level;
  return `<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<style>
  * { box-sizing: border-box; margin: 0; }
  body { min-height: 100vh; display: flex; flex-direction: column; align-items: flex-start; justify-content: center;
    gap: 14px; padding: 32px 28px; background: ${colors.bg}; color: ${colors.text};
    font: 20px/1.4 -apple-system, system-ui, sans-serif; }
  .pill { background: ${colors.pill}; color: ${colors.dim}; border-radius: 99px; padding: 6px 16px; font-size: 15px; }
  h1 { font: 700 clamp(34px, 12vw, 60px)/1.1 ui-rounded, -apple-system, system-ui, sans-serif;
    max-width: 100%; overflow-wrap: anywhere; }
  .dim { color: ${colors.dim}; }
  .ru { font-size: 26px; }
  button { margin-top: 18px; border: 0; border-radius: 99px; padding: 16px 28px; background: ${colors.pill};
    color: ${colors.text}; font: inherit; }
</style></head><body>
<span class="pill">${escapeHtml(badge)}</span>
<h1 lang="en">${escapeHtml(word.en)}</h1>
${word.ipa ? `<p class="dim">${escapeHtml(word.ipa)}</p>` : ""}
<p class="ru">${escapeHtml(word.ru)}</p>
${word.ex ? `<p class="dim" lang="en"><em>${escapeHtml(word.ex)}</em></p>` : ""}
<button id="say" data-word="${escapeHtml(word.en)}">🔊 Слушать</button>
<script>
  // Если синтез речи в WebView не запустился, просим Scriptable произнести слово самому.
  const button = document.getElementById("say");
  const native = () => { location.href = "scriptable:///speak"; };
  button.onclick = () => {
    if (!("speechSynthesis" in window)) return native();
    const phrase = new SpeechSynthesisUtterance(button.dataset.word);
    phrase.lang = "en-US";
    phrase.rate = 0.9;
    const timer = setTimeout(() => { speechSynthesis.cancel(); native(); }, 1500);
    phrase.onstart = () => clearTimeout(timer);
    speechSynthesis.cancel();
    speechSynthesis.speak(phrase);
  };
</script></body></html>`;
}

async function showCard(word, level) {
  const view = new WebView();
  view.shouldAllowRequest = (request) => {
    if (!request.url.startsWith("scriptable:")) return true;
    Speech.speak(word.en);
    return false;
  };
  await view.loadHTML(cardHtml(word, level));
  await view.present(true);
}

// ---------- Запуск ----------

async function main() {
  const now = new Date();
  const query = args.queryParameters || {};
  const level = parseLevel(args.widgetParameter || query.level);
  const family = config.widgetFamily || "medium";
  const words = await loadWords(level, now);
  const word = words && pickWord(words, now);

  if (!config.runsInWidget && word && query.action === "speak") {
    Speech.speak(word.en);
    return;
  }
  if (!config.runsInWidget && word && query.action === "card") {
    await showCard(word, level);
    return;
  }

  // Нажатие «Показать перевод» запоминаем до следующего слова.
  const revealFile = `daily-word-reveal-${level}.json`;
  if (args.widgetAction && args.widgetAction.id === "reveal") writeJson(revealFile, { slot: slotKey(now) });
  const opened = readJson(revealFile);
  const revealed = isRevealTime(now) || Boolean(opened && opened.slot === slotKey(now));

  const widget = word ? buildWidget(word, level, family, revealed, now) : buildOffline(level, family, now);
  if (config.runsInWidget) Script.setWidget(widget);
  else await widget.presentMedium();
}

await main();
Script.complete();
