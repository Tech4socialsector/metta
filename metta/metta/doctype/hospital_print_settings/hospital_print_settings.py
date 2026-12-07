# Copyright (c) 2026, tfss and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

# Fallback only - the logo path already live on the one real Letter Head
# record, kept so a site that never uploads its own logo here doesn't lose
# it. Once this form's own `logo` is set, that takes over instead.
DEFAULT_LOGO_SRC = "/assets/metta/images/lch.svg"


class HospitalPrintSettings(Document):
	def validate(self):
		self.sync_letter_head()

	def sync_letter_head(self):
		# Single source of truth stays Letter Head - every existing Print
		# Format already reads from it by name, so this form is just a
		# friendlier editor for the same content, not a parallel mechanism
		# every print format would need to be taught about.
		letter_head = frappe.db.get_value("Letter Head", {"is_default": 1}, "name")
		if not letter_head:
			return

		content = f"""<div style="display: flex; align-items: center; justify-content: center; gap: 20px; border-bottom: 2px solid #000000; padding-bottom: 10px; margin-bottom: 6px;">
	<img src="{frappe.utils.escape_html(self.logo or DEFAULT_LOGO_SRC)}" style="height: 80px;">
	<div style="text-align: center;">
		<div style="font-size: 22px; font-weight: 700; font-family: Arial, Helvetica, sans-serif;">{frappe.utils.escape_html(self.hospital_name or "")}</div>
		<div style="font-size: 13px; font-style: italic; font-family: Arial, Helvetica, sans-serif;">{frappe.utils.escape_html(self.tagline or "")}</div>
		<div style="font-size: 14px; font-weight: 700; font-family: Arial, Helvetica, sans-serif; margin-top: 4px;">{frappe.utils.escape_html(self.address or "")}</div>
		<div style="font-size: 13px; font-weight: 700; font-family: Arial, Helvetica, sans-serif;">Ph: {frappe.utils.escape_html(self.phone or "")}, E-mail: {frappe.utils.escape_html(self.email or "")}</div>
	</div>
</div>"""
		footer = (
			f'<div style="text-align:center;font-size:11px;color:#556;">{frappe.utils.escape_html(self.footer_note)}</div>'
			if self.footer_note
			else None
		)
		frappe.db.set_value("Letter Head", letter_head, {"content": content, "footer": footer})
