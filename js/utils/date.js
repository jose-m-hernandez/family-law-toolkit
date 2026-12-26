// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Jose Miguel Hernandez
/**
 * Calendar arithmetic for the JavaScript tools: weekday and month names, month lengths, the n-th
 * weekday of a month, and two ways to print a date.
 *
 * Every date is built and read in UTC (Date.UTC and the getUTC* methods), so a calendar date is the
 * same in every time zone. Dates built in local time can skip a day (for example 2011-12-30 in
 * Samoa) or print a day early east of UTC. Valid for years 100 and later: Date.UTC reads 0 to 99 as
 * 1900 to 1999.
 */

const weekdayNames = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
const nameToOrdinal = {
  sunday: 0,
  sun: 0,
  monday: 1,
  mon: 1,
  tuesday: 2,
  tue: 2,
  tues: 2,
  wednesday: 3,
  wed: 3,
  thursday: 4,
  thu: 4,
  thurs: 4,
  friday: 5,
  fri: 5,
  saturday: 6,
  sat: 6,
};

/** The number of days in a month; monthIndex is 0 (January) to 11 (December). */
function daysInMonth(year, monthIndex) {
  return new Date(Date.UTC(year, monthIndex + 1, 0)).getUTCDate();
}

/**
 * Print a Date made by these helpers as YYYY-MM-DD, from its calendar fields.
 * @param {Date} d
 * @returns {string}
 */
function formatDate(d) {
  const y = String(d.getUTCFullYear()).padStart(4, '0');
  const m = String(d.getUTCMonth() + 1).padStart(2, '0');
  const day = String(d.getUTCDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

/**
 * The date of a month's n-th given weekday.
 * @param {number} year
 * @param {number} monthIndex 0 (January) to 11 (December)
 * @param {number} weekdayOrdinal 0 (Sunday) to 6 (Saturday)
 * @param {number} n from 1
 * @returns {Date | null} null when the month has fewer than n of them.
 */
function getNthOccurrenceDate(year, monthIndex, weekdayOrdinal, n) {
  if (n <= 0) return null;
  const firstDay = new Date(Date.UTC(year, monthIndex, 1)).getUTCDay();
  const firstOccurDate = 1 + ((weekdayOrdinal - firstDay + 7) % 7);
  const targetDate = firstOccurDate + (n - 1) * 7;
  return targetDate <= daysInMonth(year, monthIndex)
    ? new Date(Date.UTC(year, monthIndex, targetDate))
    : null;
}

/** The date of a month's fifth given weekday, or null when it has four. */
function getFifthOccurrenceDate(year, monthIndex, weekdayOrdinal) {
  return getNthOccurrenceDate(year, monthIndex, weekdayOrdinal, 5);
}

const monthNames = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
];

/**
 * A new Date that is `days` calendar days after (or, if negative, before) `date`, in UTC.
 * @param {Date} date
 * @param {number} days
 * @returns {Date}
 */
function addDays(date, days) {
  return new Date(
    Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate() + days)
  );
}

/**
 * Print a Date made by these helpers as `Www Mmm DD YYYY` (for example `Thu Apr 03 2031`), from
 * its calendar fields. The year has at least four digits; a later year prints in full.
 * @param {Date} d
 * @returns {string}
 */
function formatDayLong(d) {
  const wd = weekdayNames[d.getUTCDay()].slice(0, 3);
  const mon = monthNames[d.getUTCMonth()].slice(0, 3);
  const day = String(d.getUTCDate()).padStart(2, '0');
  const y = String(d.getUTCFullYear()).padStart(4, '0');
  return `${wd} ${mon} ${day} ${y}`;
}

module.exports = {
  weekdayNames,
  nameToOrdinal,
  daysInMonth,
  formatDate,
  getNthOccurrenceDate,
  getFifthOccurrenceDate,
  monthNames,
  addDays,
  formatDayLong,
};
