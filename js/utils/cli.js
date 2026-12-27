// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Jose Miguel Hernandez
/**
 * What the two JavaScript command lines share: the label, reading flags, writing output, and
 * saying what went wrong. family_law_toolkit/console.py does the same job for the Python tools, and
 * docs/decisions/2026-12-25-every-tool-explains-a-failure-the-same-way.md gives the rules:
 *
 * - A run that fails says so on standard error and exits with status 1. It never prints a stack
 *   trace, and it never exits 0 when its output was lost.
 * - With FAMILY_LAW_TOOLKIT_DEBUG=1 in the environment, a failure also prints where in the code it
 *   happened, without the error's own message.
 *
 * Exit status: 0 the run printed its result or its help, 1 it did not. One case cannot be seen: Node
 * opens the null device in place of a standard output that was closed before it started.
 */

const path = require('path');
const { nameToOrdinal } = require('./date');

const LABEL = 'Educational; not legal advice; not certified for court filing; consult counsel. This tool is educational and is not a substitute for the advice of an attorney.';
const DEBUG_VARIABLE = 'FAMILY_LAW_TOOLKIT_DEBUG';
const ISSUES_URL = 'https://github.com/jose-m-hernandez/family-law-toolkit/issues';
const ROOT = path.resolve(__dirname, '..', '..');

// All dates use today's Gregorian calendar rules, which start in October 1582.
const MIN_YEAR = 1583;
const MAX_YEAR = 9999;

// What to say for the output errors a person can do something about.
const WRITE_REASONS = {
  EPIPE: 'the program reading it stopped early',
  ENOSPC: 'the disk is full',
  EBADF: 'standard output is closed',
};

/**
 * Remove plain spaces from both ends. Tabs and line breaks are kept, so they fail the checks.
 * @param {string} text
 * @returns {string}
 */
function trimSpaces(text) {
  return text.replace(/^ +| +$/g, '');
}

/**
 * Read a year: four digits, in the Gregorian range.
 * @param {string} text
 * @returns {number | undefined} The year, or undefined when the text is not one.
 */
function parseYear(text) {
  const t = trimSpaces(text);
  const year = /^[0-9]{4}$/.test(t) ? Number(t) : NaN;
  return year >= MIN_YEAR && year <= MAX_YEAR ? year : undefined;
}

/**
 * Look a weekday name up, full or short, in any case.
 * @param {string} item
 * @returns {number | undefined} 0 (Sunday) to 6 (Saturday), or undefined when not a name.
 */
function weekdayOrdinal(item) {
  const key = trimSpaces(item).toLowerCase();
  return Object.hasOwn(nameToOrdinal, key) ? nameToOrdinal[key] : undefined;
}

/**
 * Read a comma-separated list, keeping the first of any value given twice.
 * @param {string} text
 * @param {(item: string) => number | undefined} read
 * @returns {{ values: number[], bad: string[] }} bad holds the items read() did not accept.
 */
function parseList(text, read) {
  const values = [];
  const bad = [];
  for (const item of text.split(',')) {
    const value = read(item);
    if (value === undefined) bad.push(item);
    else if (!values.includes(value)) values.push(value);
  }
  return { values, bad };
}

/** Quote what the person typed, so that a tab or a line break in it shows. */
function quoteAll(items) {
  return items.map((item) => JSON.stringify(item)).join(', ');
}

/** True when FAMILY_LAW_TOOLKIT_DEBUG is set to anything but nothing or 0. */
function debugOn() {
  return !['', '0'].includes((process.env[DEBUG_VARIABLE] || '').trim());
}

/**
 * The places an error passed through, from its stack: toolkit files from the toolkit's root, any
 * other file as its name only. The error's own message is left out.
 * @param {Error} error
 * @returns {string[]}
 */
function places(error) {
  const stack = String(error.stack || '');
  const message = String(error.message || '');
  const at = message ? stack.indexOf(message) : -1;
  return (at < 0 ? stack : stack.slice(at + message.length))
    .split('\n')
    .filter((line) => /^\s+at /.test(line))
    .map((line) => line.trim().slice(3))
    .map((line) =>
      // Node's own files (node:fs, node:internal/...) are left as they are.
      line.includes('node:') ? line : line.replace(/(?:file:\/\/)?((?:[A-Za-z]:)?[\\/][^():]*)/g, (full, file) =>
        file.startsWith(ROOT + path.sep)
          ? file.slice(ROOT.length + 1).split(path.sep).join('/')
          : path.basename(file)
      )
    );
}

/** The debug lines for an error, or nothing when they are off. */
function debugText(error) {
  if (!debugOn()) return '';
  const code = error.code ? ` (${error.code})` : '';
  return [
    `Node.js ${process.versions.node}, ${process.platform}`,
    `${error.name}${code}; its message is withheld, because it can repeat what you typed`,
    ...places(error).map((place) => `  ${place}`),
  ]
    .map((line) => `debug: ${line}\n`)
    .join('');
}

/** Write to standard error; when even that fails, the exit status still tells. */
function complain(text) {
  process.stderr.write(text);
}

/** Say that standard output could not be written, and end with status 1. */
function reportLostOutput(name, error) {
  const reason = WRITE_REASONS[error.code] || error.code || error.name;
  complain(
    `${name}: cannot write output: ${reason}. What was printed, if anything, is not complete.\n` +
      debugText(error)
  );
  process.exitCode = 1;
}

/** Say that the toolkit itself went wrong, where, and how to report it. */
function reportFault(name, error) {
  const place = (places(error).find((line) => /(^|\()js\//.test(line)) || '').replace(/^.*\(|\)$/g, '');
  const rerun = debugOn() ? '' : ` To see where it stopped, run it again with ${DEBUG_VARIABLE}=1 set.`;
  complain(
    `${name}: internal error (${error.name}${place ? ` at ${place}` : ''}); no result was printed. ` +
      `This is a fault in the toolkit, not in what you gave it.${rerun} You can report it at ${ISSUES_URL}\n` +
      debugText(error)
  );
  process.exitCode = 1;
}

/**
 * Run a command line. The label is the first line of standard error on every run.
 * @param {{
 *   name: string,
 *   help: () => string,
 *   parse: (args: string[]) => object,
 *   report: (settings: object) => string,
 * }} tool parse returns the settings, or { error } with the sentence to print; report returns the
 *   whole text for standard output.
 */
function runCli({ name, help, parse, report }) {
  // A failed write arrives as an event, after write() has returned.
  process.stdout.on('error', (error) => reportLostOutput(name, error));
  process.stderr.on('error', () => {});
  complain(LABEL + '\n');
  try {
    const args = process.argv.slice(2);
    if (args.includes('-h') || args.includes('--help')) {
      process.stdout.write(help());
      return;
    }
    const settings = parse(args);
    if ('error' in settings) {
      // A refused run keeps standard output empty: the message and the usage go to standard error.
      complain(settings.error + '\n' + help());
      process.exitCode = 1;
      return;
    }
    process.stdout.write(report(settings));
  } catch (error) {
    reportFault(name, error);
  }
}

module.exports = {
  LABEL,
  DEBUG_VARIABLE,
  MIN_YEAR,
  MAX_YEAR,
  trimSpaces,
  parseYear,
  weekdayOrdinal,
  parseList,
  quoteAll,
  places,
  runCli,
};
