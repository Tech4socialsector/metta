import frappe

# Hospital Print Settings is a new, friendlier editor for what the
# hospital's one real Letter Head record already has - seeded with those
# exact live values so the first time anyone opens this form, it matches
# what's actually printing today, instead of showing blank fields that
# would wipe the letterhead on first save. Named "Hospital Print Settings",
# not "Print Settings" - that name is already Frappe core's own singleton
# (frappe.printing.doctype.print_settings), used by every print render;
# reusing it would silently replace the core one site-wide.
SEED = {
	"hospital_name": "LANDOUR COMMUNITY HOSPITAL",
	"tagline": "(A unit of Emmanuel Hospital Association, New Delhi)",
	"address": "MUSSOORIE - 248179, DEHRADUN, UTTARAKHAND",
	"phone": "01352632053, 2632666, 8449444493",
	"email": "mussoorie@eha-health.org",
	"show_gst_breakup": 1,
}


def execute():
	frappe.reload_doc("metta", "doctype", "hospital_print_settings")
	doc = frappe.get_single("Hospital Print Settings")
	if doc.hospital_name:
		# Already filled in (a second run, or someone already edited it) -
		# never overwrite real edits with the seed values.
		return
	doc.update(SEED)
	doc.save(ignore_permissions=True)
