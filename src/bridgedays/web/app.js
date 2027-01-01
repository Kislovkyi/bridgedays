import { bestPlan, dateOf } from "./planner.js";

const TEXT = {
  de: {
    other: "English", state: "Bundesland", year: "Jahr", leave: "Urlaubstage", left: "Übrige Urlaubstage", length: "Am Stück frei, mindestens",
    short: "4 Tage", week: "9 Tage", weeks: "16 Tage", eves: "24. und 31. Dezember kosten je", wholeDay: "1 Tag", halfDay: "½ Tag", noDay: "nichts", free: "Wochenende und Feiertage", bridge: "Urlaub", work: "Arbeit",
    save: "In den Kalender", code: "Der Rechenweg und der Code",
    fine: "Schulferien und Feiertage einzelner Gemeinden sind nicht dabei, etwa Mariä Himmelfahrt in Teilen Bayerns.",
    headline: (leave, off, state) => `Aus ${number(leave)} ${leave === 1 ? "Urlaubstag" : "Urlaubstagen"} werden ${state === "Saarland" ? "im" : "in"} ${state} ${off} freie Tage.`,
    nothing: (leave, length) => `${leave} ${leave === 1 ? "Urlaubstag reicht" : "Urlaubstage reichen"} nicht für ${length} Tage am Stück.`,
    cost: (n) => `${number(n)} ${n === 1 ? "Urlaubstag" : "Urlaubstage"}`,
    rest: (n) => (n === 0.5 ? "Ein halber Urlaubstag bleibt übrig." : n === 1 ? "Ein Urlaubstag bleibt übrig." : `${number(n)} Urlaubstage bleiben übrig.`),
    from: (day) => `Geplant ab heute, dem ${day}. Was davor liegt, ist vorbei.`,
    event: (n) => `${n} Tage frei`, to: "bis", locale: "de-DE",
  },
  en: {
    other: "Deutsch", state: "State", year: "Year", leave: "Days of leave", left: "Days of leave left", length: "Off in one piece, at least",
    short: "4 days", week: "9 days", weeks: "16 days", eves: "24 and 31 December each cost", wholeDay: "1 day", halfDay: "½ day", noDay: "nothing", free: "Weekends and holidays", bridge: "Leave", work: "Work",
    save: "Add to calendar", code: "How it works, and the code",
    fine: "School holidays are not included, nor are days off that only some towns have, such as Assumption Day in parts of Bavaria.",
    headline: (leave, off, state) => `${number(leave)} ${leave === 1 ? "day of leave becomes" : "days of leave become"} ${off} days off in ${state}.`,
    nothing: (leave, length) => `${leave} ${leave === 1 ? "day of leave is" : "days of leave are"} not enough for ${length} days in one piece.`,
    cost: (n) => `${number(n)} ${n === 1 ? "day" : "days"} of leave`,
    rest: (n) => (n === 0.5 ? "Half a day of leave is left." : n === 1 ? "One day of leave is left." : `${number(n)} days of leave are left.`),
    from: (day) => `Planned from today, ${day}. Earlier days are over.`,
    event: (n) => `${n} days off`, to: "to", locale: "en-GB",
  },
};

const local = (names) => names[language === "de" ? 0 : 1];
const number = (n) => n.toLocaleString(TEXT[language].locale);
const $ = (id) => document.getElementById(id);
const choice = (name) => document.querySelector(`[name=${name}]:checked`).value;
const json = async (file) => (await fetch(file)).json();
const DAY = 86_400_000;
const wanted = new URLSearchParams(location.hash.slice(1));
let language = wanted.get("lang") ?? (navigator.language.startsWith("de") ? "de" : "en");
let data;

const years = await json("years.json");
$("year").replaceChildren(...years.map((year) => new Option(year)));
if (years.includes(Number(wanted.get("year")))) $("year").value = wanted.get("year");
for (const radio of document.querySelectorAll("[type=radio]")) if (wanted.get(radio.name) === radio.value) radio.checked = true;
await load();
$("state").replaceChildren(...Object.keys(data.states).map((code) => new Option(code, code)));
$("state").value = data.states[wanted.get("state")] ? wanted.get("state") : "NW";
if (wanted.get("leave")) $("leave").value = wanted.get("leave");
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

/** The holidays of a year in every state. */
async function load() {
  const year = $("year").value;
  const states = await json(`${year}.json`);
  // whoever clicks faster than the files arrive wants to see the last choice
  if (year === $("year").value) data = { year: Number(year), states };
}

/** Today as a number like all days in here: 0 is 1 January, and before the year it is negative. */
function todayIn(year) {
  const now = new Date();
  return Math.round((Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()) - Date.UTC(year, 0, 1)) / DAY);
}

function translate() {
  const text = TEXT[language];
  document.documentElement.lang = language;
  for (const element of document.querySelectorAll("[data-text]")) element.textContent = text[element.dataset.text];
  for (const option of $("state").options) option.textContent = local(data.states[option.value].name);
  $("language").textContent = text.other;
  $("language").lang = language === "de" ? "en" : "de";
  show();
}

function chosen() {
  const { year } = data;
  const eves = choice("eves");
  const leave = Number($("leave").value);
  const size = choice("length");
  const { name, holidays } = data.states[$("state").value];
  const date = (day) => dateOf(year, day);
  const both = [24, 31].map((day) => Math.round((Date.UTC(year, 11, day) - Date.UTC(year, 0, 1)) / DAY));
  const isEve = (day) => both.includes(day);
  const isFree = (day) =>
    [0, 6].includes(date(day).getUTCDay()) || day in holidays || (date(day).getUTCMonth() === 0 && date(day).getUTCDate() === 1) || (eves === "free" && isEve(day));
  const isHalf = (day) => eves === "half" && isEve(day) && !isFree(day);
  const today = todayIn(year);
  const person = { holidays: new Set(Object.keys(holidays).map(Number).concat(eves === "free" ? both : [])), leave, half: new Set(eves === "half" ? both : []) };
  // nobody gets leave for a day that has begun, but a day off can be the first one of a break
  const isBusy = (day) => day < today || (day === today && !isFree(day));
  const breaks = bestPlan({ year, people: [person], atLeast: Number(size), isBusy }).map(([from, to]) => {
    const days = Array.from({ length: to - from + 1 }, (_, i) => from + i);
    const leave = days.filter((day) => !isFree(day));
    return { from, to, days: days.length, leave, cost: leave.length - leave.filter(isHalf).length / 2, why: days.filter((day) => day in holidays && ![0, 6].includes(date(day).getUTCDay())) };
  });
  return { year, eves, leave, size, name, holidays, breaks, today, date, isFree, isHalf };
}

function show() {
  const text = TEXT[language];
  const plan = chosen();
  const { leave, size, name, breaks, holidays, today, date } = plan;
  const used = breaks.reduce((sum, b) => sum + b.cost, 0);
  const off = breaks.reduce((sum, b) => sum + b.days, 0);
  const format = new Intl.DateTimeFormat(text.locale, { weekday: "short", day: "numeric", month: "long", timeZone: "UTC" });

  $("leave-out").textContent = leave;
  $("headline").textContent = breaks.length ? text.headline(used, off, local(name)) : text.nothing(leave, size);
  $("rest").textContent = breaks.length && used < leave ? text.rest(leave - used) : "";
  $("save").disabled = !breaks.length;
  $("leave-name").textContent = today > 0 ? text.left : text.leave;
  $("from").textContent = today > 0 ? text.from(new Intl.DateTimeFormat(text.locale, { day: "numeric", month: "long", timeZone: "UTC" }).format(date(today))) : "";
  $("breaks").replaceChildren(
    ...breaks.map((b) => {
      const item = document.createElement("li");
      const reasons = b.why.map((day) => local(holidays[day]));
      item.append(
        create("strong", b.days),
        create("span", `${format.format(date(b.from))} ${text.to} ${format.format(date(b.to))}`),
        create("small", [text.cost(b.cost), ...reasons].join(", ")),
      );
      return item;
    }),
  );
  draw(plan, text);
  history.replaceState(null, "", `#${new URLSearchParams({ state: $("state").value, year: plan.year, leave, length: size, eves: plan.eves, lang: language })}`);
}

function draw({ year, holidays, breaks, today, date, isFree, isHalf }, text) {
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
      cell.className = isHalf(day) ? "taken half" : "taken";
      cell.style.setProperty("--n", laid++);
    }
    if (day < today) cell.classList.add("over");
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
