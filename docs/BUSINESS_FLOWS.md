# Business flows

How the hospital works in this app, step by step, and where each step lives in the code.
Paths are relative to the `metta/` Python package.

## 1. Patient journey (OP)

```mermaid
sequenceDiagram
    participant FD as Front Desk
    participant N as Nurse
    participant D as Doctor
    participant L as Lab
    participant B as Billing
    FD->>FD: Patient Registration (HIN) + Patient Visit (OP)
    Note right of FD: Nurse Interventions created automatically (Pending)
    N->>N: Record vitals → Completed
    N-->>D: doctor dashboard refreshes
    D->>D: Doctor Consultation: notes, diagnosis, prescription, tests
    Note right of D: one Diagnostic Test per suggested test
    D->>B: Billing (pharmacy + services)
    B-->>L: submitted bill marks tests as paid
    L->>L: collect sample → enter result → verify → Reported
```

### 1.1 Registration
`metta/doctype/patient_registration/patient_registration.py`

- Created in the Vue screen `/hmis/register` (`metta.api.register_patient`, which creates the
  registration **and** the first OP visit in one transaction) or in Desk.
- `validate`: phone is digits only (max 10), age is worked out from date of birth, full name from first + last name.
- **Billing category and charity:** "General" gets 0 % charity; other categories take the % from
  their Category Price Adjustment.
- A Staff Dependent son or daughter aged 21 or over is moved to General (also a daily job,
  `age_out_staff_dependents`).
- Helpers: `find_possible_duplicates` (same phone), `find_chw_field_matches` /
  `link_chw_field_record` (link to a CHW family member), `get_location_by_pincode`.

### 1.2 Patient Visit
`metta/doctype/patient_visit/patient_visit.py`

- Named `OP-YYYY-#####` or `IP-YYYY-#####`.
- The OP fee comes from **Registration type Master** (New Reg, Revisit, Emergency…).
  `has_prior_visit_of_type` suggests New Reg vs Revisit.
- Charity or increase comes from the patient's billing category (only when its status is Active).
  A typed charity amount is allowed only for General.
- Checks: bed and room availability, MLC details, discharge rules, the category cannot change after save.
- `after_insert`: creates a blank **Nurse Interventions** (OP only), notifies the doctor's
  dashboard in real time, and checks in the appointment if the visit came from one.

### 1.3 Nurse vitals
`metta/doctype/nurse_interventions/nurse_interventions.py`

- Vitals are checked against `VITAL_RANGES`; BP format is checked; BMI is calculated.
- Saving with a temperature sets the status to **Completed** and refreshes the doctor's dashboard.
- Careful: the field `patient_registration` here links to **Patient Visit**; `patient_unique_id`
  links to Patient Registration.
- IP visits reuse the OP visit's vitals.

### 1.4 Doctor Consultation
`metta/doctype/doctor_consultation/doctor_consultation.py`

- The logged-in user must be a doctor (Doctor Master linked to the user) and the visit must be assigned to them.
- **Prescription:** only Medicine items with stock in the Pharmacy store are offered.
- **Tests:** on save, `sync_diagnostic_tests` creates one **Diagnostic Test** per suggested test;
  removed tests that are still unpaid are cancelled.
- **Referral:** setting `referred_to` moves the visit to that doctor (`route_referral`).
- The first consultation marks the appointment Completed.

## 2. Lab
`metta/doctype/diagnostic_test/diagnostic_test.py`, `laboratory/`

```mermaid
stateDiagram-v2
    [*] --> Ordered
    Ordered --> SampleCollected: collect_samples (paid)
    SampleCollected --> ResultEntered: all values entered
    ResultEntered --> Reported: Lab Verifier
    SampleCollected --> Ordered: sample rejected
    Ordered --> Cancelled
    SampleCollected --> Cancelled
    ResultEntered --> Cancelled
    Reported --> [*]
```

| Step | Rule |
|---|---|
| Paid | A submitted Billing that contains the test's service item sets `is_paid` (`update_paid_from_bill`, from `hooks.py` doc_events). Cancelling the bill unsets it. |
| Sample Collected | `collect_samples` creates one **Lab Sample** per patient and sample type. If Lab Settings `pay_before_sample` is on (default), unpaid tests cannot be collected. `due_on` = now + TAT. |
| Result rows | Copied from the Lab Test Template once, using the child, female or male range (child age limit in Lab Settings, default 12). |
| Result Entered | Every row needs a value, or a text result or attachment. |
| Reported | For "Lab Test" type only a **Lab Verifier** (or System Manager) can report, and not the same person who entered the result unless `allow_same_person_verify` is on. A critical value needs "informed to" and "informed on". |
| Cancelled | Needs a reason. Reported and Cancelled tests are locked. |

Flags: Normal, Low, High, Critical Low, Critical High, Abnormal. The doctor sees values only after Reported.

## 3. Billing
`sales/doctype/billing/billing.py` (submittable, `SB-YYYY-#####`)

A bill has `pharmacy_items` and `service_items`. Bill type is Pharmacy, Service or Mixed.

**Per row**
```
amount     = qty × rate
gst_amount = amount × GST %     (CGST = SGST = half)
net_amount = amount + gst_amount
```

**Bill totals**
```
net_amount     = pharmacy total + service total (with GST)
charity        = charity % of net (or a typed amount), limited by charity_scope (Pharmacy / Service / Both)
payable_amount = net − charity        (or net + % for an "Increase" category)
amount_due     = payable − advance used (IP only)
amount_collected defaults to amount_due and cannot exceed it
```

- **Rates:** medicines and consumables use the batch's `selling_rate`; services use the item's
  `standard_selling_rate`.
- **Store:** pharmacy rows come from the active Pharmacy warehouse. Never the Central Store.
- **Batch:** `get_fefo_batch` picks the earliest-expiring batch that has stock.
- **On submit:** stock is reduced (Stock Ledger Entry per pharmacy row); for IP, the advance used
  is recorded in the visit's passbook. Cancel reverses both.
- `get_billing_items_for_consultation` turns a consultation (prescription + tests) into one bill.
- The first bill of an IP visit gets the item `IP-ADMISSION-CHARGE`.

Tests for these rules: `sales/doctype/billing/test_billing.py`.

## 4. IP admission and discharge

```mermaid
flowchart LR
    OP["OP visit"] -- "Admit Patient" --> IP["IP visit<br/>(bed, ward)"]
    IP --> ADV["Patient Advance<br/>(deposits)"]
    IP --> BILLS["Billings<br/>(use the advance)"]
    BILLS --> DB["Discharge Bill<br/>(compiles all bills)"]
    ADV --> DB
    DB -- "submitted and<br/>balance ≤ 0" --> DS["Discharge Summary"]
```

1. **Admit:** "Admit Patient" on an OP visit (`get_admission_defaults`, or `api.create_ip_admission`
   from Vue) creates an IP visit. The same OP visit cannot be admitted twice. Bed clashes are blocked.
   Only a Doctor (or System Manager) can change `admission_status` (Admitted / Discharged).
2. **Advance** (`sales/doctype/patient_advance`): IP only, amount > 0. Recorded in the passbook.
   An advance cannot be reduced below what submitted bills already used. Warning at 80 % used.
3. **Discharge Bill** (`sales/doctype/discharge_bill`, `DB-YYYY-#####`): only when the visit is
   Discharged, one per admission. `compile_discharge_bill` collects all non-cancelled bills.
   `balance_due = total billed − advance adjusted − amount collected`. All bills must be submitted first.
4. **Discharge Summary** (`metta/doctype/discharge_summary`): allowed only after the discharge bill
   is submitted **and** the balance is 0 or less. One per visit.

## 5. Appointments
`metta/doctype/appointment/appointment.py`

- Date not in the past; the doctor is not on leave (Doctor Leave); the time is inside the doctor's
  weekly slot (Doctor Master → Doctor Schedule Slot) and the slot is not full (`max_patients`).
- Scheduled → **Checked-in** (an OP visit is created from it) → **Completed** (first consultation). Or Cancelled.

## 6. Stock and purchase

```mermaid
flowchart LR
    IND["Stock Indent<br/>(sub-store asks)"] --> PO["Purchase Order<br/>→ Approver"]
    PO --> PR["Purchase Receipt<br/>(Central Store, creates batches)"]
    PR --> QI["Quality Inspection"]
    PR --> PB["Purchase Bill<br/>→ Approver"]
    PB -- "approve_bill:<br/>STOCK IN" --> CS[("Central Store")]
    PB --> PAY["Payment Entry"]
    CS -- "Stock Transfer<br/>dispatch → confirm" --> SUB[("Pharmacy /<br/>sub-stores")]
    SUB -- "Billing" --> PAT["Patient"]
    SUB -- "Material Issue" --> USE["OT / ICU / Ward"]
```

All stock movement goes through `stock/doctype/stock_ledger_entry/stock_ledger_entry.py`:
`create_stock_ledger_entry` writes the ledger row and updates **Stock Balance**; cancels write
reversing rows (`reverse_stock_ledger_entries`), nothing is deleted. When stock drops below an
**Item Reorder Level**, an email goes to that level's `notify_user`.

| Document | What it does to stock | Notes |
|---|---|---|
| Stock Indent | none | Raised by a sub-store, never the Central Store. Setting status to Submitted emails Store Staff. Becomes Partially Issued / Issued from transfers. |
| Purchase Order | none | Submit → Pending Approval (emails Purchase Approver). `approve_order` / `reject_order`. Store Staff marks it Sent to Dealer (emails supplier). |
| Purchase Receipt | **none** | Must be into the Central Store. Creates batches, updates received qty on the PO. |
| Quality Inspection | none | Accepted + rejected = delivered. Reason needed for rejected qty. |
| Purchase Bill | **+ Central Store, on approval** | Submit → Pending Approval. `approve_bill` adds stock (incl. free units) and sets batch selling/purchase rates. `cancel_approval` reverses. |
| Payment Entry | none | Updates the purchase bill's paid amount. |
| Purchase Return | − from store | Emails supplier. Credit Received or Replacement Pending → Replacement Received. |
| Stock Transfer | − from store on submit, + to store on `confirm_receipt` | A difference creates a discrepancy to resolve (Written Off / Reissued). |
| Billing | − Pharmacy | See section 3 |
| Material Issue | − | Consumption without a bill |
| Stock Adjustment | − | Write-off |
| Stock Reconciliation | ± difference | Physical count; reason needed when different |
| Sales Return | + (only some reasons) | Restocks for Not Required, Discontinued by Doctor, Excess Dispensed, once `is_received` is ticked |

A daily job (`stock/tasks.send_expiry_alerts`) emails batches expiring in the next 15 days.
