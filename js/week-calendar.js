// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Jose Miguel Hernandez
/**
 * Week calendar: the weeks of one month, numbered from the first week that contains a chosen
 * weekday, so that "the second week" or "weeks 1 and 3" can be read off as dates.
 *
 *   node js/week-calendar.js 2031 4 --anchor Thursday --day Monday,Saturday --grid
 *
 * Definition
 * - Every week runs Sunday to Saturday. Week N holds the month's N-th anchor weekday, so a month has
 *   4 or 5 numbered weeks, and week 5 exists exactly when js/nth-week.js finds a fifth one.
 * - Week 1 can start in the month before, and the last week can end in the month after. Days of
 *   the month before week 1 or after the last week belong to no numbered week; they are listed.
 *
 * Input rules (a run that breaks one prints a message and the usage to standard error, prints
 * nothing to standard output, and exits 1)
 * - The year (1583 to 9999), then the month (1 to 12); flags may come before or after them.
 * - --anchor, required: one weekday name, full or short, in any case.
 * - --day: weekday names, comma-separated, printed once each, Sunday first. --grid adds the grid.
 * - Every flag is given once. Spaces around a value are ignored; a tab or line break is an error.
 *
 * Dates are calendar dates in UTC arithmetic, so they print the same in every time zone, and use
 * today's Gregorian rules for every year (the proleptic Gregorian calendar).
 *
 * weeksOfMonth() computes, parseArgs() reads the command line, formatReport() builds the text, and
 * utils/cli.js runs it.
 */

const {
  weekdayNames,
  monthNames,
  daysInMonth,
  getNthOccurrenceDate,
  addDays,
  formatDayLong,
} = require('./utils/date');
const {
  LABEL,
  MIN_YEAR,
  MAX_YEAR,
  trimSpaces,
  parseYear,
  weekdayOrdinal,
  parseList,
  quoteAll,
  runCli,
} = require('./utils/cli');

const NAME = 'week-calendar';
const MISSING_YEAR_MONTH = `${NAME}: the year and the month are required, in that order; for example, 2031 4 for April 2031.`;
const MISSING_ANCHOR = `${NAME}: the anchor weekday is required; give --anchor <name> (for example, --anchor Thursday).`;

/**
 * The usage text, for --help and after a refusal. Ends in one line break.
 * @returns {string}
 */
function helpText() {
  return `Usage: node week-calendar.js <year> <month> --anchor <weekday> [--day <weekdays>] [--grid]

Lists the weeks of one month. Week 1 is the first Sunday-to-Saturday week that contains
the anchor weekday, week 2 is the week after it, and so on; a month has 4 or 5 numbered weeks.

Arguments:
  <year>      Whole year from ${MIN_YEAR} to ${MAX_YEAR} (Gregorian calendar)
  <month>     Whole number from 1 (January) to 12 (December)

Options:
  --anchor    The weekday that week 1 must contain, for example Thursday or Thu (required)
  --day       Also print the date of each of these weekdays in every week,
              for example Monday or Mon,Sat
  --grid      Also print the month as a grid, one row per week
  -h, --help  Show this help

Spaces around a value or a list item are ignored; a tab or line break is an error.
Each flag is given once. Dates are calendar dates, the same in every time zone.
`;
}

/**
 * The numbered weeks of a month.
 * @param {number} year
 * @param {number} monthIndex 0 (January) to 11 (December)
 * @param {number} anchorOrdinal 0 (Sunday) to 6 (Saturday)
 * @returns {{ week: number, start: Date, end: Date }[]} 4 or 5 weeks; Dates at UTC midnight,
 *   start a Sunday and end the Saturday six days later.
 */
function weeksOfMonth(year, monthIndex, anchorOrdinal) {
  const weeks = [];
  for (let n = 1; ; n++) {
    const anchorDate = getNthOccurrenceDate(year, monthIndex, anchorOrdinal, n);
    if (anchorDate === null) break;
    const start = addDays(anchorDate, -anchorDate.getUTCDay());
    weeks.push({ week: n, start, end: addDays(start, 6) });
  }
  return weeks;
}

/**
 * Parse the command-line arguments. Returns an error message, or the settings to run with.
 * @param {string[]} args Arguments after the script path.
 * @returns {{ error: string } | { year: number, month: number, anchor: number, days: number[], grid: boolean }}
 */
function parseArgs(args) {
  const given = {};
  let grid = false;
  const words = [];
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    if (a === '--grid') {
      if (grid) return { error: `${NAME}: --grid is given more than once.` };
      grid = true;
    } else if (a === '--anchor' || a === '--day') {
      if (Object.hasOwn(given, a)) return { error: `${NAME}: ${a} is given more than once.` };
      const v = args[i + 1];
      if (v === undefined || v.startsWith('--')) return { error: `${NAME}: ${a} needs a value.` };
      given[a] = v;
      i++;
    } else if (a.startsWith('-') || words.length === 2) {
      return { error: `${NAME}: unknown argument ${JSON.stringify(a)}.` };
    } else {
      words.push(a);
    }
  }
  if (words.length < 2) return { error: MISSING_YEAR_MONTH };

  const year = parseYear(words[0]);
  if (year === undefined) {
    return {
      error: `${NAME}: the year must be a whole year from ${MIN_YEAR} to ${MAX_YEAR} (Gregorian calendar); got ${JSON.stringify(words[0])}.`,
    };
  }
  const monthText = trimSpaces(words[1]);
  const month = /^[0-9]{1,2}$/.test(monthText) ? Number(monthText) : NaN;
  if (!(month >= 1 && month <= 12)) {
    return {
      error: `${NAME}: the month must be a whole number from 1 (January) to 12 (December); got ${JSON.stringify(words[1])}.`,
    };
  }

  if (!Object.hasOwn(given, '--anchor')) return { error: MISSING_ANCHOR };
  const anchor = weekdayOrdinal(given['--anchor']);
  if (anchor === undefined) {
    return {
      error: `${NAME}: --anchor takes one weekday name, like Thursday or Thu; got ${JSON.stringify(given['--anchor'])}.`,
    };
  }

  let days = [];
  if (Object.hasOwn(given, '--day')) {
    const { values, bad } = parseList(given['--day'], weekdayOrdinal);
    if (bad.length > 0) {
      return {
        error: `${NAME}: unknown weekday name ${quoteAll(bad)} in --day ${JSON.stringify(given['--day'])}; use names like Monday or Mon.`,
      };
    }
    days = values.sort((a, b) => a - b);
  }

  return { year, month, anchor, days, grid };
}

/**
 * Describe a run of days: `none`, one date, or `first - last`.
 * @param {Date | null} first
 * @param {Date | null} last
 * @returns {string}
 */
function formatSpan(first, last) {
  if (first === null) return 'none';
  if (first.getTime() === last.getTime()) return formatDayLong(first);
  return `${formatDayLong(first)} - ${formatDayLong(last)}`;
}

/**
 * The month as a grid: one row per Sunday-to-Saturday row, from the row that holds the 1st to the
 * row that holds the last day. A row that starts a numbered week is labelled with it.
 * @param {number} year
 * @param {number} monthIndex
 * @param {{ week: number, start: Date, end: Date }[]} weeks
 * @returns {string[]} Lines, without trailing spaces.
 */
function gridLines(year, monthIndex, weeks) {
  const lines = [`${monthNames[monthIndex]} ${year}`];
  lines.push(
    '      ' +
      weekdayNames.map((n) => ` ${n.slice(0, 3)}`).join('')
  );
  const firstDay = new Date(Date.UTC(year, monthIndex, 1));
  const total = daysInMonth(year, monthIndex);
  let rowStart = addDays(firstDay, -firstDay.getUTCDay());
  for (;;) {
    const match = weeks.find((w) => w.start.getTime() === rowStart.getTime());
    let line = match ? `Week ${match.week}` : '      ';
    for (let i = 0; i < 7; i++) {
      const cell = addDays(rowStart, i);
      const inMonth = cell.getUTCMonth() === monthIndex && cell.getUTCFullYear() === year;
      line += inMonth ? String(cell.getUTCDate()).padStart(4, ' ') : '    ';
    }
    lines.push(line.replace(/ +$/, ''));
    if (addDays(rowStart, 6).getTime() >= Date.UTC(year, monthIndex, total)) break;
    rowStart = addDays(rowStart, 7);
  }
  return lines;
}

/**
 * The whole text a good run writes to stdout.
 * @param {{ year: number, month: number, anchor: number, days: number[], grid: boolean }} settings
 * @returns {string}
 */
function formatReport(settings) {
  const { year, month, anchor, days, grid } = settings;
  const monthIndex = month - 1;
  const monthLabel = `${monthNames[monthIndex]} ${year}`;
  const anchorName = weekdayNames[anchor];
  const weeks = weeksOfMonth(year, monthIndex, anchor);

  const lines = [
    `Weeks of ${monthLabel}, numbered from the first week that contains a ${anchorName}`,
    'Each week runs Sunday to Saturday.',
    '',
  ];
  for (const w of weeks) {
    lines.push(`Week ${w.week}: ${formatDayLong(w.start)} - ${formatDayLong(w.end)}`);
    for (const d of days) {
      lines.push(`  ${weekdayNames[d]}: ${formatDayLong(addDays(w.start, d))}`);
    }
  }
  lines.push('');
  lines.push(
    `${monthLabel} has ${weeks.length} ${anchorName}s, so it has ${weeks.length} numbered weeks.`
  );

  const firstOfMonth = new Date(Date.UTC(year, monthIndex, 1));
  const lastOfMonth = new Date(Date.UTC(year, monthIndex, daysInMonth(year, monthIndex)));
  const firstWeek = weeks[0];
  const lastWeek = weeks[weeks.length - 1];
  const hasBefore = firstWeek.start.getTime() > firstOfMonth.getTime();
  const hasAfter = lastWeek.end.getTime() < lastOfMonth.getTime();
  lines.push(
    `Days of ${monthLabel} before week 1: ${formatSpan(
      hasBefore ? firstOfMonth : null,
      hasBefore ? addDays(firstWeek.start, -1) : null
    )}.`
  );
  lines.push(
    `Days of ${monthLabel} after week ${lastWeek.week}: ${formatSpan(
      hasAfter ? addDays(lastWeek.end, 1) : null,
      hasAfter ? lastOfMonth : null
    )}.`
  );

  if (grid) {
    lines.push('');
    for (const g of gridLines(year, monthIndex, weeks)) lines.push(g);
  }
  return lines.join('\n') + '\n';
}

if (require.main === module) {
  runCli({ name: NAME, help: helpText, parse: parseArgs, report: formatReport });
}

module.exports = {
  weeksOfMonth,
  parseArgs,
  formatReport,
  helpText,
  LABEL,
};
