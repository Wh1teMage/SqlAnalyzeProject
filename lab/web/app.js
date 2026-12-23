const $ = (id) => document.getElementById(id);
const paths = {
  layers: "M2 7l10-5 10 5-10 5z M2 12l10 5 10-5 M2 17l10 5 10-5",
  search: "M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0 M16 16l6 6",
  db: "M3 6a9 4 0 1 0 18 0 9 4 0 1 0-18 0v12c0 5 18 5 18 0V6 M3 12c0 5 18 5 18 0",
  chart: "M3 3v18h18 M8 16v-5 M13 16V4 M18 16V8",
  power: "M12 2v10 M6 5a9 9 0 1 0 12 0",
  arrow: "M4 12h16 M14 6l6 6-6 6",
  play: "M6 3l14 9-14 9z",
  check: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M7 12l3 3 6-6",
  file: "M5 2h10l4 4v16H5z M9 10h6 M9 14h6 M9 18h4",
  lock: "M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0v3 M12 14v3",
  shuffle:
    "M3 6h2c6 0 8 12 14 12h2 M18 15l3 3-3 3 M3 18h2q2 0 4-3 M15 8q2-2 4-2h2 M18 3l3 3-3 3",
  tag: "M3 3h9l10 10-9 9L3 12z M8 7a1 1 0 1 0 0 2 1 1 0 1 0 0-2",
  more: "M9 5l7 7-7 7",
};
function icon(name) {
  return `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`;
}
document
  .querySelectorAll("[data-icon]")
  .forEach((i) => (i.innerHTML = icon(i.dataset.icon)));
const methods = {
  plain: [
    "Открытый текст",
    "file",
    "#357aca",
    "#e7f2ff",
    "PostgreSQL сравнивает открытые коды. Python проверяет полученные значения.",
  ],
  det: [
    "Детерминированное",
    "lock",
    "#7153d9",
    "#eee9ff",
    "Python шифрует код с тем же ключом. PostgreSQL ищет равные шифротексты, затем Python расшифровывает кандидатов.",
  ],
  rand: [
    "Вероятностное",
    "shuffle",
    "#e48a35",
    "#fff1df",
    "У каждой записи свой nonce. Сервер передаёт все строки без WHERE. Python расшифровывает каждую и сравнивает код.",
  ],
  tag: [
    "С меткой HMAC",
    "tag",
    "#119a89",
    "#def6f0",
    "Для вероятностной схемы с меткой клиент вычисляет HMAC. PostgreSQL отбирает строки по метке, Python расшифровывает и проверяет их.",
  ],
};
const count = (n) => n.toLocaleString("ru-RU");
const ms = (n) => n.toFixed(3).replace(".", ",") + " мс";
let current = { code: "C042", size: 10000, repeats: 3 };
let results = [];
let metric = "median_ms";
let page = 0;
let filtered = false;
let rows = [];
let stopped = false;

async function request(path, data = {}) {
  const response = await fetch("/" + path, {
    method: "POST",
    headers: { "X-Lab": "1", "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error);
  return result;
}
async function runTask(message, action) {
  $("error").hidden = true;
  $("busy").textContent = message;
  $("busy").hidden = false;
  document
    .querySelectorAll("header,section")
    .forEach((el) => (el.inert = true));
  try {
    await action();
  } catch (error) {
    $("error").textContent =
      error instanceof TypeError
        ? "Нет связи с приложением. Перезапустите приложение и обновите страницу."
        : error.message;
    $("error").hidden = false;
  } finally {
    $("busy").hidden = true;
    document
      .querySelectorAll("header,section")
      .forEach((el) => (el.inert = false));
  }
}
function selectButton(key, value) {
  document
    .querySelectorAll("[data-" + key + "]")
    .forEach((el) => el.classList.toggle("active", el.dataset[key] === value));
}
function compare() {
  const options = {
    code: $("code").value.toUpperCase(),
    size: +$("size").value,
    repeats: +$("repeats").value,
  };
  runTask(
    "PostgreSQL · Подготовка данных и проверка четырёх методов…",
    async () => {
      const data = await request("search", options);
      current = options;
      results = data.results;
      $("status").textContent = "PostgreSQL " + data.version;
      selectButton("code", current.code);
      renderComparison();
    },
  );
}
function renderComparison() {
  const time = metric === "median_ms";
  const maximum = Math.max(...results.map((row) => row[metric]));
  const matches = results[0].matches;
  $("verified").innerHTML = icon("check") + "Выдача совпадает";
  $("comparison").innerHTML =
    `<div class="columns"><span>Метод хранения</span><span>${time ? "Медиана времени" : "Получено строк"}</span><span>${time ? "Получено строк" : "Медиана"}</span><span>План PostgreSQL</span></div>` +
    results
      .map((r, i) => {
        const [name, glyph, color, tint] = methods[r.method];
        const width = maximum ? (100 * r[metric]) / maximum : 0;
        return `<button class="entry" data-result="${i}" style="--color:${color};--tint:${tint}">
        <div class="method"><span class="badge">${icon(glyph)}</span><div><strong>${name}</strong><small>orders_${r.method}</small></div></div>
        <div class="time"><div class="track"><div class="bar" style="width:${width}%;${width ? "" : "min-width:0"}"></div></div>${time ? ms(r.median_ms) : count(r.fetched)}</div>
        <span class="taken" data-label="${time ? "Получено строк" : "Медиана"}">${time ? count(r.fetched) : ms(r.median_ms)}</span>
        <span class="plan">${r.plan_type}</span>${icon("more")}</button>`;
      })
      .join("") +
    `<div class="explain">${current.code} · Заказов в таблице: ${count(current.size)} · Повторов: ${current.repeats}. Время включает обработку в Python. Нажмите на метод, чтобы открыть SQL и план.</div>`;
  $("comparison")
    .querySelectorAll("[data-result]")
    .forEach(
      (btn) => (btn.onclick = () => showPlan(results[btn.dataset.result])),
    );
  $("found").textContent =
    current.code + " · Найдено заказов: " + count(matches);
  $("summary").textContent =
    "Без метки Python проверил все " +
    count(current.size) +
    " строк. По метке HMAC сервер передал " +
    count(matches) +
    ".";
  $("results").hidden = false;
}
function showPlan(result) {
  const method = methods[result.method];
  const scan = result.plan.Plan;
  const index = scan.Plans?.[0]?.["Index Name"] || scan["Index Name"];
  $("detail").innerHTML =
    `<h2>${method[0]} · ${current.code}</h2><p>${method[4]}</p>
    <h3>Запрос приложения</h3><pre id="sql"></pre>
    <h3>${result.plan_type} ${index ? " · " + index : ""}</h3>
    <p>Получено строк: ${count(result.fetched)} · Найдено: ${count(result.matches)}</p>
    <p>Медиана: ${ms(result.median_ms)} · P95: ${ms(result.p95_ms)}</p>
    <p>Время сервера в отдельном EXPLAIN: ${ms(result.server_ms)}. Попаданий в кеш: ${result.hit_blocks}, прочитано блоков: ${result.read_blocks}.</p>
    <details><summary>Полный план EXPLAIN ANALYZE</summary><pre id="plan"></pre></details>`;
  $("sql").textContent = result.sql
    .replace(" FROM ", "\nFROM ")
    .replace(" WHERE ", "\nWHERE ");
  $("plan").textContent = JSON.stringify(result.plan, null, 2);
  $("dialog").showModal();
}
function showOrder(order) {
  $("detail").innerHTML = `<h2>Заказ № ${order.order_id} · ${order.code}</h2>
    <p>Двоичные значения показаны в шестнадцатеричном виде. В rand_key хранится nonce, секретные ключи остаются в Python.</p>
    <h3>Детерминированное шифрование</h3><pre>${order.det}</pre>
    <h3>Вероятностное шифрование</h3><pre>${order.rand}\nnonce: ${order.nonce}</pre>
    <h3>Вероятностное шифрование с меткой</h3><pre>${order.tagged}\nnonce: ${order.tagged_nonce}</pre>
    <h3>Метка HMAC-SHA-256</h3><pre>${order.tag}</pre>`;
  $("dialog").showModal();
}
function loadData(number, onlyMatches) {
  runTask("Чтение таблиц PostgreSQL…", async () => {
    const data = await request("data", {
      ...current,
      page: number,
      filtered: onlyMatches,
    });
    page = number;
    filtered = onlyMatches;
    rows = data.rows;
    $("filtered").textContent = "Клиент " + current.code;
    $("filtered").classList.toggle("active", filtered);
    $("all").classList.toggle("active", !filtered);
    $("orders").innerHTML =
      rows
        .map((r, i) => {
          const repeated = (key) =>
            rows.some((other) => other !== r && other[key] === r[key])
              ? "same"
              : "";
          return (
            `<tr data-row="${i}"><td><button>№ ${r.order_id}</button></td><td class="${repeated("code")}">${r.code}</td>` +
            ["det", "rand", "tagged", "tag"]
              .map(
                (key) =>
                  `<td class="${repeated(key)}">${r[key].slice(0, 12)}</td>`,
              )
              .join("") +
            "</tr>"
          );
        })
        .join("") ||
      '<tr><td colspan="6">Для этого кода нет заказов.</td></tr>';
    $("orders")
      .querySelectorAll("tr[data-row]")
      .forEach((tr) => (tr.onclick = () => showOrder(rows[tr.dataset.row])));
    $("back").disabled = page === 0;
    $("next").disabled = page * 10 + 10 >= data.total;
    $("pages").textContent = data.total
      ? `${page * 10 + 1}–${page * 10 + rows.length} из ${count(data.total)}`
      : "0 заказов";
    $("storage").innerHTML =
      "<tr><th>Таблица и поле</th><th>Уникальных</th><th>Макс. группа</th><th>Размер таблицы</th><th>Из них индексы</th></tr>" +
      ["plain", "det", "rand", "tag_ct", "tag"]
        .map((key) => {
          const method = key === "tag_ct" ? "tag" : key;
          const f = data.frequencies.find((row) => row.field === key);
          const s = data.storage.find((row) => row.method === method);
          const field =
            key === "plain" ? "code" : key === "tag" ? "tag" : "cyphered_code";
          return `<tr><td>orders_${method}.${field}</td><td>${count(f.distinct_values)}</td><td>${count(f.largest_group)}</td><td>${count(s.total_bytes / 1024)} КиБ</td><td>${count(s.index_bytes / 1024)} КиБ</td></tr>`;
        })
        .join("");
  });
}
function openTab(name, onlyMatches = false) {
  selectButton("tab", name);
  document
    .querySelectorAll("section")
    .forEach((el) => (el.hidden = el.id !== name));
  window.scrollTo(0, 0);
  if (name === "data") loadData(0, onlyMatches);
  if (name === "search" && !results.length) compare();
}
document
  .querySelectorAll("[data-tab]")
  .forEach((el) => (el.onclick = () => openTab(el.dataset.tab)));
document.querySelectorAll("[data-code]").forEach(
  (el) =>
    (el.onclick = () => {
      $("code").value = el.dataset.code;
      compare();
    }),
);
document.querySelectorAll("[data-metric]").forEach(
  (el) =>
    (el.onclick = () => {
      metric = el.dataset.metric;
      selectButton("metric", metric);
      renderComparison();
    }),
);
$("form").onsubmit = (e) => {
  e.preventDefault();
  compare();
};
$("show").onclick = () => openTab("data", true);
$("all").onclick = () => loadData(0, false);
$("filtered").onclick = () => loadData(0, true);
$("back").onclick = () => loadData(page - 1, filtered);
$("next").onclick = () => loadData(page + 1, filtered);
$("close").onclick = () => $("dialog").close();
function estimate() {
  const total = (+$("batch").value ? 12 : 24) * +$("rounds").value;
  $("estimate").textContent =
    "Измеряемых поисков: " + total + " · 4 метода · 3 кода клиента";
}
$("batch").onchange = $("rounds").onchange = estimate;
$("run").onclick = () =>
  runTask(
    "Идут измерения. Полный эксперимент может занять несколько минут…",
    async () => {
      results = [];
      $("results").hidden = $("saved").hidden = true;
      const data = await request("experiment", {
        size: +$("batch").value,
        repeats: +$("rounds").value,
      });
      $("finished").textContent = "Готово · Проверено поисков: " + data.total;
      $("path").textContent = "Отчёт, CSV и JSON сохранены в " + data.folder;
      $("saved").hidden = false;
    },
  );
$("stop").onclick = async () => {
  if (
    !confirm(
      "Завершить сеанс и удалить временную базу? Сохранённые отчёты останутся на диске.",
    )
  )
    return;
  await request("stop");
  stopped = true;
  document.body.innerHTML =
    '<main class="wrap"><h1>Сеанс завершён</h1><p>Вкладку можно закрыть. Для новой проверки запустите приложение заново.</p></main>';
};
setInterval(() => {
  if (!stopped)
    request("ping").catch(() => ($("status").textContent = "Нет связи"));
}, 20000);
estimate();
compare();
