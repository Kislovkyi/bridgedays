# bridgedays

Tell it where in Germany you work and how many days of leave you have. It tells you when to take them.

<a href="https://kislovkyi.github.io/bridgedays/"><picture>
  <source media="(prefers-reduced-motion: reduce) and (prefers-color-scheme: dark)" srcset="docs/images/cover-dark.png">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/images/cover-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/cover-dark.webp">
  <img src="docs/images/cover-light.webp" alt="A calendar of 2027. Around weekends and public holidays, 30 days of leave appear one by one and turn into 62 days off." width="100%">
</picture></a>

**[Plan your year](https://kislovkyi.github.io/bridgedays/)**, in English or German.

With 30 days of leave you can be off for 62 days in Saxony in 2027, and in no piece shorter than nine days:

<!-- rehearse docs/images/terminal.svg columns=122
$ bridgedays SN --year 2027 --leave 30
-->
<img src="docs/images/terminal.svg" alt="bridgedays in the terminal: six breaks between 9 and 16 days, and a calendar of the year with the days of leave in colour" width="100%">

## Use it in the terminal

```sh
uvx --from git+https://github.com/Kislovkyi/bridgedays bridgedays BY --leave 28
```

| Option | |
| --- | --- |
| `--at-least 4` | how long a break should be. 4 finds the classic bridge days, 9 is a week with both weekends, 16 is two |
| `--busy 2027-06-01:2027-07-15` | when you cannot leave |
| `--free 24.12.` | days your employer gives you for free |
| `--half 31.12.` | days that cost only half a day of leave |
| `--with BE:28` | plan for two, see below. The number is that person's leave, if it is not the same |
| `--plans 3` | the best plan and two others, see below |
| `--ics plan.ics` | puts the breaks into your calendar |

There are no dependencies, it only needs Python 3.11.

**For two.** One works in Bavaria, one in Berlin, and they want to be away at the same time. The best plan for each of them alone has more than 60 days off in 2027, but only 40 of those days are the same. Planned together it is 62:

<!-- rehearse columns=110 -->
```console
$ bridgedays BY --with BE --year 2027 | head -8
Bavaria and Berlin, 2027: 29 and 30 days of leave become 62 days off together

  Fri 01 Jan to Sun 10 Jan  10 days off for  4 and  5 days of leave  New Year's Day, Epiphany (BY)
  Sat 06 Mar to Sun 14 Mar   9 days off for  5 and  4 days of leave  International Women's Day (BE)
  Sat 20 Mar to Sun 04 Apr  16 days off for  8 and  8 days of leave  Good Friday, Easter Monday
  Sat 01 May to Sun 09 May   9 days off for  4 and  4 days of leave  Ascension Day
  Sat 15 May to Sun 23 May   9 days off for  4 and  4 days of leave  Whit Monday
  Sat 30 Oct to Sun 07 Nov   9 days off for  4 and  5 days of leave  All Saints' Day (BY)
```

On Epiphany the one in Bavaria is off anyway, and the one in Berlin takes a day of leave. The page plans for one person only.

**If a colleague was faster.** `--plans 3` shows two more plans. Each takes no more than half of the leave on the days of the plans before it, and is the best one that does. That costs little: with 30 days of leave in 2027 the second plan is [at most two days shorter](tests/test_planner.py) than the best one, in every state, and the third at most three. The page shows only the best one.

## What is the best plan?

The obvious goal is as many days off as possible. It is also pointless: every day of leave adds exactly one day off, no matter where you put it. A random plan is as good as any other.

What people want is time off *in one piece*. So the planner counts only breaks that reach a certain length, and looks for the plan with the most days in them. A lonely Friday no longer counts, the week around Ascension Day does.

There are about 10<sup>39</sup> ways to spread 30 days of leave over a year. The planner goes through the calendar once, from December to January, and remembers the best plan for every number of days that could be left: a [knapsack problem](https://en.wikipedia.org/wiki/Knapsack_problem) with a calendar in it, solved in a hundredth of a second. See [`planner.py`](src/bridgedays/planner.py).

![The page for Saxony with all controls](docs/images/page.png)

## Is it right?

- The holidays follow the rules of all 16 states, including Easter. The tests compare them with the independent [`holidays`](https://github.com/vacanza/holidays) package for every state and every year up to 2040, the two holidays that exist only once in Berlin included.
- [300 random cases](tests/test_planner.py) take a state, a year and a few weeks with busy or half days in them, try every combination of up to two or three days of leave and check that the planner finds the same maximum. For the whole year they do the same with one day. [300 more](tests/test_planner.py) do it for two people with different holidays, leave and half days, and 150 for the second and the third plan.
- Why nothing better can exist for 30 days either is written down in three sentences in [`planner.py`](src/bridgedays/planner.py).

It leaves out school holidays and what only applies in some towns, like Assumption Day in parts of Bavaria.

## How the page works

It has no server. The page loads the holidays of all states, and [`planner.js`](src/bridgedays/web/planner.js) does in the browser what `planner.py` does in the terminal, in a few milliseconds. In the middle of a year it plans from today on, because nobody can take leave in a week that is over.

Two planners could slowly drift apart. So a [test](tests/test_browser.py) plans everything there is to choose on the page for 2027 with both: 16 states, every number of days up to 40, three lengths and three prices of 24 and 31 December, 5,904 plans. Another one takes 300 random cases with busy weeks, half days and a second person. The plans have to be the same, also where others would be just as good.

## License

[MIT](LICENSE). The typeface Overpass is under the [Open Font License](src/bridgedays/web/OFL.txt).
