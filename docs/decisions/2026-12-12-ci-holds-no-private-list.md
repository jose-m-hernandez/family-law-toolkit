# CI holds no private list

Date: 2026-12-12

## The rule

> **CI never runs the barred-strings scan and never holds the private list. The owner scans each open pull request from their own machine.**

## Why

CI runs the code on the branch, so a branch's own script could print the private list, and a secret CI can read is only as safe as the code that reads it. Keeping the list off the runner, and running the scan where no branch code is executed against it, closes that path.
