# Contributing

Thanks for caring about agent-skill-manager. The project is intentionally
small (zero runtime deps, stdlib only) and we want to keep it that way —
so before opening a PR please skim this short guide.

## Commit message style

This project uses [Conventional Commits](https://www.conventionalcommits.org/),
enforced via [commitizen](https://commitizen-tools.github.io/commitizen/). The
header form is:

```
<type>(<optional scope>): <short imperative summary>

<optional body - wrap at 72 chars>

<optional footer - e.g. Closes #42>
```

Common types you will see in the git log:

| Type | Use for |
|------|---------|
| `feat` | new user-facing feature |
| `fix` | bug fix |
| `refactor` | code change that neither fixes a bug nor adds a feature |
| `perf` | performance improvement |
| `test` | adding or fixing tests only |
| `docs` | docs / README / CHANGELOG only |
| `chore` | tooling, CI, build, .gitignore, dependencies |
| `style` | formatting-only change (ruff auto-fixes) |

Scopes used so far: `cli`, `sync`, `audit`, `watch`, `sources`. Add a new
scope only if the change touches a self-contained module.

If you have commitizen installed (`pip install commitizen`), use:

```sh
cz commit
```

…which prompts for each field and lints the message before committing.
Without cz, just write the header manually and the `pre-push` hook will
remind you if you forget the type prefix.

## Local development

```sh
# clone + editable install with dev tooling (ruff, mypy, commitizen)
git clone git@github.com:yxdwind/agent-skill-manager.git
cd agent-skill-manager
pip install -e ".[dev]"

# run the full test matrix locally (defaults match CI)
pytest tests -q
ruff check src tests
mypy src
```

`pre-commit` is configured to run the same checks on every commit:

```sh
pip install pre-commit
pre-commit install         # one-time setup
```

## Adding a new product

1. Append a new entry to `PRODUCTS` in `src/config/products.py` with the
   same shape as the existing 15 entries. `macos_path`, `windows_path`,
   and optionally `linux_path` are the only required product-specific
   fields; everything else (notes, settings_file, extra_dirs_*) is
   optional.
2. Run `pytest tests/test_products.py` and
   `pytest tests/test_matrix.py::TestDeclarations` to confirm the new
   entry passes the doc-promised invariants (path uniqueness,
   expected count = 15 → 16, etc.).
3. Bump the `len(PRODUCTS) == 15` assertions in `tests/test_matrix.py`
   to 16. There are several of them; the test failure will list them.
4. Update `docs/product-matrix.md` if the new product needs a row.
5. Update the **SupportedsProducts** section of `README.md` /
   `README.en.md` so the table stays accurate.

## Adding a new audit rule

1. Add the regex tuple to either `PROMPT_PATTERNS` (instruction-level)
   or `CODE_PATTERNS` (script-level) in `src/services/audit.py`.
2. Drop a golden-sample skill under `tests/fixtures/malicious/<your_rule>/`
   containing a `SKILL.md` (or `SKILL.md` + the triggering file) that
   must trip your new rule.
3. Add a row to `EXPECTED_TRIGGERS` in `tests/test_malicious_fixtures.py`
   mapping `<your_rule>` → the minimum severity your finding must have
   (`critical_min=1` / `high_min=1` / etc.).
4. Run `pytest tests/test_malicious_fixtures.py -k your_rule` to verify.

## Pull request checklist

- [ ] `pytest tests -q` is green on your machine
- [ ] `ruff check src tests` is clean (run `ruff check --fix` if unsure)
- [ ] `mypy src` reports `Success: no issues found`
- [ ] New behaviour has a regression test
- [ ] Commit header follows Conventional Commits
- [ ] `CHANGELOG.md` Unreleased section updated if user-visible

## Releasing

One command does the whole thing - version bump, public numbers, changelog,
gates, commit, CI wait, tag, PyPI, verification, GitHub Release:

```bash
python scripts/release.py 0.28.0 --dry-run   # print the plan, change nothing
python scripts/release.py 0.28.0             # release
```

What it does, in order:

1. **Preflight** - clean tree, on `master`, in sync with `origin/master`,
   the target version is valid and newer, and the tag does not exist yet.
2. **Facts** - the real test count (collected, so it is identical on every
   platform), the test-file count, the command count and the product count.
3. **Bump** - the version in all five sources: `pyproject.toml`
   `[project].version`, `pyproject.toml` `[tool.commitizen].version`,
   `src/__init__.py`, `package.json` and the `CHANGELOG.md` heading.
4. **Sync the public numbers** - the README badges / project trees and the
   `docs/promotion/` drafts are rewritten from the facts.
5. **Gates** - pytest, ruff, mypy, a wheel build and a clean-venv smoke
   install of that wheel.
6. **Commit + push**, then **wait for CI to go green** on that commit.
7. **Tag + push the tag** - this fires the `Publish to PyPI` workflow.
8. **Verify** - the workflow succeeded, PyPI serves the version, and a clean
   venv installs *from the real index* and runs the smoke checks.
9. **GitHub Release** with notes generated from the changelog.

Useful flags: `--check` (audit the numbers and exit non-zero on drift - CI
runs it), `--sync-numbers` (update the numbers without a release),
`--no-publish` (stop after pushing the release commit), `--notes-file FILE`
(custom release notes), `--yes` (skip the confirmation).

The script refuses to tag before CI is green: the tag is what triggers the
PyPI publish, so the CI wait is a hard gate, not a nicety.

## Release / number discipline

Docs have been wrong before (a `3.8+` badge against `requires-python >=3.10`,
a 309-test badge against 362, "17 commands" against 21). Every public number
must have one authoritative source and a reproduce command. Before tagging:

| Claim | Source of truth | Reproduce | Also appears in |
|-------|-----------------|-----------|-----------------|
| version | `pyproject.toml` `[project].version` | `askill version` | `[tool.commitizen].version`, `src/__init__.py`, `package.json`, `CHANGELOG.md` |
| Python floor | `pyproject.toml` `requires-python` | — | both README Python badges |
| test count | collected test count | `python scripts/release.py --check` | both README Tests badges, project-structure trees, `docs/promotion/` drafts |
| command count | `add_parser` calls in `controllers/parsers/` | `grep -rh "add_parser(" src/controllers/parsers/*.py \| wc -l` | both README project-structure trees |
| product count | `len(PRODUCTS)` | `askill products` | both README tables / badges, this file |

The test count is the **collected** count, not the passed count: the suite
has a Windows-only test, so "452 passed on Linux" vs "453 passed on Windows"
would make the badge lie on one of the two platforms. `python scripts/release.py
--check` is wired into CI, so a stale number is now a build failure instead
of a reader's confusion.

Known release pitfalls (learned the hard way): `cz bump --changelog` has been
observed to print a plan without writing files — verify the diff before tagging;
create the tag only after the bump commit lands; check README heading anchors
before renaming a heading (a badge links to `#支持的产品`); PyPI's `/simple/`
index lags the JSON API by 1–3 minutes, and `uv` caches the index, so an
install right after publishing needs `uv pip install --refresh`.

## Code style

- Python ≥ 3.10, type hints encouraged (the project ships `from __future__
  import annotations` so PEP 604 unions work everywhere).
- Zero third-party **runtime** deps. Dev tools (`ruff`, `mypy`,
  `commitizen`, `pre-commit`) are opt-in via `pip install -e ".[dev]"`.
- Prefer small, focused functions. The audit's worst offender was a
  143-line `sync_skill`; that has been decomposed, please don't reintroduce
  it.

Thanks again — keep it small, keep it stdlib.