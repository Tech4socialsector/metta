# Known issues and gaps

Found while writing these docs (December 2026). Pick these up as tasks.

| Issue | Where | Risk |
|---|---|---|
| `_wipe_all_data.py` deletes all metta data and **all naming series for every app**, with no confirmation or site check | `metta/_wipe_all_data.py` | High. Add a guard or remove it. |
| The daily expiry alert goes to one hard-coded personal address (marked "TEMPORARY") | `metta/stock/tasks.py` | Alerts reach the wrong person. Move to a setting or a role. |
| `chw` is required but not in `required_apps` | `hooks.py` | Install fails or features break without chw |
| Only Billing has tests; the other 28 test files are empty | `test_*.py` | Regressions go unnoticed |
| `_e2e_test.py` and `_seed_local_group_test.py` use fields that no longer exist | `metta/` | Scripts fail |
| IGST is not implemented (only CGST/SGST) | Purchase Bill | Inter-state purchases taxed wrongly |
| The item `IP-ADMISSION-CHARGE` must exist with that exact name | `billing.py` | IP first bill misses the admission charge |
| Nurse Interventions field `patient_registration` actually links to Patient Visit | DocType JSON | Confusing when writing queries |
| `GrlForGst.vue` exists but has no route | `frontend/src/pages/Reports` | Dead code |
| Empty leftover folders: `master/doctype/medicine_item`, `parent_item_group`, `metta/doctype/patient_details`, `stock/doctype/test` | | Clutter |
