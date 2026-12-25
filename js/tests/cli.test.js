// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Jose Miguel Hernandez
// The rules both JavaScript tools share: no stack trace, no lost output that looks like success, and
// no private value in an error or a debug line.
const fs = require('fs');
const path = require('path');
const { spawn, spawnSync } = require('child_process');
const { describe, test } = require('node:test');
const assert = require('node:assert');
const { LABEL, DEBUG_VARIABLE, parseYear, parseList, weekdayOrdinal, places } = require('../utils/cli');

const JS = path.join(__dirname, '..');
const CLI = path.join(JS, 'utils', 'cli.js');
const TOOLS = [
  ['nth-week', [path.join(JS, 'nth-week.js'), '--anchor', 'Tuesday', '--start', '1600', '--end', '2500']],
  ['week-calendar', [path.join(JS, 'week-calendar.js'), '2031', '4', '--anchor', 'Thursday', '--grid']],
];

const environment = (extra = {}) => {
  const env = { ...process.env, ...extra };
  if (!(DEBUG_VARIABLE in extra)) delete env[DEBUG_VARIABLE];
  return env;
};

const lostOutput = (name, reason) =>
  `${LABEL}\n${name}: cannot write output: ${reason}. What was printed, if anything, is not complete.\n`;

describe('output that cannot be written', () => {
  for (const [name, args] of TOOLS) {
    test(`${name}: a full disk is a failure, not a silent success`, { skip: !fs.existsSync('/dev/full') }, () => {
      const full = fs.openSync('/dev/full', 'w');
      try {
        const r = spawnSync(process.execPath, args, {
          encoding: 'utf8',
          env: environment(),
          stdio: ['ignore', full, 'pipe'],
        });
        assert.strictEqual(r.stderr, lostOutput(name, 'the disk is full'));
        assert.strictEqual(r.status, 1);
      } finally {
        fs.closeSync(full);
      }
    });

    test(`${name}: a reader that stopped early is a failure`, async () => {
      const child = spawn(process.execPath, args, {
        env: environment(),
        stdio: ['ignore', 'pipe', 'pipe'],
      });
      child.stdout.destroy();
      let stderr = '';
      child.stderr.setEncoding('utf8').on('data', (text) => (stderr += text));
      const status = await new Promise((resolve) => child.on('close', resolve));
      assert.strictEqual(stderr, lostOutput(name, 'the program reading it stopped early'));
      assert.strictEqual(status, 1);
    });
  }
});

describe('a fault in the toolkit', () => {
  // A stand-in tool whose report throws, with a message that must never be printed.
  const SCRIPT = `
    const { runCli } = require(${JSON.stringify(CLI)});
    runCli({
      name: 'stand-in',
      help: () => 'usage\\n',
      parse: () => ({}),
      report: () => { throw new TypeError('secret 4321.09\\n    at secret'); },
    });`;
  const run = (extra) =>
    spawnSync(process.execPath, ['-e', SCRIPT], { encoding: 'utf8', env: environment(extra) });

  test('is one line that says so, with nothing on standard output', () => {
    const r = run();
    assert.strictEqual(r.status, 1);
    assert.strictEqual(r.stdout, '');
    const lines = r.stderr.trimEnd().split('\n');
    assert.strictEqual(lines.length, 2);
    assert.strictEqual(lines[0], LABEL);
    assert.match(lines[1], /^stand-in: internal error \(TypeError at js\/utils\/cli\.js:\d+:\d+\); no result was printed\. /);
    assert.ok(lines[1].includes(`${DEBUG_VARIABLE}=1`));
    assert.ok(!r.stderr.includes('secret'));
  });

  test('with debug on, also says where, and still not what', () => {
    const r = run({ [DEBUG_VARIABLE]: '1' });
    const lines = r.stderr.trimEnd().split('\n').slice(2);
    assert.ok(lines.length >= 3, r.stderr);
    assert.ok(lines.every((line) => line.startsWith('debug: ')), r.stderr);
    assert.ok(lines.some((line) => /runCli \(js\/utils\/cli\.js:/.test(line)), r.stderr);
    assert.ok(!r.stderr.includes('secret'));
    assert.ok(!r.stderr.includes(path.resolve(JS, '..')), 'no folder of this computer');
  });

  test('a file outside the toolkit is shortened to its name', () => {
    const error = new Error('x');
    error.stack = 'Error: x\n    at f (/home/someone/private/helper.js:3:7)\n    at node:internal/main:1:2';
    assert.deepStrictEqual(places(error), ['f (helper.js:3:7)', 'node:internal/main:1:2']);
  });
});

describe('reading values', () => {
  test('parseYear takes four digits from 1583 to 9999', () => {
    assert.strictEqual(parseYear(' 2031 '), 2031);
    assert.strictEqual(parseYear('1583'), 1583);
    assert.strictEqual(parseYear('9999'), 9999);
    for (const bad of ['1582', '10000', '31', '2031.0', '2e03', '\t2031', '']) {
      assert.strictEqual(parseYear(bad), undefined, JSON.stringify(bad));
    }
  });

  test('parseList keeps the order given, drops repeats and collects what it cannot read', () => {
    assert.deepStrictEqual(parseList('Wed,tue,WED, x ', weekdayOrdinal), { values: [3, 2], bad: [' x '] });
    assert.deepStrictEqual(parseList('constructor', weekdayOrdinal), { values: [], bad: ['constructor'] });
  });
});

describe('the two tools agree', () => {
  test('a month has a week 5 exactly when the counter finds a fifth weekday in it', () => {
    // 400 years hold every kind of month the Gregorian calendar has.
    const { listFifthOccurrenceDates } = require('../nth-week');
    const { weeksOfMonth } = require('../week-calendar');
    for (let weekday = 0; weekday < 7; weekday += 1) {
      const { datesByYear, total } = listFifthOccurrenceDates(2000, 2399, weekday);
      const counted = Object.values(datesByYear).flat().map((date) => date.slice(0, 7));
      const numbered = [];
      for (let year = 2000; year < 2400; year += 1) {
        for (let month = 0; month < 12; month += 1) {
          if (weeksOfMonth(year, month, weekday).length === 5) {
            numbered.push(`${year}-${String(month + 1).padStart(2, '0')}`);
          }
        }
      }
      assert.ok(total > 0 && counted.length === total);
      assert.deepStrictEqual(counted, numbered);
    }
  });
});
