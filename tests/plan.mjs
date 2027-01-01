/** Reads what should be planned from the standard input and writes what the planner of the page makes of it. */
import { text } from "node:stream/consumers";
import { bestPlan } from "../src/bridgedays/web/planner.js";

const cases = JSON.parse(await text(process.stdin));
const plans = cases.map(({ busy, people, ...rest }) => {
  const taken = new Set(busy);
  return bestPlan({
    ...rest,
    people: people.map(({ holidays, leave, half }) => ({ holidays: new Set(holidays), leave, half: new Set(half) })),
    isBusy: (day) => taken.has(day),
  });
});
console.log(JSON.stringify(plans));
