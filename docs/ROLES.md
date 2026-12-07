# Roles and permissions

All roles come from the fixture `metta/fixtures/role.json`. After login, every HMIS role lands on
`/hmis` (`role_home_page` in `hooks.py`).

## What each role does

| Role | Lands on (Vue) | Can do |
|---|---|---|
| Front Desk | Home | Register patients, create visits and appointments. Read consultations, vitals, discharge documents, advances. |
| Nurse | Nurse list | Record vitals, bed transfers. |
| Doctor | Doctor dashboard | Consultations, discharge summaries, own leave, order tests, change admission status. **Sees only their own patients** (and referred ones). |
| Lab Staff | Lab worklist | Collect samples, enter results. Cannot report a Lab Test. |
| Lab Verifier | Lab worklist | Verify and report results. |
| Billing Staff | Billing section | Create, submit and cancel bills and discharge bills. |
| Pharmacy Staff | Pharmacy home | Read bills and stock to dispense (read-only). |
| Store Staff | Store section | Purchase orders, receipts, quality inspection, purchase bills and returns, transfers, adjustments, reconciliation. Marks POs sent to dealer. |
| Warehouse Staffs | Warehouse section | Raise indents, stock transfers. |
| Purchase Approver | Store section | Approve or reject purchase orders and purchase bills. **Sees only those Pending Approval.** |
| Account Staff | Accounts section | Payment entries, purchase bills, patient advances. Collection and GST reports. |
| Management | Hospital dashboard | Read-only on clinical and finance data; hospital dashboard. |
| CHW Coordinator | — | No metta access; works in the chw app (permissions come from a Custom DocPerm fixture). |
| System Manager | first landing entry | Everything, including masters and theme settings. |

## Where this is defined

| What | Where |
|---|---|
| DocType permissions | Each DocType's JSON (`permissions`) |
| Row-level rules ("only my patients", "only pending approval") | `permission_query_conditions` and `has_permission` in `hooks.py`, implemented in each DocType's `.py` |
| Landing page per role | `frontend/src/data/landing.js` (`LANDING`, first match wins) |
| Sidebar sections per role | `frontend/src/data/sections.js` (`SECTIONS`) and `frontend/src/components/AppSidebar.vue`. Masters has `roles: []`, so only System Manager sees it. |
| Desk home tiles (only HMIS and CHW App) | `metta/utils/desk_home.py` |
| Management read access | Patch `management_read_custom_perms` |

DocTypes with row-level rules: Patient Visit, Nurse Interventions, Doctor Consultation,
Appointment, Diagnostic Test, Discharge Summary, Doctor Leave, Purchase Order, Purchase Bill
(and `has_permission` on Doctor Master).

## Giving someone access

1. Create the User and give them the role(s).
2. A doctor also needs a **Doctor Master** record linked to their user, or they cannot consult.
3. Store users who should get reorder emails must be set as `notify_user` on the Item Reorder Level.
