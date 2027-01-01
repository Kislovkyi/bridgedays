/**
 * The planner of planner.py for the browser. Why it finds the best plan is written down there, and a test
 * compares the two: they have to give the same plans, also where several are equally good.
 *
 * Days are numbers here, counted from 1 January of the year.
 */

const DAY = 86_400_000;

/** One number for (days in breaks, fewer breaks, less leave), in this order. None of the later two gets to a million. */
const OFF = 1e7;
const BREAK = 1e4;

/** What a day is called on the calendar. */
export const dateOf = (year, day) => new Date(Date.UTC(year, 0, 1) + day * DAY);

/** Everybody is off on weekends and on 1 January, also on the one after the year. */
function isOffForAll(year, day) {
  const date = dateOf(year, day);
  return date.getUTCDay() % 6 === 0 || (date.getUTCMonth() === 0 && date.getUTCDate() === 1);
}

/**
 * The plan with the most days in breaks, as a list of first and last days.
 *
 * Each of `people` has a set of `holidays`, an amount of `leave` and a set of days that cost `half` a day.
 * With two of them, a break is off for both. Days for which `isBusy` is true are in no break.
 */
export function bestPlan({ year, people, atLeast, isBusy = () => false }) {
  const isFree = (day) => isOffForAll(year, day) || people.every(({ holidays }) => holidays.has(day));
  const days = daysToPlan(year, isFree);
  const free = days.map(isFree);
  const whole = people.some(({ half }) => half?.size) ? 2 : 1;
  const budgets = people.map(({ leave }) => Math.floor(leave * whole));
  const outOfReach = Math.max(...budgets) + 1;
  const offAnyway = days.map((day, i) => free[i] && !isBusy(day));
  const priceFor = ({ holidays, half }, day, i) => (isBusy(day) ? outOfReach : free[i] || holidays.has(day) ? 0 : half?.has(day) ? 1 : whole);

  // what everything before a day costs each of them, so that a break costs the difference between two of them
  const paid = people.map((person) => {
    const sums = [0];
    days.forEach((day, i) => sums.push(sums[i] + priceFor(person, day, i)));
    return sums;
  });
  const steps = people.map((_, i) => budgets.slice(i + 1).reduce((product, budget) => product * (budget + 1), 1));
  const place = (amounts) => amounts.reduce((sum, amount, i) => sum + amount * steps[i], 0);
  const purses = pursesOf(budgets, paid).map((left) => ({ left, at: place(left) }));
  const known = new Map();
  /** The places of all purses from which a cost can be paid. Few costs are different, so they are kept. */
  const enoughFor = (cost) => {
    const key = cost.join();
    if (!known.has(key)) known.set(key, Int32Array.from(purses.filter(({ left }) => left.every((has, i) => has >= cost[i])), ({ at }) => at));
    return known.get(key);
  };

  const size = place(budgets) + 1;
  const nothing = new Float64Array(size);
  const best = Array.from({ length: days.length + 2 }, () => nothing);
  const choice = days.map(() => new Map());

  for (let start = days.length - 1; start >= 0; start--) {
    best[start] = best[start + 1];
    if (start > 0 && offAnyway[start - 1]) continue; // not the start of a break but the middle of one
    const scores = (best[start] = best[start + 1].slice());

    for (let end = start + Math.max(atLeast, 1) - 1; end < days.length; end++) {
      if (offAnyway[end + 1]) continue; // the break would go on
      const cost = paid.map((sums) => sums[end + 1] - sums[start]);
      const total = cost.reduce((a, b) => a + b);
      const enough = enoughFor(cost);
      if (!enough.length) break;
      if (total === 0) continue;
      const spend = place(cost);
      const gain = (end - start + 1) * OFF - BREAK - total;
      const after = best[end + 2] ?? nothing;
      for (const at of enough) {
        const score = after[at - spend] + gain;
        if (score > scores[at]) {
          scores[at] = score;
          choice[start].set(at, { end, spend });
        }
      }
    }
  }

  const plan = [];
  for (let i = 0, at = place(budgets); i < days.length; ) {
    const step = choice[i].get(at);
    if (!step) {
      i++;
      continue;
    }
    plan.push([days[i], days[step.end]]);
    i = step.end + 2;
    at -= step.spend;
  }
  return plan;
}

/** What people can have left at the same time. Two of them nearly always spend the same, see planner.py. */
function pursesOf(budgets, paid) {
  let [least, most] = [0, 0];
  for (let day = 1; day < paid[0].length; day++) {
    const apart = paid[0][day] - paid[0][day - 1] - (paid.at(-1)[day] - paid.at(-1)[day - 1]);
    if (apart < 0) least += apart;
    else most += apart;
  }
  const all = budgets.reduce((lists, budget) => lists.flatMap((list) => Array.from({ length: budget + 1 }, (_, left) => [...list, left])), [[]]);
  return all.filter((left) => {
    const apart = budgets[0] - left[0] - (budgets.at(-1) - left.at(-1));
    return least <= apart && apart <= most;
  });
}

/** The year and the days off that touch it, because a break in late December may run into January. */
function daysToPlan(year, isFree) {
  let first = 0;
  let last = Math.round((Date.UTC(year, 11, 31) - Date.UTC(year, 0, 1)) / DAY);
  while (isFree(first - 1)) first--;
  while (isFree(last + 1)) last++;
  return Array.from({ length: last - first + 1 }, (_, i) => first + i);
}
