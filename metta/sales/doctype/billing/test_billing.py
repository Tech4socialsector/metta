# Copyright (c) 2026, tfss and Contributors
# See license.txt

import frappe
from frappe.tests import IntegrationTestCase

EXTRA_TEST_RECORD_DEPENDENCIES = []
IGNORE_TEST_RECORD_DEPENDENCIES = []


def make_service_item(item_name, gst_percent=0):
	if not frappe.db.exists("Item Group", "Service"):
		frappe.get_doc({"doctype": "Item Group", "group_name": "Service"}).insert()
	return frappe.get_doc(
		{
			"doctype": "Item",
			"item_name": item_name,
			"item_group": "Service",
			"gst_percent": gst_percent,
			"is_active": 1,
		}
	).insert()


def make_category(name, adjustment_type, percent):
	return frappe.get_doc(
		{
			"doctype": "Category Price Adjustment",
			"__newname": name,
			"adjustment_type": adjustment_type,
			"charity_percent": percent,
			"charity_status": "Active",
		}
	).insert()


def make_service_bill(rows, **fields):
	"""rows: list of (item, qty, rate). Returns an unsaved Billing."""
	bill = frappe.get_doc(
		{
			"doctype": "Billing",
			"bill_type": "Service",
			"payment_mode": "Cash",
			**fields,
		}
	)
	for item, qty, rate in rows:
		bill.append(
			"service_items",
			{"item": item.name, "item_name": item.item_name, "qty": qty, "rate": rate},
		)
	return bill


class IntegrationTestBilling(IntegrationTestCase):
	def setUp(self):
		self.consultation = make_service_item("_Test Consultation")
		self.xray = make_service_item("_Test X-Ray", gst_percent=18)

	def test_totals_without_gst(self):
		bill = make_service_bill([(self.consultation, 2, 100)]).insert()

		self.assertEqual(bill.service_items[0].amount, 200)
		self.assertEqual(bill.total_service_amount, 200)
		self.assertEqual(bill.net_amount, 200)
		self.assertEqual(bill.payable_amount, 200)

	def test_gst_is_added_and_split_into_cgst_sgst(self):
		bill = make_service_bill([(self.xray, 1, 500)]).insert()
		row = bill.service_items[0]

		self.assertEqual(row.gst_amount, 90)  # 18% of 500
		self.assertEqual(row.cgst_amount, 45)
		self.assertEqual(row.sgst_amount, 45)
		self.assertEqual(row.net_amount, 590)
		self.assertEqual(bill.net_amount, 590)

	def test_charity_percent_reduces_payable(self):
		bill = make_service_bill([(self.consultation, 1, 1000)], charity_percent=10).insert()

		self.assertEqual(bill.charity_amount, 100)
		self.assertEqual(bill.payable_amount, 900)
		self.assertEqual(bill.amount_due, 900)

	def test_manual_charity_is_capped_at_bill_total(self):
		bill = make_service_bill(
			[(self.consultation, 1, 300)], charity_amount=500, charity_amount_is_manual=1
		).insert()

		self.assertEqual(bill.charity_amount, 300)
		self.assertEqual(bill.payable_amount, 0)

	def test_increase_category_adds_to_payable(self):
		make_category("_Test Corporate Increase", "Increase", 20)
		bill = make_service_bill(
			[(self.consultation, 1, 1000)],
			billing_category="_Test Corporate Increase",
			charity_percent=20,
		).insert()

		self.assertEqual(bill.adjustment_type, "Increase")
		self.assertEqual(bill.payable_amount, 1200)

	def test_amount_collected_defaults_to_amount_due(self):
		bill = make_service_bill([(self.consultation, 1, 250)]).insert()

		self.assertEqual(bill.amount_collected, 250)

	def test_amount_collected_cannot_exceed_amount_due(self):
		bill = make_service_bill([(self.consultation, 1, 250)], amount_collected=300)

		with self.assertRaisesRegex(frappe.ValidationError, "cannot exceed Amount Due"):
			bill.insert()

	def test_bill_without_items_is_rejected(self):
		bill = make_service_bill([])

		with self.assertRaisesRegex(frappe.ValidationError, "Add at least one item"):
			bill.insert()

	def test_zero_qty_is_rejected(self):
		bill = make_service_bill([(self.consultation, 0, 100)])

		with self.assertRaisesRegex(frappe.ValidationError, "Qty must be greater than 0"):
			bill.insert()

	def test_credit_corporate_needs_corporate_customer(self):
		bill = make_service_bill([(self.consultation, 1, 100)], payment_mode="Credit - Corporate")

		with self.assertRaisesRegex(frappe.ValidationError, "Corporate Customer is mandatory"):
			bill.insert()
