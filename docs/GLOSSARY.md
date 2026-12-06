# Glossary

## Patients and visits

| Term | Meaning |
|---|---|
| **OP** | Out-patient: a visit without admission. `Patient Visit.registration_category = OP`, named `OP-YYYY-#####`. |
| **IP** | In-patient: an admission. Always created from an OP visit (`converted_from_registration`). Named `IP-YYYY-#####`. |
| **HIN** | The patient's registration number, `HIN-######` (Patient Registration name). Shown as "HMIS HIN" in the CHW app. |
| **UHIN ID** | The label of `Patient Visit.uhin_id`, which links a visit to its Patient Registration (HIN). |
| **UID** | "Identification Number (UID)" on Patient Registration. Unique; hidden in Desk. |
| **New Reg / Revisit / Emergency** | Registration types (Registration type Master), each with its own fee. Tracked separately for General and Emergency visits. |
| **MLC** | Medico-Legal Case (for example an accident or assault). `is_mlc_case` requires an MLC number, type, who brought the patient and the police station. |
| **Referral** | A doctor sets `referred_to` on a consultation; the visit moves to that doctor. |
| **Bed Transfer** | Created automatically when an IP patient's bed changes. |
| **Advance** | Money an IP patient deposits (Patient Advance). Bills use it up; the balance is shown in the **Advance Tracking** passbook on the visit. |

## Billing

| Term | Meaning |
|---|---|
| **Billing category** | A **Category Price Adjustment** record: Staff, Staff Dependent, General, Corporate… It decides the patient's discount or surcharge. |
| **Charity** | A discount on a bill or fee. Either the category's % or (General only) a typed amount. `charity_scope` says whether it applies to Pharmacy, Service or Both. |
| **Increase adjustment** | A category with `adjustment_type = "Increase"`: the % is **added** to the bill (for example corporate patients). The Vue screen labels it "TDS Percent". |
| **Staff Dependent age-out** | A staff member's son or daughter becomes "General" at age 21 (daily job). |
| **Credit - Corporate** | Payment mode for corporate patients; needs a Corporate Customer. |
| **GST / CGST / SGST / IGST** | Indian goods and services tax. Split half CGST, half SGST. IGST is not implemented. |
| **HSN** | Tax code (HSN Master) that sets an item's GST %. |
| **GRL for GST** | GST register page: output tax vs input tax. |
| **Local group** | Old name for the department-wise collection grouping in the Daily Collection report. |

## Lab

| Term | Meaning |
|---|---|
| **Diagnostic Test** | One ordered test (Lab Test, X-Ray or Scan). Named `DGT-YYYY-#####`. |
| **Lab Test Template** | Defines a test: its service item, sample type, parameters, normal and critical ranges, TAT. |
| **Lab Sample** | One tube/sample collected from a patient, `LS-YYYY-#####`. Can be rejected. |
| **TAT** | Turnaround time: `turnaround_hours` on the template; `due_on` = collection time + TAT. |
| **Critical value** | A result outside the critical range. The lab must record who was informed, and when, before reporting (NABL requirement). |
| **NABL** | National Accreditation Board for Testing and Calibration Laboratories. |
| **Verifier** | A second person (Lab Verifier) who checks results before the report is released. |

## Stock and purchase

| Term | Meaning |
|---|---|
| **Central Store** | Main store. Suppliers deliver only here. |
| **Sub-store** | Pharmacy, Lab, OT, ICU, Ward… They get stock from the Central Store by indent and transfer. |
| **Indent** | A sub-store's request for stock (Stock Indent). |
| **FEFO** | First Expiry, First Out: pick the batch that expires first, skipping expired batches. |
| **Batch** | A lot of an item with an expiry date, purchase rate and selling rate. Named `{item}-{batch_no}`. |
| **SLE** | Stock Ledger Entry: one row per stock movement. **Stock Balance** keeps the current quantity per item and store. |
| **FSN** | Fast / Slow / Non-moving item analysis. |
| **Packing / No of Unit** | Purchase pack maths: quantity = packing × number of units. |
| **Pack MRP / Single Tablet Price** | Selling price per unit = pack MRP with GST taken out, divided by packing. |
| **Material Issue** | Stock used by OT, ICU or a ward without a patient bill. |

## Other

| Term | Meaning |
|---|---|
| **CHW** | Community Health Worker. The `chw` app records field visits; a CHW family member can be linked to an HMIS patient. |
| **Desk** | Frappe's built-in admin UI at `/app`. |
| **Vue app** | The staff UI at `/hmis`, source in `frontend/`. |
