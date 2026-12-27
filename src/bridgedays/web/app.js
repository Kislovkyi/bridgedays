const TEXT = {
  de: {
    other: "English", state: "Bundesland", year: "Jahr", leave: "Urlaubstage", length: "Am Stück frei, mindestens",
    short: "4 Tage", week: "9 Tage", weeks: "16 Tage", free: "Wochenende und Feiertage", bridge: "Urlaub", work: "Arbeit",
    save: "In den Kalender", code: "Der Rechenweg und der Code",
    fine: "Schulferien und Feiertage einzelner Gemeinden sind nicht dabei, etwa Mariä Himmelfahrt in Teilen Bayerns.",
    headline: (leave, off, state) => `Aus ${leave} ${leave === 1 ? "Urlaubstag" : "Urlaubstagen"} werden ${state === "Saarland" ? "im" : "in"} ${state} ${off} freie Tage.`,
    nothing: (leave, length) => `${leave} ${leave === 1 ? "Urlaubstag reicht" : "Urlaubstage reichen"} nicht für ${length} Tage am Stück.`,
    cost: (n) => `${n} ${n === 1 ? "Urlaubstag" : "Urlaubstage"}`,
    rest: (n) => (n === 1 ? "Ein Urlaubstag bleibt übrig." : `${n} Urlaubstage bleiben übrig.`),
    event: (n) => `${n} Tage frei`, to: "bis", locale: "de-DE",
  },
  en: {
    other: "Deutsch", state: "State", year: "Year", leave: "Days of leave", length: "Off in one piece, at least",
    short: "4 days", week: "9 days", weeks: "16 days", free: "Weekends and holidays", bridge: "Leave", work: "Work",
    save: "Add to calendar", code: "How it works, and the code",
    fine: "School holidays are not included, nor are days off that only some towns have, such as Assumption Day in parts of Bavaria.",
    headline: (leave, off, state) => `${leave} ${leave === 1 ? "day" : "days"} of leave become ${off} days off in ${state}.`,
    nothing: (leave, length) => `${leave} ${leave === 1 ? "day of leave is" : "days of leave are"} not enough for ${length} days in one piece.`,
    cost: (n) => `${n} ${n === 1 ? "day" : "days"} of leave`,
    rest: (n) => (n === 1 ? "One day of leave is left." : `${n} days of leave are left.`),
    event: (n) => `${n} days off`, to: "to", locale: "en-GB",
  },
};

const local = (names) => names[language === "de" ? 0 : 1];
const $ = (id) => document.getElementById(id);
const DAY = 86_400_000;
const wanted = new URLSearchParams(location.hash.slice(1));
let language = wanted.get("lang") ?? (navigator.language.startsWith("de") ? "de" : "en");
let data;

const years = await (await fetch("years.json")).json();
$("year").replaceChildren(...years.map((year) => new Option(year)));
if (years.includes(Number(wanted.get("year")))) $("year").value = wanted.get("year");
await load();
$("state").replaceChildren(...Object.keys(data).map((code) => new Option(code, code)));
$("state").value = data[wanted.get("state")] ? wanted.get("state") : "NW";
if (wanted.get("leave")) $("leave").value = wanted.get("leave");
const length = document.querySelector(`[name=length][value="${Number(wanted.get("length"))}"]`);
if (length) length.checked = true;
translate();

$("choices").addEventListener("input", async (event) => {
  if (event.target.id === "year") await load();
  show();
});
$("choices").addEventListener("submit", (event) => event.preventDefault());
$("language").addEventListener("click", () => {
  language = language === "de" ? "en" : "de";
  translate();
});
$("save").addEventListener("click", save);

async function load() {
  data = await (await fetch(`${$("year").value}.json`)).json();
}

function translate() {
  const text = TEXT[language];
  document.documentElement.lang = language;
  for (const element of document.querySelectorAll("[data-text]")) element.textContent = text[element.dataset.text];
  for (const option of $("state").options) option.textContent = local(data[option.value].name);
  $("language").textContent = text.other;
  $("language").lang = language === "de" ? "en" : "de";
  show();
}

function chosen() {
  const year = Number($("year").value);
  const leave = Number($("leave").value);
  const size = document.querySelector("[name=length]:checked").value;
  const { name, holidays, plans } = data[$("state").value];
  const first = Date.UTC(year, 0, 1);
  const date = (day) => new Date(first + day * DAY);
  const isFree = (day) => [0, 6].includes(date(day).getUTCDay()) || day in holidays || (date(day).getUTCMonth() === 0 && date(day).getUTCDate() === 1);
  const breaks = plans[size][leave].map(([from, to]) => {
    const days = Array.from({ length: to - from + 1 }, (_, i) => from + i);
    return { from, to, days: days.length, leave: days.filter((day) => !isFree(day)), why: days.filter((day) => day in holidays && ![0, 6].includes(date(day).getUTCDay())) };
  });
  return { year, leave, size, name, holidays, breaks, date, isFree };
}

function show() {
  const text = TEXT[language];
  const plan = chosen();
  const { leave, size, name, breaks, holidays, date } = plan;
  const used = breaks.reduce((sum, b) => sum + b.leave.length, 0);
  const off = breaks.reduce((sum, b) => sum + b.days, 0);
  const format = new Intl.DateTimeFormat(text.locale, { weekday: "short", day: "numeric", month: "long", timeZone: "UTC" });

  $("leave-out").textContent = leave;
  $("headline").textContent = breaks.length ? text.headline(used, off, local(name)) : text.nothing(leave, size);
  $("rest").textContent = breaks.length && used < leave ? text.rest(leave - used) : "";
  $("save").disabled = !breaks.length;
  $("breaks").replaceChildren(
    ...breaks.map((b) => {
      const item = document.createElement("li");
      const reasons = b.why.map((day) => local(holidays[day]));
      item.append(
        create("strong", b.days),
        create("span", `${format.format(date(b.from))} ${text.to} ${format.format(date(b.to))}`),
        create("small", [text.cost(b.leave.length), ...reasons].join(", ")),
      );
      return item;
    }),
  );
  draw(plan, text);
  history.replaceState(null, "", `#${new URLSearchParams({ state: $("state").value, year: plan.year, leave, length: size, lang: language })}`);
}

function draw({ year, holidays, breaks, date, isFree }, text) {
  const taken = new Set(breaks.flatMap((b) => b.leave));
  const month = new Intl.DateTimeFormat(text.locale, { month: "short", timeZone: "UTC" });
  const cells = [];
  let laid = 0;
  for (let day = 0; date(day).getUTCFullYear() === year; day++) {
    const d = date(day);
    const [m, n] = [d.getUTCMonth(), d.getUTCDate()];
    if (n === 1) {
      const label = create("b", month.format(d).replace(".", ""));
      label.style.setProperty("--month", m + 1);
      cells.push(label);
    }
    const cell = create("i", n);
    const start = (new Date(Date.UTC(year, m, 1)).getUTCDay() + 6) % 7; // Monday first
    cell.style.setProperty("--month", m + 1);
    cell.style.setProperty("--column", start + n + 1);
    if (isFree(day)) {
      // an island has round shores, except where a bridge lands
      const land = (other) => isFree(other) || taken.has(other);
      cell.className = `off${land(day - 1) ? "" : " first"}${land(day + 1) ? "" : " last"}${day in holidays ? " holiday" : ""}`;
    } else if (taken.has(day)) {
      cell.className = "taken";
      cell.style.setProperty("--n", laid++);
    }
    if (day in holidays) cell.title = local(holidays[day]);
    cells.push(cell);
  }
  $("calendar").replaceChildren(...cells);
  $("calendar").setAttribute("aria-label", $("headline").textContent);
}

function save() {
  const { breaks, date, year } = chosen();
  const compact = (day) => date(day).toISOString().slice(0, 10).replaceAll("-", "");
  const stamp = new Date().toISOString().slice(0, 19).replace(/[-:]/g, "") + "Z";
  const events = breaks.flatMap((b) => [
    "BEGIN:VEVENT", `UID:${compact(b.from)}-${compact(b.to)}@bridgedays`, `DTSTAMP:${stamp}`, `DTSTART;VALUE=DATE:${compact(b.from)}`,
    `DTEND;VALUE=DATE:${compact(b.to + 1)}`, `SUMMARY:${TEXT[language].event(b.days)}`, "TRANSP:TRANSPARENT", "END:VEVENT",
  ]);
  const file = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//bridgedays//EN", ...events, "END:VCALENDAR", ""].join("\r\n");
  const link = create("a", "");
  link.href = URL.createObjectURL(new Blob([file], { type: "text/calendar" }));
  link.download = `bridgedays-${year}.ics`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
}

function create(tag, content) {
  const element = document.createElement(tag);
  element.textContent = content;
  return element;
}
