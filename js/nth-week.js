// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Jose Miguel Hernandez
/**
 * Fifth-week counter: which months hold five of a chosen weekday.
 *
 *   node js/nth-week.js --anchor Tuesday --start 2031 --end 2031
 *
 * Definition
 * - Week 1 is the first calendar week that contains the anchor weekday, so a month has a "5th week"
 *   when it holds five of that weekday. js/week-calendar.js numbers weeks the same way.
 *
 * Input rules (a run that breaks one prints a message and the usage to standard error, prints
 * nothing to standard output, and exits 1)
 * - One of --anchor (weekday names) or --weekday (0 Sunday to 6 Saturday), comma-separated. Each
 *   weekday in a list is counted separately; one given twice is counted once.
 * - --start and --end are whole years from 1583 to 9999, start <= end, at most 1000 years. --start
 *   defaults to this year, and --end to 18 years after the start.
 * - --list and --per-year are accepted and change nothing: both are always printed.
 * - Spaces around a value or a list item are ignored; a tab or line break is an error.
 *
 * Dates are calendar dates in UTC arithmetic, so they print the same in every time zone, and use
 * today's Gregorian rules for every year (the proleptic Gregorian calendar).
 *
 * The functions down to median() compute, parseArgs() reads the command line, formatReport()
 * builds the text, and utils/cli.js runs it.
 */

const {
  daysInMonth,
  formatDate,
  getFifthOccurrenceDate,
  weekdayNames,
} = require('./utils/date');
const {
  MIN_YEAR,
  MAX_YEAR,
  trimSpaces,
  parseYear,
  weekdayOrdinal,
  parseList,
  quoteAll,
  runCli,
} = require('./utils/cli');

const NAME = 'nth-week';
const MISSING = `${NAME}: the anchor weekday is required; give --anchor <name> (for example, --anchor Tuesday) or --weekday <0-6>.`;

const MAX_SPAN = 1000;
const DEFAULT_SPAN = 18;
const FLAGS_WITH_VALUE = ['--start', '--end', '--weekday', '--anchor'];
const FLAGS_ALWAYS_ON = ['--list', '--per-year'];

/**
 * List ISO dates for each 5th occurrence in the range.
 * @param {number} startYear
 * @param {number} endYear
 * @param {number} weekday 0 (Sunday) to 6 (Saturday)
 * @returns {{ datesByYear: Record<number,string[]>, total: number }}
 */
function listFifthOccurrenceDates(startYear, endYear, weekday) {
  const datesByYear = {};
  let total = 0;
  for (let y = startYear; y <= endYear; y++) {
    const arr = [];
    for (let m = 0; m < 12; m++) {
      const d = getFifthOccurrenceDate(y, m, weekday);
      if (d) {
        arr.push(formatDate(d));
        total++;
      }
    }
    datesByYear[y] = arr;
  }
  return { datesByYear, total };
}

/**
 * Count the months that have a 5th occurrence, in total and for each year.
 * @param {number} startYear
 * @param {number} endYear
 * @param {number} weekday 0 (Sunday) to 6 (Saturday)
 * @returns {{ perYear: Record<number,number>, total: number }}
 */
function computeMonthsWithFifth(startYear, endYear, weekday) {
  const { datesByYear, total } = listFifthOccurrenceDates(startYear, endYear, weekday);
  const perYear = {};
  for (const [year, dates] of Object.entries(datesByYear)) perYear[year] = dates.length;
  return { perYear, total };
}

/**
 * The usage text, for --help and after a refusal.
 * @returns {string}
 */
function helpText() {
  return `
Usage: node nth-week.js (--anchor <names> | --weekday <0-6|csv>) [--start <year>] [--end <year>] [--list] [--per-year]

Options:
  --anchor    Anchor weekday name(s), for example Tuesday or Tuesday,Wed (this or --weekday is required, not both)
  --weekday   Weekday number 0=Sun ... 6=Sat, or a comma-separated list (this or --anchor is required, not both)
  --start     Start year (default: current year)
  --end       End year, inclusive (default: start + 18)
  --list      Accepted; each 5th-occurrence date is always printed
  --per-year  Accepted; the count for each year is always printed
  -h, --help  Show this help

Years are whole numbers from 1583 to 9999, start no later than end, at most 1000 years.
All dates use today's Gregorian calendar rules, also for years before a country adopted it (proleptic Gregorian).
Spaces around a value or a list item are ignored.
Each weekday in a list is counted separately. Dates are calendar dates, the same in every time zone.
`;
}

/**
 * Read the year a flag gives.
 * @param {string} flag
 * @param {string} text
 * @returns {{ value: number } | { error: string }}
 */
function yearFor(flag, text) {
  const value = parseYear(text);
  if (value !== undefined) return { value };
  return {
    error: `${NAME}: ${flag} must be a whole year from ${MIN_YEAR} to ${MAX_YEAR} (Gregorian calendar); got ${JSON.stringify(text)}.`,
  };
}

/** Read a weekday number, 0 to 6; undefined when the text is not one. */
function weekdayNumber(item) {
  const t = trimSpaces(item);
  return /^[0-6]$/.test(t) ? Number(t) : undefined;
}

/**
 * Parse the command-line arguments. Returns an error message, or the settings to run with.
 * @param {string[]} args Arguments after the script path.
 * @param {number} currentYear
 * @returns {{ error: string } | { start: number, end: number, weekdays: number[] }}
 */
function parseArgs(args, currentYear) {
  const given = {};
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    if (FLAGS_ALWAYS_ON.includes(a)) continue;
    if (!FLAGS_WITH_VALUE.includes(a)) {
      return { error: `${NAME}: unknown argument ${JSON.stringify(a)}.` };
    }
    if (Object.hasOwn(given, a)) return { error: `${NAME}: ${a} is given more than once.` };
    const v = args[i + 1];
    if (v === undefined || v.startsWith('--')) {
      return { error: `${NAME}: ${a} needs a value.` };
    }
    given[a] = v;
    i++;
  }

  if (Object.hasOwn(given, '--anchor') && Object.hasOwn(given, '--weekday')) {
    return { error: `${NAME}: give --anchor or --weekday, not both; use one.` };
  }

  let start = currentYear;
  if (Object.hasOwn(given, '--start')) {
    const r = yearFor('--start', given['--start']);
    if (r.error) return r;
    start = r.value;
  }
  let end = start + DEFAULT_SPAN;
  if (Object.hasOwn(given, '--end')) {
    const r = yearFor('--end', given['--end']);
    if (r.error) return r;
    end = r.value;
  } else if (end > MAX_YEAR) {
    return {
      error: `${NAME}: the default end year (start + ${DEFAULT_SPAN}) is ${end}, past ${MAX_YEAR}; give --end.`,
    };
  }
  if (start > end) {
    return { error: `${NAME}: --start ${start} is after --end ${end}.` };
  }
  if (end - start + 1 > MAX_SPAN) {
    return {
      error: `${NAME}: the range ${start} to ${end} is ${end - start + 1} years; at most ${MAX_SPAN} years.`,
    };
  }

  let weekdays = [];
  if (Object.hasOwn(given, '--weekday')) {
    const { values, bad } = parseList(given['--weekday'], weekdayNumber);
    if (bad.length > 0) {
      return {
        error: `${NAME}: --weekday takes whole numbers 0 (Sunday) to 6 (Saturday), comma-separated; got ${quoteAll(bad)} in ${JSON.stringify(given['--weekday'])}.`,
      };
    }
    weekdays = values;
  } else if (Object.hasOwn(given, '--anchor')) {
    const { values, bad } = parseList(given['--anchor'], weekdayOrdinal);
    if (bad.length > 0) {
      return {
        error: `${NAME}: unknown weekday name ${quoteAll(bad)} in --anchor ${JSON.stringify(given['--anchor'])}; use names like Tuesday or Tue.`,
      };
    }
    weekdays = values;
  }
  if (weekdays.length === 0) return { error: MISSING };

  return { start, end, weekdays };
}

/**
 * Median of a list of numbers (the mean of the two middle ones when the length is even).
 * @param {number[]} values
 * @returns {number}
 */
function median(values) {
  const arr = [...values].sort((a, b) => a - b);
  const mid = Math.floor(arr.length / 2);
  return arr.length % 2 ? arr[mid] : (arr[mid - 1] + arr[mid]) / 2;
}

/**
 * One weekday's block: its dates and count for each year, then the total and the summary.
 * @param {number} start
 * @param {number} end
 * @param {number} weekday 0 (Sunday) to 6 (Saturday)
 * @returns {string[]}
 */
function weekdayLines(start, end, weekday) {
  const name = weekdayNames[weekday];
  const { datesByYear, total } = listFifthOccurrenceDates(start, end, weekday);
  const lines = [];
  const counts = [];
  for (let year = start; year <= end; year++) {
    const dates = datesByYear[year];
    lines.push(...dates, `Year ${year}: ${dates.length} months`);
    counts.push(dates.length);
  }
  lines.push(
    `${name} (${weekday}) → Months with a 5th week (first week contains ${name}): ${total} (between ${start} and ${end}).`,
    `Summary for ${name}: total months=${total}, years=${counts.length}, avg/year=${(total / counts.length).toFixed(2)}, median/year=${median(counts)}, min/year=${Math.min(...counts)}, max/year=${Math.max(...counts)}`
  );
  return lines;
}

/**
 * Join names as "a", "a and b" or "a, b and c".
 * @param {string[]} items
 * @returns {string}
 */
function joinAnd(items) {
  if (items.length < 2) return items.join('');
  return `${items.slice(0, -1).join(', ')} and ${items[items.length - 1]}`;
}

/**
 * The line that says what was counted. One weekday gets a definition. Two or more get a warning
 * instead, because each is counted by itself, which is not the same as days that follow one
 * another. The warning's wording is reviewed: change it only with a new review.
 * @param {string[]} names Weekday names, in the order given; at least one.
 * @returns {string}
 */
function countedText(names) {
  if (names.length === 1) {
    return `Definition: Week 1 is the first week that contains a ${names[0]}. A month has a "5th week" if it contains 5 ${names[0]}s.`;
  }
  const each = joinAnd(names.map((name) => `the fifth ${name} of the month`));
  return (
    `Each weekday is counted by itself: ${each}. These may not be next to each other. ` +
    'If the order means days in a row, this list may be wrong for that order.'
  );
}

/**
 * The whole text a good run writes to standard output.
 * @param {{ start: number, end: number, weekdays: number[] }} settings
 * @returns {string}
 */
function formatReport({ start, end, weekdays }) {
  const lines = [
    '',
    '5th week counter (weeks numbered from the first week that contains the anchor weekday)',
    `Range: ${start}–${end}`,
    countedText(weekdays.map((wd) => weekdayNames[wd])),
    'Showing dates and per-year summary.',
    ...weekdays.flatMap((weekday) => weekdayLines(start, end, weekday)),
  ];
  return lines.join('\n') + '\n';
}

if (require.main === module) {
  runCli({
    name: NAME,
    help: () => helpText() + '\n',
    parse: (args) => parseArgs(args, new Date().getFullYear()),
    report: formatReport,
  });
}

module.exports = {
  daysInMonth,
  formatDate,
  getFifthOccurrenceDate,
  computeMonthsWithFifth,
  listFifthOccurrenceDates,
  parseArgs,
  median,
  formatReport,
};
