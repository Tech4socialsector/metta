# Frontend (Vue app at `/hmis`)

## Stack

| | |
|---|---|
| Framework | Vue 3, vue-router 4 |
| UI library | frappe-ui 0.1.x (components and Tailwind design tokens) |
| Build | Vite 5, Tailwind 3, unplugin-vue-components (auto-imports components) |
| Source | `frontend/` |
| Build output | `metta/public/frontend/` (served at `/assets/metta/frontend/`) and `metta/www/hmis.html` |

**The build output is committed to git.** `bench build` does not build the Vue app, because the
repo has no root `package.json`. After any change in `frontend/`, run `yarn build` and commit the result.

## Layout

```
frontend/
├── src/
│   ├── main.js, App.vue, router.js
│   ├── routes/         # one file per area: billing, lab, pharmacy, purchase, ward, stock, reports, setup, dashboard
│   ├── pages/          # screens (Register, PatientView, VisitView, NurseForm, ConsultationForm, Billing/, Lab/, Stock/, Purchase/, Ward/, Reports/…)
│   ├── components/     # shared components (AppSidebar, …)
│   └── data/           # api.js, session.js, landing.js, sections.js, theme.js, reports/catalog.js
├── scripts/check.cjs   # compile check
├── PARITY.md, parity/  # notes on which Desk features the Vue screens cover
└── vite.config.js
```

## Routing

`frontend/src/router.js`, history base `/hmis`. Not logged in → `/login`.

| Route | Screen |
|---|---|
| `/` | Redirects to the role's landing page (`data/landing.js`) |
| `/register`, `/patients`, `/patients/:uhin` | Registration and patient view |
| `/visits/:name`, `/visits/:name/admit`, `/visit/new/:uhin` | Visit, admit to IP, new visit |
| `/nurse`, `/nurse/:name` | Vitals |
| `/doctor`, `/consultation/:name` | Doctor dashboard and consultation |
| `/section/:section` | Section home (billing, store, warehouse, accounts…) from `data/sections.js` |
| `/app/:doctype`, `/app/:doctype/:name` | Generic list and form for any DocType (`DocList.vue`, `DocForm.vue`) |
| `/settings` | Theme: app name, hospital name, logo, colours (System Manager) |
| Area routes in `src/routes/*.js` | `/billing`, `/patient-advance`, `/discharge-bill`, `/lab`, `/pharmacy`, `/stock-lookup`, purchase screens, `/wards`, `/appointments`, `/dashboard`, `/masters`, `/reports`… |

Area route files are loaded automatically (`import.meta.glob("./routes/*.js")`), so a new file in
`src/routes/` is picked up without editing `router.js`.

Forms that still open in Desk are listed in `DESK_ONLY` in `data/sections.js`.

## Calling the backend

`frontend/src/data/api.js`:

```js
import { api } from "@/data/api"
const rows = await api("metta.vue.billing.get_billing_queue", { ... })
```

- `api(method, args)` wraps frappe-ui `call`. `errorText(e)` turns a server error into a readable message.
- Constants `REG`, `VISIT`, `DC` hold DocType controller paths, so Vue reuses the same
  whitelisted methods as Desk.
- Saving documents goes through `frappe.client` (insert / save / submit), so server-side
  validation always runs.
- Server methods used only by Vue live in `metta/vue/*.py` and `metta/api.py`.
- Session and roles: `data/session.js` (`metta.api.get_session_context`). Use `hasRole()` to hide UI;
  System Manager always passes. **Hiding UI is not security**: the server must check permissions too.

## Running it

```bash
cd apps/metta/frontend
yarn install
yarn dev          # dev server on :8080, proxies API calls to bench on :8000
```

Open `http://<your-site>:8080/hmis` (for example `http://hmis.localhost:8080/hmis`). `bench start`
must be running.

```bash
yarn build        # production build into metta/public/frontend + metta/www/hmis.html
yarn watch        # rebuild on change, served by bench at :8000/hmis
node scripts/check.cjs   # quick compile check of all .vue files
```

## Conventions

- Use frappe-ui components first; keep screens consistent with the existing ones.
- Role-based sidebar items: `data/sections.js` and `components/AppSidebar.vue`.
- Role landing pages: `data/landing.js` (first match wins).
- Report cards: `data/reports/catalog.js` (filtered by role), routes in `routes/reports.js`.
