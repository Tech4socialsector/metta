# Metta HMIS

A Hospital Management Information System built on Frappe, used at **Landour Community Hospital (LCH)**.
It covers the whole patient journey and the hospital's stores:

- registration, OP visits and IP admissions, beds and wards
- nurse vitals, doctor consultations, prescriptions, referrals and appointments
- lab, X-Ray and scan orders, with sample collection and result verification
- billing for pharmacy and services, GST, charity discounts and IP advances
- discharge bill and discharge summary
- pharmacy and stock across a Central Store and sub-stores, with batches and expiry (FEFO)
- purchasing: indent, purchase order, receipt, quality inspection, purchase bill, returns, payments

Staff use a Vue app at **`/hmis`**. Frappe Desk (`/app`) is still used by admins and for a few
forms and reports.

```mermaid
flowchart LR
    R["Front Desk<br/>Registration + Visit"] --> N["Nurse<br/>Vitals"]
    N --> D["Doctor<br/>Consultation"]
    D --> L["Lab<br/>Tests"]
    D --> B["Billing<br/>Pharmacy + Services"]
    L --> B
    D -- "admit" --> IP["IP admission<br/>Advance, Bed"]
    IP --> DB["Discharge Bill"] --> DS["Discharge Summary"]
    S["Stores<br/>Purchase → Central Store → Pharmacy"] --> B
```

| | |
|---|---|
| App name (Python module) | `metta` |
| Repository | `Tech4socialsector/metta` |
| Frappe version | v16 only (`>=16,<17`) |
| Python / Node | 3.14 / 24 |
| Frontend | Vue 3 + frappe-ui + Vite, in `frontend/`, served at `/hmis` |
| Companion app | `chw` (Community Health Worker), installed on the same site |

## Documentation

Read in this order if you are new:

| Document | What you will learn |
|---|---|
| [docs/GLOSSARY.md](docs/GLOSSARY.md) | Hospital and code terms: OP/IP, HIN, UHIN, charity, FEFO, TAT, MLC |
| [docs/BUSINESS_FLOWS.md](docs/BUSINESS_FLOWS.md) | Every flow step by step: patient, lab, billing, IP and discharge, appointments, stock, purchase |
| [docs/ROLES.md](docs/ROLES.md) | Each role, what it can do and where it lands after login |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Modules, DocTypes, hooks, permission hooks, reports and pages |
| [docs/FRONTEND.md](docs/FRONTEND.md) | The Vue app: routes, calling the backend, dev server and build |
| [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) | Local setup, branches, commit messages, tests, CI |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Frappe Cloud, setting up a new site, releases |
| [docs/KNOWN_ISSUES.md](docs/KNOWN_ISSUES.md) | Gaps and risks found in the code that are not fixed yet |

## Quick start (local)

```bash
cd ~/frappe-bench                       # a bench on Frappe version-16
bench get-app https://github.com/Tech4socialsector/Community-Health-Support   # chw companion app
bench get-app https://github.com/Tech4socialsector/metta --branch develop
bench new-site hmis.localhost
bench --site hmis.localhost install-app chw metta
bench --site hmis.localhost set-config developer_mode 1
bench start
```

Open http://hmis.localhost:8000/hmis and log in as Administrator.
See [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) for the full setup, the Vue dev server and tests.

## Working on this repo

- Work on `develop`. `main` only changes through a pull request from `develop`, merged with
  **Create a merge commit**.
- Commit messages: `type: short description`, for example `fix: block billing from Central Store`.
- Run `pre-commit install` once after cloning.
- If you change the Vue app, run `yarn build` in `frontend/` and commit the build output.
- Run the tests before opening a PR: `bench --site hmis.localhost run-tests --app metta`.

## License

MIT
