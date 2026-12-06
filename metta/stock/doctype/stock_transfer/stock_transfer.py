# Copyright (c) 2026, tfss and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, now_datetime
from frappe.utils.pdf import get_pdf

from metta.purchase_order.doctype.purchase_receipt.purchase_receipt import get_latest_batch_for_item
from metta.purchase_request.doctype.stock_indent.stock_indent import refresh_issuing_status
from metta.stock.doctype.stock_ledger_entry.stock_ledger_entry import (
	create_stock_ledger_entry,
	reverse_stock_ledger_entries,
	validate_sufficient_stock,
)


class StockTransfer(Document):
	def validate(self):
		if self.from_warehouse and self.to_warehouse and self.from_warehouse == self.to_warehouse:
			frappe.throw(_("From Warehouse and To Warehouse cannot be the same."))

	def on_submit(self):
		# A transfer is a two-step physical event: stock leaves the source
		# warehouse the moment it's dispatched, but only reaches the
		# destination once someone there confirms receipt (see confirm_receipt).
		# So submit only records the dispatch-out side.
		for row in self.items:
			validate_sufficient_stock(row.item, self.from_warehouse, row.qty_dispatched)
			create_stock_ledger_entry(
				item=row.item,
				warehouse=self.from_warehouse,
				batch_no=row.batch,
				posting_datetime=self.dispatch_date_time,
				voucher_type="Stock Transfer",
				voucher_no=self.name,
				qty_change=-flt(row.qty_dispatched),
			)
			self.update_stock_indent_qty_issued(row)
		if self.against_indent:
			refresh_issuing_status(self.against_indent)
		self.db_set("status", "Dispatched", update_modified=False)

	def on_cancel(self):
		reverse_stock_ledger_entries("Stock Transfer", self.name)
		for row in self.items:
			self.update_stock_indent_qty_issued(row, reverse=True)
		if self.against_indent:
			refresh_issuing_status(self.against_indent)
		self.db_set("status", "Cancelled", update_modified=False)

	def update_stock_indent_qty_issued(self, row, reverse=False):
		if not self.against_indent:
			return
		indent_item = frappe.db.get_value(
			"Stock Indent Item",
			{"parent": self.against_indent, "item": row.item},
			["name", "qty_requested", "qty_issued"],
			as_dict=True,
		)
		if not indent_item:
			return
		delta = -flt(row.qty_dispatched) if reverse else flt(row.qty_dispatched)
		new_qty_issued = flt(indent_item.qty_issued) + delta
		frappe.db.set_value(
			"Stock Indent Item",
			indent_item.name,
			{
				"qty_issued": new_qty_issued,
				"qty_pending": flt(indent_item.qty_requested) - new_qty_issued,
			},
		)

	@frappe.whitelist()
	def confirm_receipt(self):
		if self.docstatus != 1:
			frappe.throw(_("Only a dispatched Stock Transfer can be confirmed."))
		if self.status == "Confirmed":
			frappe.throw(_("This Stock Transfer has already been confirmed."))

		has_discrepancy = False
		for row in self.items:
			# qty_confirmed is defaulted to qty_dispatched by the JS the moment
			# a row is added (see stock_transfer.js), so it always carries a
			# real value by the time this runs - a genuine total loss can be
			# recorded as an explicit 0 here without being confused with "not
			# yet set" (0 and "unset" are indistinguishable for a Float field).
			qty_confirmed = flt(row.qty_confirmed)
			# The destination can never receive more than what actually left
			# the source - anything above qty_dispatched would create stock
			# out of nowhere.
			if qty_confirmed > flt(row.qty_dispatched):
				frappe.throw(
					_("Row {0}: Qty Confirmed ({1}) cannot exceed Qty Dispatched ({2}).").format(
						row.idx, qty_confirmed, row.qty_dispatched
					)
				)
			row.db_set("qty_confirmed", qty_confirmed, update_modified=False)
			if qty_confirmed != flt(row.qty_dispatched):
				has_discrepancy = True

			create_stock_ledger_entry(
				item=row.item,
				warehouse=self.to_warehouse,
				batch_no=row.batch,
				posting_datetime=now_datetime(),
				voucher_type="Stock Transfer",
				voucher_no=self.name,
				qty_change=qty_confirmed,
			)

		self.db_set("confirmation_date_time", now_datetime(), update_modified=False)
		self.db_set("confirmed_by", frappe.session.user, update_modified=False)
		self.db_set("status", "Confirmed", update_modified=False)
		if has_discrepancy:
			self.db_set("has_discrepancy", 1, update_modified=False)
			self.db_set("discrepancy_status", "Pending Review", update_modified=False)

	@frappe.whitelist()
	def resolve_discrepancy(self, resolution):
		if not self.has_discrepancy or self.discrepancy_status != "Pending Review":
			frappe.throw(_("There is no pending discrepancy to resolve on this Stock Transfer."))
		if resolution not in ("Written Off", "Reissued"):
			frappe.throw(_("Resolution must be either Written Off or Reissued."))

		self.db_set("discrepancy_status", resolution, update_modified=False)
		self.db_set("resolved_by", frappe.session.user, update_modified=False)
		self.db_set("resolution_date", frappe.utils.today(), update_modified=False)

	@frappe.whitelist()
	def notify_requesting_warehouse(self):
		if self.docstatus != 1:
			frappe.throw(_("Only a submitted Stock Transfer can send a shortfall notice."))
		if not self.against_indent:
			frappe.throw(
				_("This Stock Transfer isn't against a Stock Indent - there's nothing to compare against.")
			)
		if self.shortfall_notice_sent:
			frappe.throw(_("A shortfall notice has already been sent for this Stock Transfer."))

		indent = frappe.get_doc("Stock Indent", self.against_indent)
		rows = self.get_shortfall_rows(indent)
		if not rows:
			frappe.throw(
				_(
					"Everything requested on Indent {0} has been fully transferred - there's nothing pending to notify about."
				).format(indent.name)
			)

		recipient = frappe.db.get_value("User", indent.requested_by, "email")
		if not recipient:
			frappe.throw(
				_("Could not notify anyone - Indent {0}'s Requested By user has no email set.").format(
					indent.name
				)
			)

		html = frappe.render_template(
			"""
			<div style="font-family: sans-serif;">
			<h3>Stock Transfer Shortfall Notice</h3>
			<p>Stock Transfer <b>{{ doc.name }}</b> against Indent <b>{{ indent.name }}</b></p>
			<p>
				Requesting Warehouse: {{ indent.requesting_warehouse }}<br>
				From Warehouse: {{ doc.from_warehouse }}<br>
				Dispatch Date: {{ doc.dispatch_date_time }}
			</p>
			<table border="1" cellpadding="6" style="border-collapse:collapse;">
				<tr><th>Item</th><th>Qty Requested</th><th>Qty Transferred</th><th>Qty Pending</th></tr>
				{% for row in rows %}
				<tr>
					<td>{{ row.item_name }}</td>
					<td>{{ row.qty_requested }}</td>
					<td>{{ row.qty_transferred }}</td>
					<td>{{ row.qty_pending }}</td>
				</tr>
				{% endfor %}
			</table>
			</div>
			""",
			{"doc": self, "indent": indent, "rows": rows},
		)

		frappe.sendmail(
			recipients=[recipient],
			subject=_("Stock Transfer {0}: items still pending on Indent {1}").format(self.name, indent.name),
			message=html,
			attachments=[{"fname": f"{self.name}-shortfall.pdf", "fcontent": get_pdf(html)}],
			reference_doctype="Stock Transfer",
			reference_name=self.name,
		)
		self.db_set("shortfall_notice_sent", 1, update_modified=False)

	def get_shortfall_rows(self, indent):
		# Qty Pending lives on the Indent (it's a running total across every
		# transfer against it, not just this one) - Qty Requested/Transferred
		# are read straight off this transfer's own rows, which already carry
		# them from when they were pulled in.
		indent_items_by_item = {row.item: row for row in indent.items}
		rows = []
		for row in self.items:
			indent_row = indent_items_by_item.get(row.item)
			if not indent_row or flt(indent_row.qty_pending) <= 0:
				continue
			rows.append(
				{
					"item_name": row.item_name,
					"qty_requested": indent_row.qty_requested,
					"qty_transferred": row.qty_dispatched,
					"qty_pending": indent_row.qty_pending,
				}
			)
		return rows


@frappe.whitelist()
def has_pending_shortfall(stock_transfer):
	# Lets the client decide whether to show the "Notify Requesting Warehouse"
	# button at all - nothing to report (or already reported) means no button,
	# rather than a button that just says "nothing pending" when clicked.
	frappe.has_permission("Stock Transfer", "read", throw=True)
	doc = frappe.get_doc("Stock Transfer", stock_transfer)
	if doc.docstatus != 1 or not doc.against_indent or doc.shortfall_notice_sent:
		return False
	indent = frappe.get_doc("Stock Indent", doc.against_indent)
	return bool(doc.get_shortfall_rows(indent))


@frappe.whitelist()
def get_return_transfer_details(stock_transfer):
	# A "return" isn't a special document - it's just a normal Stock Transfer
	# in the opposite direction, using whatever was actually confirmed as
	# received (not what was originally dispatched, in case a discrepancy
	# meant less arrived). The suggested destination is where it came from,
	# but that's an ordinary editable field - it can just as easily go
	# onward to a different warehouse instead of back to the source.
	frappe.has_permission("Stock Transfer", "read", throw=True)
	original = frappe.get_doc("Stock Transfer", stock_transfer)
	if original.status != "Confirmed":
		frappe.throw(_("Only a Confirmed Stock Transfer has stock on hand to return."))

	items = []
	for row in original.items:
		qty = flt(row.qty_confirmed)
		if qty <= 0:
			continue
		items.append(
			{
				"item": row.item,
				"item_name": row.item_name,
				"batch": row.batch,
				# Rows added via add_child() skip the Batch field's own change
				# event, so its usual client-side fetch_from never fires here -
				# fetched explicitly instead, same as get_pending_items_for_transfer.
				"expiry_date": frappe.db.get_value("Batch", row.batch, "expiry_date") if row.batch else None,
				"qty_dispatched": qty,
				"qty_confirmed": qty,
				"unit_of_measure": row.unit_of_measure,
			}
		)

	return {
		"from_warehouse": original.to_warehouse,
		"to_warehouse": original.from_warehouse,
		"against_transfer": original.name,
		"items": items,
	}


@frappe.whitelist()
def get_pending_items_for_transfer(stock_indent: str, from_warehouse: str | None = None):
	# Only what's still outstanding is worth pulling in - if part of the
	# indent was already fulfilled by an earlier Stock Transfer, that portion
	# must not be offered again here.
	frappe.has_permission("Stock Transfer", "read", throw=True)
	indent = frappe.get_doc("Stock Indent", stock_indent)
	rows = []
	for indent_row in indent.items:
		pending_qty = flt(indent_row.qty_requested) - flt(indent_row.qty_issued)
		if pending_qty <= 0:
			continue
		unit_of_measure = frappe.db.get_value("Item", indent_row.item, "unit_of_measure") or ""
		# Rows added by this button skip the Item field's own change event
		# (they're inserted directly, not picked by hand), so the batch
		# auto-fetch that runs on a manual pick never fires here - fetched
		# explicitly instead, reusing the same lookup either way.
		batch = get_latest_batch_for_item(indent_row.item)
		rows.append(
			{
				"item": indent_row.item,
				"item_name": indent_row.item_name
				or frappe.db.get_value("Item", indent_row.item, "item_name")
				or "",
				"batch": batch.name if batch else "",
				"expiry_date": batch.expiry_date if batch else None,
				"qty_requested": indent_row.qty_requested,
				# Lets the store person see straight away whether the
				# requested qty can actually be fulfilled, before they touch
				# Qty Dispatched at all.
				"available_qty": get_available_qty(indent_row.item, from_warehouse),
				"qty_dispatched": pending_qty,
				# Confirmed defaults alongside Dispatched, same as a manually
				# added row - see the JS qty_dispatched trigger for why.
				"qty_confirmed": pending_qty,
				"unit_of_measure": unit_of_measure,
				# The Indent's own name, not the internal child-row ID - that
				# hash means nothing to a person reading the grid.
				"indent_row_reference": stock_indent,
			}
		)
	return rows


@frappe.whitelist()
def get_available_qty(item, warehouse):
	# Same balance validate_sufficient_stock checks at submit time - shown
	# here up front so a shortfall is visible while filling the row in,
	# not just as a throw after the fact.
	frappe.has_permission("Stock Transfer", "read", throw=True)
	if not (item and warehouse):
		return 0
	from metta.stock.doctype.stock_balance.stock_balance import get_or_create_stock_balance

	return flt(get_or_create_stock_balance(item, warehouse).actual_qty)
