# Copyright (c) 2026, tfss and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from metta.purchase_order.doctype.purchase_order.purchase_order import refresh_receiving_status
from metta.purchase_order.doctype.purchase_return.purchase_return import update_status_on_replacement_receipt


class PurchaseReceipt(Document):
	def validate(self):
		self.validate_receiving_warehouse()
		for row in self.items:
			# Qty Received is never typed by hand - it's always Packing
			# (tablets per strip) x No of Unit (strips received), same as
			# Purchase Order's own Qty Ordered, so both sides stay in matching
			# units and "how much is still pending" tracking stays correct.
			row.qty_received = flt(row.packing) * flt(row.no_of_unit)
			# conversion_factor isn't used for Stock Qty anymore (Qty Received
			# is already the real total) - kept in sync with Packing purely so
			# Purchase Return's existing lookup still gets a sensible number.
			row.conversion_factor = flt(row.packing) or 1
			# Shown while still a draft too (submit sets the same value), so
			# the row doesn't read "Stock Qty 0" before it's submitted.
			row.stock_qty = row.qty_received
			# An inspection submitted earlier for this item + batch, in case
			# the row was added or changed after it.
			if not row.quality_inspection and not self.is_new() and row.item and row.batch_no:
				match = find_matching_quality_inspection(self.name, row.item, row.batch_no)
				if match:
					row.quality_inspection = match.name

	def validate_receiving_warehouse(self):
		# A supplier delivery always lands at Central Store first - sub-stores
		# only ever get stock afterward, via a Stock Transfer out of it. The
		# client hides the sub-stores from the picker, but that's only a
		# convenience this check can't be bypassed by an API call or import.
		if not self.receiving_warehouse:
			return
		warehouse_type = frappe.db.get_value("Warehouse", self.receiving_warehouse, "warehouse_type")
		if warehouse_type != "Central Store":
			frappe.throw(
				_(
					"Receiving Warehouse must be Central Store - supplier deliveries can't be received directly into a sub-store."
				),
				title=_("Invalid Receiving Warehouse"),
			)

	def on_submit(self):
		# Stock is deliberately NOT added here anymore - a Purchase Receipt only
		# records what physically arrived (qty, batch, expiry). Stock is only
		# added once the matching Purchase Bill is approved by a second person,
		# so a mistake in what gets billed can be caught before it becomes real,
		# usable inventory. See Purchase Bill.approve_bill().
		for row in self.items:
			self.get_or_create_batch(row)
			# Qty Received is already the true total (Packing x No of Unit),
			# so Stock Qty is just that - no separate conversion step needed.
			row.stock_qty = flt(row.qty_received)
			row.db_set("stock_qty", row.stock_qty, update_modified=False)

			self.update_purchase_order_qty_received(row)
		if self.purchase_order:
			refresh_receiving_status(self.purchase_order)
		if self.replacement_for:
			update_status_on_replacement_receipt(self.replacement_for, received=True)

	def on_cancel(self):
		# No stock ledger entries to reverse here - see on_submit().
		for row in self.items:
			self.update_purchase_order_qty_received(row, reverse=True)
		if self.purchase_order:
			refresh_receiving_status(self.purchase_order)
		if self.replacement_for:
			update_status_on_replacement_receipt(self.replacement_for, received=False)

	def get_or_create_batch(self, row):
		# Purchase Receipt is where a Batch first has a reason to exist - if
		# it wasn't already created by hand (e.g. from Quality Inspection),
		# create it now rather than blocking receipt of real, physical stock.
		# Supplier and Source Purchase Receipt trace the batch back to this
		# specific delivery, so they must be set here - Batch has no other
		# way to learn them.
		batch_name = f"{row.item}-{row.batch_no}"
		if not frappe.db.exists("Batch", batch_name):
			frappe.get_doc(
				{
					"doctype": "Batch",
					"batch_no": row.batch_no,
					"item": row.item,
					"manufacturing_date": row.manufacturing_date,
					"expiry_date": row.expiry_date,
					"supplier": self.supplier,
					"purchase_receipt": self.name,
				}
			).insert(ignore_permissions=True)
		return batch_name

	def update_purchase_order_qty_received(self, row, reverse=False):
		if not self.purchase_order:
			return
		po_item = frappe.db.get_value(
			"Purchase Order Item", {"parent": self.purchase_order, "item": row.item}, ["name", "qty_received"]
		)
		if not po_item:
			return
		po_item_name, current_qty_received = po_item
		delta = -flt(row.qty_received) if reverse else flt(row.qty_received)
		frappe.db.set_value(
			"Purchase Order Item", po_item_name, "qty_received", flt(current_qty_received) + delta
		)


@frappe.whitelist()
def get_pending_items(purchase_order):
	# Only what's still outstanding is worth pulling in - if part of the order
	# was already received on an earlier Purchase Receipt, that portion must
	# not be offered again here.
	frappe.has_permission("Purchase Receipt", "read", throw=True)
	po = frappe.get_doc("Purchase Order", purchase_order)
	rows = []
	for po_row in po.items:
		pending_qty = flt(po_row.qty_ordered) - flt(po_row.qty_received)
		if pending_qty <= 0:
			continue
		# Same Packing (physical pack size) as what was ordered is the sane
		# default - No of Unit is then derived so Packing x No of Unit lands
		# back on exactly what's still outstanding, letting staff just confirm
		# rather than re-figure the split from scratch. If an earlier partial
		# receipt used a different Packing than the order (supplier delivered
		# a different pack size), pending_qty may not split evenly into whole
		# strips of the order's own Packing - Packing/No of Unit are Int
		# fields, so falling back to individual units (Packing=1) here keeps
		# the pending amount exact instead of a fractional strip count
		# silently truncating away real stock on save.
		packing = flt(po_row.packing) or 1
		pack_type = po_row.pack_type
		if pending_qty % packing != 0:
			packing = 1
			# Counted in single units now, so the order's Strip/Box no longer
			# fits - the pack is the item's own unit (Tablet), when that is a
			# Unit of Measure record the Link can point to.
			uom = po_row.unit_of_measure
			pack_type = uom if uom and frappe.db.exists("Unit of Measure", uom) else None
		rows.append(
			{
				"item": po_row.item,
				"item_name": frappe.db.get_value("Item", po_row.item, "item_name") or "",
				"unit_of_measure": po_row.unit_of_measure,
				"qty_ordered": po_row.qty_ordered,
				"pack_type": pack_type,
				"packing": packing,
				"no_of_unit": pending_qty / packing,
				"qty_received": pending_qty,
			}
		)
	return rows


@frappe.whitelist()
def get_qty_ordered(purchase_order: str | None, item: str | None):
	# Qty Ordered is only meaningful in relation to a specific Purchase Order
	# Item row, so it can't be a plain fetch_from - needed when someone picks
	# an Item by hand instead of using Get Items From Purchase Order.
	frappe.has_permission("Purchase Receipt", "read", throw=True)
	if not (purchase_order and item):
		return 0
	return (
		frappe.db.get_value("Purchase Order Item", {"parent": purchase_order, "item": item}, "qty_ordered")
		or 0
	)


@frappe.whitelist()
def get_latest_batch_for_item(item):
	# Convenience only - a genuinely new delivery still needs its own batch_no
	# typed in by hand to match the physical packaging. This just saves
	# re-typing when the Item picked already has a Batch on record (e.g.
	# receiving more of an existing batch).
	# Gated on Item (not Purchase Receipt) since Stock Transfer and Sales
	# Return also call this same helper - restricting it to Purchase Receipt
	# would wrongly block a user who only has access to those doctypes.
	frappe.has_permission("Item", "read", throw=True)
	if not item:
		return None
	batches = frappe.get_all(
		"Batch",
		filters={"item": item, "disabled": 0},
		fields=["name", "batch_no", "expiry_date"],
		order_by="creation desc",
		limit=1,
	)
	return batches[0] if batches else None


@frappe.whitelist()
def find_matching_quality_inspection(purchase_receipt, item, batch_no):
	# A Quality Inspection is now keyed to the specific Purchase Receipt it
	# inspected (not just the Purchase Order, which can have several receipts
	# against it) - so the match has to join into its child table filtering by
	# this exact receipt, item and batch.
	frappe.has_permission("Purchase Receipt", "read", throw=True)
	if not (purchase_receipt and item and batch_no):
		return None
	rows = frappe.db.sql(
		"""
		SELECT qi.name, qii.result
		FROM `tabQuality Inspection Item` qii
		INNER JOIN `tabQuality Inspection` qi ON qi.name = qii.parent
		WHERE qi.purchase_receipt = %s
		  AND qi.docstatus = 1
		  AND qii.item = %s
		  AND qii.batch_no = %s
		LIMIT 1
		""",
		(purchase_receipt, item, batch_no),
		as_dict=True,
	)
	return rows[0] if rows else None
