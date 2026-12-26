# Contributing

Thank you for your interest in family-law-toolkit.

**Pull requests are not being accepted yet.** Before any outside code can be
merged, a contributor licence agreement has to be in place, because the project
is offered under the AGPL and under a commercial licence. Until then, please
open an issue to report a bug or suggest a change.

## How changes are made here

[docs/architecture.md](docs/architecture.md) shows how the code is arranged, how
to report a failure, and what to do when the law changes. The README's
Development section has the commands that run the tests.

- Every change adds a line to `CHANGELOG.md` under `## [Unreleased]`.
- Every change that alters behaviour adds or updates a test. A bug fix comes with
  a test that fails without it.
- Examples and test data are invented: no real name, case, order or income.
- A change that sets a rule records it in `docs/decisions/`, one decision per
  file, named `YYYY-MM-DD-<slug>.md`.
- Commit messages read `<area>: <what changed>`, in the imperative.
- Nothing is committed straight to `main`; changes land through a pull request.
- Every change is reviewed independently before it lands.
