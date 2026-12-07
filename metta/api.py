# Copyright (c) 2026, tfss and contributors
# For license information, please see license.txt

# Server methods for the HMIS Vue frontend (frontend/, served at /hmis). Desk
# keeps working exactly as before - nothing here replaces a Desk form; these
# only give the Vue screens the same records and the same validations.

import re

import frappe
from frappe import _
from frappe.utils import cint

from metta.metta.doctype.patient_registration.patient_registration import link_chw_field_record

# Copied from the Patient Registration onto the new OP visit - the same values
# Patient Visit's own fetch_from (uhin_id.*) pulls in when Desk picks a UHIN.
VISIT_FIELDS_FROM_REGISTRATION = {
	"first_name": "first_name",
	"last_name": "last_name",
	"patient_name": "patient_name",
	"sex": "sex",
	"dob": "dob",
	"blood_group": "blood_group",
	"marital_status": "marital_status",
	"uid": "uid",
	"phone": "phone",
	"email": "email",
	"address": "address",
	"billing_category": "billing_category",
	"company_name": "corporate_customer",
}

# Never taken from the browser - Frappe owns these on every insert.
PROTECTED_KEYS = {"name", "doctype", "docstatus", "owner", "creation", "modified", "modified_by", "idx"}


def _clean(values, doctype):
	# Only real fields of the doctype go through, so a stray key from the
	# browser can't set something the Desk form would never let anyone set.
	valid = {df.fieldname for df in frappe.get_meta(doctype).fields}
	return {k: v for k, v in (values or {}).items() if k in valid and k not in PROTECTED_KEYS}


@frappe.whitelist(methods=["POST"])
def register_patient(registration, visit, chw_family_member=None):
	"""New patient walk-in: Patient Registration (UHIN) + today's OP Patient Visit.

	Both inserts run through each doctype's own validate()/after_insert, with
	the caller's own permissions - exactly what saving the two Desk forms one
	after the other does. They share this request's transaction, so a visit
	that fails validation (e.g. missing Gender) also undoes the registration,
	instead of leaving a half-registered patient behind.
	"""
	registration = frappe.parse_json(registration)
	visit = frappe.parse_json(visit)

	reg = frappe.get_doc({"doctype": "Patient Registration", **_clean(registration, "Patient Registration")})
	reg.insert()

	# First visit: the visit's billing category and company are the patient's.
	pv = _insert_op_visit(reg, _clean(visit, "Patient Visit"), visit_has_own_category=False)

	# Same write-back Desk does in Patient Registration's after_save, once the
	# registration has its real HIN name.
	if chw_family_member:
		link_chw_field_record(reg.name, chw_family_member)

	return {"patient_registration": reg.name, "patient_visit": pv.name}


@frappe.whitelist(methods=["POST"])
def create_op_visit(uhin_id, visit):
	"""Returning patient: a new OP Patient Visit against their existing UHIN.

	Registration happens once per patient; every later visit is only this.
	Same as Desk's New Patient Visit with the UHIN picked.
	"""
	reg = frappe.get_doc("Patient Registration", uhin_id)
	reg.check_permission("read")
	pv = _insert_op_visit(reg, _clean(frappe.parse_json(visit), "Patient Visit"), visit_has_own_category=True)
	return {"patient_registration": reg.name, "patient_visit": pv.name}


@frappe.whitelist(methods=["POST"])
def create_ip_admission(op_visit, admission):
	"""OP -> IP: the Vue counterpart of Desk's "Admit Patient" button.

	get_admission_defaults() is the same call the Desk button makes - it
	refuses anything but an OP visit, and an OP visit that was already
	admitted. The new IP visit then goes through Patient Visit's own validate
	(bed/room occupied, inactive room, MLC No required, IP needs
	converted_from_registration), exactly as when it is saved in Desk.
	"""
	from metta.metta.doctype.patient_visit.patient_visit import get_admission_defaults

	defaults = get_admission_defaults(op_visit)
	reg = frappe.get_doc("Patient Registration", defaults["uhin_id"])
	reg.check_permission("read")

	values = _clean(frappe.parse_json(admission), "Patient Visit")
	# Desk's new form starts from these defaults; Front Desk may still change
	# department / doctor on the admission itself.
	for key, value in defaults.items():
		if key in ("department_name", "doctor_name") and values.get(key):
			continue
		values[key] = value
	# Demographics, as the IP form's fetch_from (uhin_id.*) fills them. Billing
	# category / company come from the OP visit's defaults, not re-fetched.
	for visit_field, reg_field in VISIT_FIELDS_FROM_REGISTRATION.items():
		if visit_field in ("billing_category", "company_name"):
			continue
		values[visit_field] = reg.get(reg_field)
	values["registration_category"] = "IP"
	pv = frappe.get_doc({"doctype": "Patient Visit", **values})
	pv.insert()
	return {"patient_registration": reg.name, "patient_visit": pv.name}


def _insert_op_visit(reg, visit_values, visit_has_own_category):
	for visit_field, reg_field in VISIT_FIELDS_FROM_REGISTRATION.items():
		# On a returning patient's visit, Billing Category / Company Name are
		# the visit's own editable fields in Desk (they only start from the
		# patient's values), so what Front Desk chose is kept.
		if (
			visit_has_own_category
			and visit_field in ("billing_category", "company_name")
			and visit_field in visit_values
		):
			continue
		visit_values[visit_field] = reg.get(reg_field)
	# A walk-in always starts as OP - Patient Visit's own validate refuses a
	# new IP visit without "Admit Patient" anyway.
	visit_values["registration_category"] = "OP"
	visit_values["uhin_id"] = reg.name
	pv = frappe.get_doc({"doctype": "Patient Visit", **visit_values})
	pv.insert()
	return pv


@frappe.whitelist()
def search_patients(txt=""):
	# Front Desk's one search box: name, UHIN and mobile number together.
	# Several words narrow it down - every word must match one of the three,
	# so "mercy 5650" is Mercy with that number (user, 2026-11-02). get_list
	# (not get_all) so each user only ever sees what their own permissions allow.
	txt = (txt or "").strip()
	# Only digits, spaces and + - ( ) is one phone number typed with spaces
	# ("+91 88385 25650"), not several words.
	if set(txt) <= set("0123456789 +-()") and _digits(txt):
		words = [txt]
	else:
		words = [w for w in txt.replace(",", " ").split() if w]
	if not words or len(" ".join(words)) < 2:
		return []

	# The database narrows by the longest word; the other words are checked here.
	first = max(words, key=len)
	candidates = frappe.get_list(
		"Patient Registration",
		or_filters=_word_filters(first),
		fields=["name", "patient_name", "phone", "sex", "age", "billing_category"],
		order_by="modified desc",
		limit_page_length=10 if len(words) == 1 else 200,
	)
	rest = [w for w in words if w is not first]
	return [p for p in candidates if all(_matches(p, w) for w in rest)][:10]


def _digits(text):
	# Typed with spaces or +91 is still the same number: compare digits only.
	d = "".join(ch for ch in text if ch.isdigit())
	return d[2:] if len(d) > 10 and d.startswith("91") else d


def _word_filters(word):
	like = f"%{word}%"
	filters = {"patient_name": ["like", like], "name": ["like", like]}
	if len(_digits(word)) >= 2:
		filters["phone"] = ["like", f"%{_digits(word)}%"]
	return filters


def _matches(patient, word):
	w = word.lower()
	digits = _digits(word)
	return (
		w in (patient.patient_name or "").lower()
		or w in (patient.name or "").lower()
		or (len(digits) >= 2 and digits in _digits(patient.phone or ""))
	)


@frappe.whitelist()
def get_masters_overview(doctypes):
	"""Record count and last update of each master, for the Vue Masters page
	(one call instead of one count per card). Masters the user can't read are
	left out, as on Desk. A settings (single) doctype has no records: it is
	reported as set up once it has been saved."""
	doctypes = frappe.parse_json(doctypes) if isinstance(doctypes, str) else doctypes
	out = {}
	for dt in doctypes or []:
		if not frappe.db.exists("DocType", dt) or not frappe.has_permission(dt, "read"):
			continue
		if frappe.get_meta(dt).issingle:
			# tabSingles has no creation column, so get_value's default
			# ordering fails there - read it with plain SQL.
			rows = frappe.db.sql("select field, value from `tabSingles` where doctype = %s", dt, as_dict=True)
			modified = next((r.value for r in rows if r.field == "modified"), None)
			out[dt] = {"count": None, "single": 1, "modified": modified, "set_up": bool(rows)}
			continue
		count = frappe.db.count(dt)
		modified = frappe.db.get_value(dt, {}, "modified", order_by="modified desc") if count else None
		out[dt] = {"count": count, "single": 0, "modified": modified, "set_up": count > 0}
	return out


@frappe.whitelist()
def get_form_menu():
	"""Every form of this app the user may open, for the Vue "All forms" page.

	Same rule as Desk: a form shows only if the user has read permission on
	its doctype. Child tables are left out - they live inside their parent.
	"""
	modules = frappe.get_module_list("metta")
	rows = frappe.get_all(
		"DocType",
		filters={"module": ["in", modules], "istable": 0},
		fields=["name", "module", "issingle", "is_submittable"],
		order_by="module, name",
	)
	return [
		{
			"doctype": r.name,
			"module": r.module,
			"issingle": r.issingle,
			"is_submittable": r.is_submittable,
			"can_create": bool(not r.issingle and frappe.has_permission(r.name, "create")),
			# The Vue list's Delete / Export Excel show only where Desk allows them.
			"can_delete": bool(not r.issingle and frappe.has_permission(r.name, "delete")),
			"can_export": bool(frappe.permissions.can_export(r.name)),
		}
		for r in rows
		if frappe.has_permission(r.name, "read")
	]


@frappe.whitelist()
def get_doc_permissions(doctype, name=None):
	# Which buttons the Vue form shows - checked per record, so user
	# permissions and permission hooks apply exactly as in Desk.
	doc = frappe.get_doc(doctype, name) if name else None
	check = lambda ptype: bool(frappe.has_permission(doctype, ptype, doc=doc))  # noqa: E731
	return {p: check(p) for p in ("read", "write", "create", "submit", "cancel", "delete")}


@frappe.whitelist()
def get_session_context():
	# The sidebar shows each user only the sections their roles open in Desk.
	user = frappe.session.user
	if user == "Guest":
		frappe.throw(_("Not logged in"), frappe.PermissionError)
	return {
		"user": user,
		"full_name": frappe.utils.get_fullname(user),
		"roles": frappe.get_roles(user),
		# Which roles (besides System Manager, always allowed) may change a
		# Patient Visit's Admission Status - configured in Settings, read here
		# so VisitEdit's own field-level check doesn't hardcode "Doctor".
		"admission_status_roles": [
			row.role for row in frappe.get_cached_doc("Hospital Workflow Settings").admission_status_roles
		],
	}


# App look set from the Vue Settings screen (logo, names, the two theme
# colours). Kept as site-wide defaults rather than a new doctype, so nothing
# in Desk changes and no migrate is needed. Empty values mean "use the
# built-in look" (deep ocean blue + orange, LCH HMIS).
THEME_KEYS = ("app_name", "hospital_name", "logo", "brand_color", "accent_color")
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


@frappe.whitelist(allow_guest=True)
def get_hmis_theme():
	# Guests read it too: the login page shows the hospital's logo and colours.
	return {key: frappe.db.get_default(f"hmis_theme_{key}") or "" for key in THEME_KEYS}


@frappe.whitelist(methods=["POST"])
def save_hmis_theme(theme):
	frappe.only_for("System Manager")
	theme = frappe.parse_json(theme) or {}
	for key in ("brand_color", "accent_color"):
		value = (theme.get(key) or "").strip()
		if value and not _HEX.match(value):
			frappe.throw(_("{0} must be a colour like #0C4A6E").format(key.replace("_", " ").title()))
	for key in THEME_KEYS:
		frappe.db.set_default(f"hmis_theme_{key}", (theme.get(key) or "").strip())
	return get_hmis_theme()


# The Settings screen's "Print Format" card - what prints on the letterhead
# and the Billing Receipt's GST breakup. Unlike the theme above, this is a
# real Single doctype (Hospital Print Settings), not a site default - saving
# it already has to run the doctype's own validate() (it writes the
# letterhead onto Letter Head), which a bare frappe.db.set_default can't do.
PRINT_SETTINGS_KEYS = ("logo", "hospital_name", "tagline", "address", "phone", "email", "footer_note")


@frappe.whitelist()
def get_print_settings():
	# No permission gate beyond being logged in - this is the same hospital
	# name/address/phone already printed on every receipt, and the Settings
	# screen lets any logged-in user view it (only System Manager can edit,
	# enforced below in save_print_settings and client-side via canSave).
	doc = frappe.get_cached_doc("Hospital Print Settings")
	settings = {key: doc.get(key) or "" for key in PRINT_SETTINGS_KEYS}
	settings["show_gst_breakup"] = cint(doc.show_gst_breakup)
	settings["hidden_print_fields"] = [
		{"for_doctype": r.for_doctype, "fieldname": r.fieldname} for r in doc.hidden_print_fields
	]
	return settings


@frappe.whitelist(methods=["POST"])
def save_print_settings(settings):
	frappe.only_for("System Manager")
	settings = frappe.parse_json(settings) or {}
	doc = frappe.get_single("Hospital Print Settings")
	for key in PRINT_SETTINGS_KEYS:
		doc.set(key, (settings.get(key) or "").strip())
	doc.show_gst_breakup = cint(settings.get("show_gst_breakup"))

	doc.set("hidden_print_fields", [])
	for row in settings.get("hidden_print_fields") or []:
		doctype = row.get("for_doctype")
		fieldname = row.get("fieldname")
		if not doctype or not fieldname:
			continue
		# Never trust the client's own idea of "optional" - re-checked here
		# against the doctype's real meta, same as get_doctype_print_fields
		# builds the picker from, so a required field can never be hidden
		# even by a crafted request.
		meta_field = frappe.get_meta(doctype).get_field(fieldname)
		if not meta_field or meta_field.reqd:
			continue
		doc.append("hidden_print_fields", {
			"for_doctype": doctype,
			"fieldname": fieldname,
			"label": meta_field.label or fieldname,
		})
	doc.save()
	return get_print_settings()


# The Settings screen's "Admission Status Permissions" card - which roles
# (besides System Manager, who can always do it) may flip a Patient Visit's
# Admission Status between Admitted and Discharged. Replaces what used to be
# a hardcoded Doctor-only check in Patient Visit's own validate().
@frappe.whitelist()
def get_workflow_settings():
	doc = frappe.get_cached_doc("Hospital Workflow Settings")
	return {
		"admission_status_roles": [row.role for row in doc.admission_status_roles],
		"all_roles": sorted(
			r.name for r in frappe.get_all("Role", filters={"disabled": 0}, fields=["name"])
			if r.name != "System Manager"
		),
	}


@frappe.whitelist(methods=["POST"])
def save_workflow_settings(admission_status_roles):
	frappe.only_for("System Manager")
	roles = frappe.parse_json(admission_status_roles) or []
	doc = frappe.get_single("Hospital Workflow Settings")
	doc.set("admission_status_roles", [])
	for role in roles:
		if frappe.db.exists("Role", role):
			doc.append("admission_status_roles", {"role": role})
	doc.save()
	return get_workflow_settings()


# Every doctype in the app with its own real Print Format - offered on the
# Settings screen's Print Format hub (and its search bar) so the field list
# is always there to browse, same as the prototype. Scoped to doctypes that
# actually have a Print Format behind them - never the full doctype list -
# so every entry here is guaranteed actionable.
PRINT_FORM_DOCTYPES = [
	"Appointment", "Patient Registration", "Patient Visit", "Doctor Consultation",
	"Billing", "Discharge Bill", "Discharge Summary", "Nurse Interventions",
	"Bed Transfer", "Patient Advance", "Diagnostic Test",
	"Purchase Order", "Purchase Bill", "Purchase Receipt", "Purchase Return",
	"Quality Inspection", "Material Issue", "Stock Adjustment",
	"Stock Reconciliation", "Stock Transfer", "Sales Return", "Payment Entry",
	"Stock Indent",
]

# Doctypes whose Print Format has actually been wired to respect
# hidden_print_fields (see Appointment Print's own template). Toggling a
# field for any other doctype in PRINT_FORM_DOCTYPES still saves - the
# setting isn't lost - it just has no visible effect yet on that doctype's
# own printout until its template is connected too. The hub screen shows
# this honestly per card rather than hiding the doctype outright.
WIRED_PRINT_DOCTYPES = set(PRINT_FORM_DOCTYPES)

# Fieldtypes that are layout, not data - never shown as a field to hide.
# Table is here too: a child table (Pharmacy Items, Prescription...) prints
# as its own item table, not a simple show/hide field - there's nothing
# meaningful yet for a single checkbox to toggle about it.
_LAYOUT_FIELDTYPES = {"Section Break", "Column Break", "Tab Break", "HTML", "Button", "Heading", "Table"}


@frappe.whitelist()
def get_print_field_doctypes():
	return [
		{
			"doctype": dt,
			"field_count": len(
				[f for f in frappe.get_meta(dt).fields if f.fieldtype not in _LAYOUT_FIELDTYPES]
			),
			"wired": dt in WIRED_PRINT_DOCTYPES,
		}
		for dt in PRINT_FORM_DOCTYPES
	]


@frappe.whitelist()
def get_doctype_print_fields(doctype):
	if doctype not in PRINT_FORM_DOCTYPES:
		frappe.throw(_("{0} isn't available for print field settings yet.").format(doctype))
	meta = frappe.get_meta(doctype)
	return [
		{"fieldname": f.fieldname, "label": f.label or f.fieldname, "fieldtype": f.fieldtype, "reqd": cint(f.reqd)}
		for f in meta.fields
		if f.fieldtype not in _LAYOUT_FIELDTYPES
	]


@frappe.whitelist()
def get_patient_overview(uhin):
	"""Clinical history, medications, lab reports and billing across every
	visit of one patient, for the Vue Patient page's extra tabs - one call
	instead of one per section. The page's own Visits tab already has the
	visit list and the patient record itself; this only adds what those two
	calls don't cover. A doctype the caller can't read comes back empty
	rather than raising, same as the rest of this page already does."""
	visit_names = [
		v.name for v in frappe.get_list("Patient Visit", filters={"uhin_id": uhin}, fields=["name"], limit_page_length=0)
	]
	empty = {"latest_vitals": None, "latest_history": None, "consultations": [], "lab_tests": [], "billing": []}
	if not visit_names:
		return empty

	latest_vitals = None
	if frappe.has_permission("Nurse Interventions", "read"):
		rows = frappe.get_list(
			"Nurse Interventions",
			# Named "patient_registration" but actually links to Patient Visit.
			filters={"patient_registration": ["in", visit_names]},
			fields=[
				"name", "date", "temperature", "pulse", "respiration", "saturation",
				"height", "weight", "bmi", "bmi_category", "blood_pressure_mmhg",
			],
			order_by="date desc",
			limit_page_length=1,
		)
		latest_vitals = rows[0] if rows else None

	history_rows = frappe.get_list(
		"Patient Visit",
		filters={"name": ["in", visit_names]},
		fields=["name", "allergies", "medication", "medical_history", "surgical_history"],
		order_by="creation desc",
		limit_page_length=1,
	)
	latest_history = history_rows[0] if history_rows else None

	consultations = []
	if frappe.has_permission("Doctor Consultation", "read"):
		consultations = frappe.get_list(
			"Doctor Consultation",
			filters={"patient_consultation": ["in", visit_names]},
			fields=["name", "patient_consultation", "doctor", "consultation_datetime", "diagnosis", "clinical_notes", "follow_up_date"],
			order_by="consultation_datetime desc",
			limit_page_length=0,
		)
		for c in consultations:
			# get_list on a child-table-only doctype resolves its "allowed
			# fields" against DocPerm rows that don't exist for one, and
			# silently drops every field but name - get_all skips that
			# resolution. The caller's read access was already checked
			# above, on the parent Doctor Consultation these rows belong to.
			c["prescribed_items"] = frappe.get_all(
				"Prescription Item",
				filters={"parent": c.name},
				fields=["item_name", "dosage", "duration"],
				order_by="idx",
			)

	lab_tests = []
	if frappe.has_permission("Diagnostic Test", "read"):
		lab_tests = frappe.get_list(
			"Diagnostic Test",
			filters={"patient_visit": ["in", visit_names]},
			fields=["name", "patient_visit", "item_name", "test_type", "status", "ordered_on", "result", "normal_range", "reported_on"],
			order_by="ordered_on desc",
			limit_page_length=0,
		)

	billing = []
	if frappe.has_permission("Billing", "read"):
		billing = frappe.get_list(
			"Billing",
			filters={"patient": ["in", visit_names], "docstatus": 1},
			fields=[
				"name", "patient", "sale_datetime", "total_pharmacy_amount", "total_service_amount",
				"net_amount", "payable_amount", "amount_due", "amount_collected",
			],
			order_by="sale_datetime desc",
			limit_page_length=0,
		)

	return {
		"latest_vitals": latest_vitals,
		"latest_history": latest_history,
		"consultations": consultations,
		"lab_tests": lab_tests,
		"billing": billing,
	}


@frappe.whitelist()
def get_chw_programme_history(uhin):
	"""Community Health Worker field history for this patient, if they were
	ever registered with a CHW and later matched to this hospital record by
	phone number (see find_chw_field_matches/link_chw_field_record). Grouped
	by programme - Preconception, ANC, Birth, Postpartum - so the Patient
	Overview page can show one card per programme that actually has data.
	Doesn't grant the caller any direct access to CHW doctypes: this function
	already requires read access to Patient Registration, then looks up only
	the one Family members row already linked to this exact patient."""
	if not frappe.has_permission("Patient Registration", "read"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)

	family = frappe.db.get_value(
		"Family members",
		{"hmis_patient_registration": uhin},
		["name", "family_member", "village", "health_worker_name"],
		as_dict=True,
	)
	if not family:
		return {"linked": False}

	fm = family.name
	programmes = []

	# Preconception Care
	precon_records = []
	for reg in frappe.get_all(
		"Preconception Reg and Followup",
		filters={"fmid": fm},
		fields=["name", "date_of_visit"],
		order_by="date_of_visit asc",
		ignore_permissions=True,
	):
		precon_records.append({"date": reg.date_of_visit, "tag": "Registration", "title": "Preconception registration", "kv": [["Record", reg.name]]})
		for i, fu in enumerate(
			frappe.get_all(
				"Preconception Followup",
				filters={"parent": reg.name},
				fields=["bp", "temp", "hr", "rr", "height", "weight", "bmi", "date_of_visit", "referral_needed", "referral_made_to", "notes_support_care_provided"],
				order_by="idx asc",
				ignore_permissions=True,
			),
			start=1,
		):
			precon_records.append({
				"date": fu.date_of_visit,
				"tag": f"Follow-up {i}",
				"title": f"Preconception follow-up #{i}",
				"kv": [
					["BP", fu.bp or "—"], ["Temp", fu.temp or "—"], ["Heart rate", fu.hr or "—"],
					["Resp. rate", fu.rr or "—"], ["Height", fu.height or "—"], ["Weight", fu.weight or "—"], ["BMI", fu.bmi or "—"],
				],
				"notes": [["Advice", fu.notes_support_care_provided]] if fu.notes_support_care_provided else [],
				"flag": fu.referral_needed == "Yes",
			})
	if precon_records:
		programmes.append({"key": "preconception", "label": "Preconception Care", "doctype": "Preconception Reg and Followup", "records": precon_records})

	# Antenatal Care (ANC) - Pregnancy Registration, ANC Follow-up header + ANC Followup Child rows, Birth Registration
	anc_records = []
	anc_reg_names = []
	for reg in frappe.get_all(
		"Pregnancy Registration",
		filters={"familymember_id": fm},
		fields=["name", "lmp_date", "estimated_date_of_delivery", "trimester_at_registration", "gravida", "high_risk"],
		order_by="creation asc",
		ignore_permissions=True,
	):
		anc_reg_names.append(reg.name)
		anc_records.append({
			"date": reg.lmp_date,
			"tag": "Registration",
			"title": "ANC registration",
			"kv": [
				["Record", reg.name], ["LMP", reg.lmp_date or "—"], ["EDD", reg.estimated_date_of_delivery or "—"],
				["Trimester", reg.trimester_at_registration or "—"], ["Gravida", reg.gravida or "—"],
			],
			"flag": reg.high_risk == "Yes",
		})
		for hdr in frappe.get_all("ANC Follow-up", filters={"pregnant_id": reg.name}, fields=["name"], ignore_permissions=True):
			i = 0
			for v in frappe.get_all(
				"ANC Followup Child",
				filters={"parent": hdr.name},
				fields=[
					"date", "bp", "weight", "height", "hr", "rr", "temp", "hemoglobin_level", "grbs", "edema", "anemia",
					"good_fetal_movement", "reduced_fetal_movement", "patient_condition", "support_care_provided", "status",
				],
				order_by="idx asc",
				ignore_permissions=True,
			):
				if v.status != "Completed":
					continue
				i += 1
				fetal_movement = "Good" if v.good_fetal_movement else ("Reduced" if v.reduced_fetal_movement else "—")
				anc_records.append({
					"date": v.date,
					"tag": f"Follow-up {i}",
					"title": f"ANC follow-up #{i}",
					"kv": [
						["BP", v.bp or "—"], ["Weight", v.weight or "—"], ["Height", v.height or "—"],
						["Heart rate", v.hr or "—"], ["Resp. rate", v.rr or "—"], ["Temp", v.temp or "—"],
						["Hemoglobin", v.hemoglobin_level or "—"], ["Blood Sugar (GRBS)", v.grbs or "—"],
						["Edema", v.edema or "—"], ["Anemia", v.anemia or "—"], ["Fetal Movement", fetal_movement],
					],
					"notes": [["Notes", v.support_care_provided]] if v.support_care_provided else [],
					"flag": v.patient_condition == "Risk",
				})
	if anc_reg_names:
		for b in frappe.get_all(
			"Birth Registration",
			filters={"prid": ["in", anc_reg_names]},
			fields=["name", "date_of_delivery", "birth_status", "baby_name", "gender", "birth_weight", "place_of_birth", "complication_identified"],
			order_by="date_of_delivery asc",
			ignore_permissions=True,
		):
			anc_records.append({
				"date": b.date_of_delivery,
				"tag": "Delivery",
				"title": "Birth Registration",
				"kv": [
					["Record", b.name], ["Outcome", b.birth_status or "—"], ["Baby", b.baby_name or "—"],
					["Gender", b.gender or "—"], ["Birth weight", b.birth_weight or "—"], ["Place", b.place_of_birth or "—"],
				],
				"flag": b.complication_identified == "Yes",
			})
	if anc_records:
		anc_records.sort(key=lambda r: str(r["date"] or ""))
		programmes.append({"key": "anc", "label": "Antenatal Care (ANC)", "doctype": "Pregnancy Registration", "records": anc_records})

	# Postpartum Care
	pp_records = []
	for reg in frappe.get_all(
		"Postpartum Reg and Followup",
		filters={"fmid": fm},
		fields=["name", "date_of_visit", "delivery_date"],
		order_by="date_of_visit asc",
		ignore_permissions=True,
	):
		pp_records.append({"date": reg.date_of_visit, "tag": "Registration", "title": "Postpartum registration", "kv": [["Record", reg.name], ["Delivery date", reg.delivery_date or "—"]]})
		for i, fu in enumerate(
			frappe.get_all(
				"Postpartum Followup",
				filters={"parent": reg.name},
				fields=[
					"date_of_visit", "bp", "temp", "hr", "rr", "height", "weight", "bmi", "mother_condition",
					"referral_needed", "referral_made_to", "baby_age", "baby_current_weight", "baby_length", "temp_bby", "rr_bby",
				],
				order_by="idx asc",
				ignore_permissions=True,
			),
			start=1,
		):
			pp_records.append({
				"date": fu.date_of_visit,
				"tag": f"Follow-up {i}",
				"title": f"Postpartum follow-up #{i}",
				"kv": [
					["BP", fu.bp or "—"], ["Temp", fu.temp or "—"], ["Heart rate", fu.hr or "—"],
					["Resp. rate", fu.rr or "—"], ["Height", fu.height or "—"], ["Weight", fu.weight or "—"], ["BMI", fu.bmi or "—"],
					["Baby Age", fu.baby_age or "—"], ["Baby Weight", fu.baby_current_weight or "—"],
					["Baby Length", fu.baby_length or "—"], ["Baby Temp", fu.temp_bby or "—"], ["Baby Resp. rate", fu.rr_bby or "—"],
				],
				"notes": [["Referred to", fu.referral_made_to]] if fu.referral_made_to else [],
				"flag": fu.mother_condition == "Risk",
			})
	if pp_records:
		programmes.append({"key": "postpartum", "label": "Postpartum Care", "doctype": "Postpartum Reg and Followup", "records": pp_records})

	return {
		"linked": True,
		"family_member": fm,
		"patient_name": family.family_member,
		"village": family.village,
		"health_worker": family.health_worker_name,
		"programmes": programmes,
	}
