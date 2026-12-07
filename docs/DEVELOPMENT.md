# Development guide

## 1. Set up a local bench

You need Python 3.14, Node 24, yarn, MariaDB 11.x, Redis and `bench`
([Frappe install guide](https://docs.frappe.io/framework/user/en/installation)).

```bash
bench init --frappe-branch version-16 frappe-bench
cd frappe-bench
bench get-app https://github.com/Tech4socialsector/Community-Health-Support   # chw app
bench get-app https://github.com/Tech4socialsector/metta --branch develop
bench new-site hmis.localhost
bench --site hmis.localhost install-app chw metta
bench --site hmis.localhost set-config developer_mode 1
bench start
```

Then set up the master data the code expects (see [DEPLOYMENT.md](DEPLOYMENT.md#setting-up-a-new-site)),
at least a Pharmacy warehouse, a Central Store, the item groups and one Doctor Master.

For Vue work, also run the dev server (see [FRONTEND.md](FRONTEND.md#running-it)).

## 2. Before your first commit

```bash
cd apps/metta
pre-commit install   # installs both the pre-commit and the commit-msg hooks
```

Every commit then runs ruff (lint, imports, format), prettier, eslint and the commit message
check. `metta/public/frontend/` (build output) is excluded from formatting.

## 3. Branches

| Branch | Purpose | Deployed to |
|---|---|---|
| `develop` | Day-to-day work | UAT |
| `main` | Released code | Production |

```
your work ──► develop ──pull request──► main
```

1. Commit and push to `develop`. Never commit to `main`.
2. To release, open a PR from `develop` into `main`.
3. Wait for CI to pass, then merge with **Create a merge commit**. Do not squash or rebase:
   that gives `main` different commits from `develop` and causes false conflicts later.
4. Run `git pull --rebase` before you start work.
5. If an urgent fix goes straight to `main`, merge `main` back into `develop` afterwards.

## 4. Commit messages

`type: short description`, checked by the commit-msg hook.

| Type | Use for |
|---|---|
| `feat` | a new feature or screen |
| `fix` | a bug fix |
| `refactor` | restructuring without behaviour change |
| `perf` | speed |
| `test` | tests |
| `docs` | documentation |
| `ci` | GitHub Actions |
| `chore` | anything else |
| `style` | formatting only |

Examples: `feat: add lab TAT report`, `fix(billing): cap manual charity at bill total`.

## 5. Tests

Tests live next to each DocType as `test_<doctype>.py` and use `frappe.tests.IntegrationTestCase`.
Today only **Billing** has real tests (`metta/sales/doctype/billing/test_billing.py`: totals, GST
split, charity, increase category, amount collected, rejections). The other test files are empty.
Good next candidates: Patient Visit fees, Diagnostic Test status flow, Purchase Bill approval stock,
Stock Transfer.

```bash
bench --site hmis.localhost set-config allow_tests true
bench --site hmis.localhost run-tests --app metta
bench --site hmis.localhost run-tests --doctype Billing
```

Run tests on a separate test site if your local site has data you want to keep.

### Helper scripts (not tests)

| File | What it does | Status |
|---|---|---|
| `metta/_e2e_test.py` | Manual end-to-end walk-through that **creates data**: masters, items, purchase, transfer, OP/IP flow, returns, collection report. `bench --site <site> execute metta._e2e_test.run` | Out of date (uses old Item fields) |
| `metta/_seed_local_group_test.py` | Seeds service items and a bill to check the department-wise collection | Out of date (`local_group` field is gone) |
| `metta/_wipe_all_data.py` | **Deletes all metta data and every naming series on the site.** No confirmation. | ⚠️ Never run on UAT or production |

## 6. CI (GitHub Actions)

| Workflow | When | What |
|---|---|---|
| `.github/workflows/ci.yml` | Push to `develop` / `main`, every PR | Fresh bench (Frappe version-16, MariaDB 11.8, Python 3.14), install app, run all tests |
| `.github/workflows/linter.yml` | Every PR | pre-commit, Semgrep (Frappe rules, only changed lines), pip-audit |

Semgrep commonly asks for:
- type hints on every `@frappe.whitelist()` argument (for example `name: str`, `qty: float`,
  `filters: str | dict | None = None`);
- `_()` around user-facing text, with `{0}` placeholders instead of f-strings.

## 7. Common tasks

| Task | How |
|---|---|
| Add or change a field | Edit the DocType in Desk with `developer_mode` on and commit the changed JSON. If the Vue screen shows that field, update it too. |
| Rename a field with data | Add a patch in `metta/patches/` and list it in `patches.txt` |
| Change a print format, role, notification | Edit on the site, then `bench --site <site> export-fixtures --app metta` and commit `metta/fixtures/` |
| New Vue screen | Page in `frontend/src/pages/`, route in `frontend/src/routes/<area>.js`, sidebar entry in `data/sections.js`; `yarn build`; commit |
| New server method for Vue | `metta/vue/<area>.py`, `@frappe.whitelist()` with type hints, check roles/permissions inside |
| Row-level access | `permission_query_conditions` / `has_permission` in `hooks.py` |
| Stock movement | Always through `create_stock_ledger_entry`; reverse with `reverse_stock_ledger_entries` on cancel |

Do not commit `metta/change_log/` (local notes).

## 8. Pull requests

The PR template (`.github/pull_request_template.md`) asks for what changed, how it was tested and a
checklist. For a `develop` → `main` release PR, list the features and fixes going out.
