// Copyright (c) 2026, tfss and contributors
// For license information, please see license.txt

frappe.ui.form.on("Billing", {
	setup(frm) {
		// Pharmacy Items and Service Items are two separate tables now - each
		// one's own picker only ever offers the item types that actually
		// belong there, so staff can't put a medicine in the service table
		// or a charge in the pharmacy table by mistake.
		// Custom query so typing a Chemical Term/Composition name (e.g.
		// "para") surfaces a matching item even when the brand name itself
		// doesn't contain it - staff often know the salt name, not the brand.
		// Only offers items that actually have stock on hand in the Pharmacy
		// warehouse right now, not just ones tagged Medicine/Consumable -
		// nothing to dispense if there's really none left.
		frm.set_query("item", "pharmacy_items", () => ({
			query: "metta.sales.doctype.billing.billing.pharmacy_item_query",
		}));
		frm.set_query("item", "service_items", () => ({
			query: "metta.master.doctype.item.item.item_query",
			filters: { item_type: "Service" },
		}));
		// Never let a row's batch belong to a different item - the field was
		// completely unrestricted before, which is how a mismatched batch
		// could accidentally get typed in. Also excludes disabled/expired
		// batches - staff picking a batch by hand must be held to the same
		// "never dispense an expired batch" rule FEFO auto-pick already
		// follows, or this dropdown would be a way around it.
		frm.set_query("batch_no", "pharmacy_items", (doc, cdt, cdn) => {
			const row = locals[cdt][cdn];
			return {
				filters: {
					item: row.item,
					disabled: 0,
					expiry_date: [">=", frappe.datetime.get_today()],
				},
			};
		});
		// Custom queries so the dropdown shows the patient's name as a small
		// line under each ID - needed since Patient Visit's title (patient
		// name) would otherwise be the only thing shown while searching,
		// making same-named patients indistinguishable.
		frm.set_query("op_id", () => ({
			query: "metta.sales.doctype.billing.billing.op_id_query",
		}));
		frm.set_query("ip_id", () => ({
			query: "metta.sales.doctype.billing.billing.ip_id_query",
		}));
		// Once something's picked though, Patient Visit's doctype-wide "show
		// title instead of ID" setting would replace the input's own display
		// with the patient's name - overridden just for these two fields, to
		// keep is_title_link() itself (and so the dropdown's ID line above)
		// untouched, and only skip the title lookup for what ends up shown.
		frm.fields_dict.op_id.set_link_title = function (value) {
			this.translate_and_set_input_value(value, value);
		};
		frm.fields_dict.ip_id.set_link_title = function (value) {
			this.translate_and_set_input_value(value, value);
		};
		// A submitted/read-only doc renders this same field through a
		// completely different path (set_disp_area, not set_link_title) -
		// forcing options.label keeps the click-through link but shows the
		// ID as its text instead of the title formatter's usual pick.
		const show_id_not_title = function (value) {
			value = this.value || value;
			const doc = this.doc || (this.frm && this.frm.doc);
			const display_value = frappe.format(
				value,
				this.df,
				{ no_icon: true, inline: true, label: value },
				doc
			);
			if (this.disp_area) $(this.disp_area).html(display_value);
		};
		frm.fields_dict.op_id.set_disp_area = show_id_not_title;
		frm.fields_dict.ip_id.set_disp_area = show_id_not_title;
	},
	refresh(frm) {
		if (!frm.is_new()) {
			frm.add_custom_button(__("Print"), () =>
				metta.print_preview.show(frm, "Billing Receipt", { title: __("Patient Bill") })
			);
		}

		// An existing bill saved before OP ID / IP ID existed only has
		// `patient` on it - infer which box that belongs in so it doesn't
		// show up blank on reopening.
		if (frm.doc.patient && !frm.doc.op_id && !frm.doc.ip_id) {
			if (frm.doc.registration_category === "IP") {
				frm.set_value("ip_id", frm.doc.patient);
				frappe.db.get_value(
					"Patient Visit",
					frm.doc.patient,
					"converted_from_registration",
					(r) => {
						if (r && r.converted_from_registration)
							frm.set_value("op_id", r.converted_from_registration);
					}
				);
			} else {
				frm.set_value("op_id", frm.doc.patient);
			}
		}

		// Only a draft bill's totals are still live - a submitted one is
		// locked in and can never be re-saved anyway (Frappe blocks editing
		// after submit), so recomputing it here would just recheck it
		// against whatever the Category Price Adjustment master says *today*.
		// If that category's rate was edited any time after this particular
		// bill was submitted, the recompute comes out different from what's
		// actually stored, and the form wrongly shows "Not Saved" the moment
		// it's opened even though nothing was touched.
		if (frm.doc.docstatus === 0) {
			// billing_category can already be set when the form first loads (an
			// existing bill, or one prefilled by the Pharmacy Dashboard's Dispense
			// action) without the field's own change handler ever having fired to
			// populate frm._category_adjustment - fetch it now so the charity
			// preview isn't stuck showing zero until the user re-touches the field.
			if (frm.doc.billing_category && !frm._category_adjustment) {
				frappe.call({
					method: "metta.sales.doctype.billing.billing.get_category_adjustment",
					args: { billing_category: frm.doc.billing_category },
					callback(r) {
						frm._category_adjustment = r.message || null;
						calculate_totals(frm);
					},
				});
			} else {
				calculate_totals(frm);
			}
		}

		// Same reasoning as billing_category above - an existing bill loads
		// with `patient` already set but this form's own patient(frm) handler
		// never fired, so the advance balance (and its button) would otherwise
		// stay missing until the user re-picks the patient by hand.
		if (frm.doc.patient && !frm._advance_balance) {
			frappe.call({
				method: "metta.sales.doctype.patient_advance.patient_advance.get_advance_balance",
				args: {
					patient_visit: frm.doc.patient,
					exclude_billing: advance_exclude_billing(frm),
				},
				callback(r) {
					frm._advance_balance = r.message || null;
					add_advance_button(frm);
					set_advance_balance_fields(frm);
					// The first calculate_totals() above ran before this balance
					// arrived, so auto-apply couldn't fill Advance Adjusted yet.
					if (frm.doc.docstatus === 0) calculate_totals(frm);
				},
			});
		} else {
			add_advance_button(frm);
			set_advance_balance_fields(frm);
		}

		// Only IP admissions have a running stay of Billing entries worth
		// consolidating into one final bill - an OP visit is always just this
		// one bill on its own. Even then, the button only appears once the
		// admission itself has actually been marked Discharged - Discharge
		// Bill comes first in this workflow, before the Discharge Summary,
		// not after it.
		if (!frm.is_new() && frm.doc.registration_category === "IP") {
			frappe.call({
				method: "metta.sales.doctype.billing.billing.is_ip_discharged",
				args: { patient_visit: frm.doc.patient },
				callback(r) {
					if (r.message) add_discharge_bill_button(frm);
				},
			});
		}

		// Quick-add widgets - only meaningful while the bill is still a draft
		// (their own depends_on already hides them once submitted; this just
		// skips wiring up event handlers on a widget nobody can see).
		if (frm.doc.docstatus === 0) {
			render_item_search(frm, {
				field: "pharmacy_item_search_area",
				table: "pharmacy_items",
				css_prefix: "billing-pharmacy",
				qty_label: __("Qty"),
				show_avail_qty: true,
			});
			render_item_search(frm, {
				field: "service_item_search_area",
				table: "service_items",
				css_prefix: "billing-service",
				qty_label: __("Qty"),
				show_avail_qty: false,
			});
		}
	},
	// Typing the OP ID auto-fills the IP ID the moment that OP visit has
	// actually been admitted - staff don't need to already know the IP
	// number to look it up. `patient` (hidden) is what actually drives
	// everything else, and is set here to whichever one currently applies -
	// the IP admission once it exists, otherwise the OP visit itself.
	op_id(frm) {
		if (!frm.doc.op_id) {
			if (!frm.doc.ip_id) frm.set_value("patient", "");
			return;
		}
		frappe.call({
			method: "metta.sales.doctype.billing.billing.get_ip_id_for_op",
			args: { op_id: frm.doc.op_id },
			callback(r) {
				if (r.message) {
					frm.set_value("ip_id", r.message);
					frm.set_value("patient", r.message);
				} else {
					frm.set_value("patient", frm.doc.op_id);
				}
			},
		});
	},
	// The common case for IP billing - typing the IP number directly still
	// surfaces the OP visit it came from, for reference.
	ip_id(frm) {
		if (!frm.doc.ip_id) {
			frm.set_value("patient", frm.doc.op_id || "");
			return;
		}
		frm.set_value("patient", frm.doc.ip_id);
		frappe.call({
			method: "metta.sales.doctype.billing.billing.get_op_id_for_ip",
			args: { ip_id: frm.doc.ip_id },
			callback(r) {
				if (r.message) frm.set_value("op_id", r.message);
			},
		});
	},
	// Patient Visit doesn't carry the patient's actual name itself -
	// only a link (uhin_id) to the demographics record that does, so this
	// can't be a plain fetch_from.
	patient(frm) {
		frm.clear_custom_buttons();
		frm._advance_balance = null;
		// A hand-typed Advance Adjusted was for the previous patient's
		// advance - the new patient starts back on the automatic amount.
		frm.doc.advance_adjusted_is_manual = 0;
		if (!frm.doc.patient) {
			frm.set_value("customer_name", "");
			set_advance_balance_fields(frm);
			calculate_totals(frm);
			return;
		}
		frappe.call({
			method: "metta.sales.doctype.billing.billing.get_patient_name",
			args: { patient: frm.doc.patient },
			callback(r) {
				frm.set_value("customer_name", r.message || "");
			},
		});
		offer_pending_consultations(frm);
		add_admission_charge_if_due(frm);
		suggest_registration_charity(frm);
		frappe.call({
			method: "metta.sales.doctype.patient_advance.patient_advance.get_advance_balance",
			args: {
				patient_visit: frm.doc.patient,
				exclude_billing: advance_exclude_billing(frm),
			},
			callback(r) {
				frm._advance_balance = r.message || null;
				add_advance_button(frm);
				set_advance_balance_fields(frm);
				calculate_totals(frm);
			},
		});
	},
	charity_scope(frm) {
		calculate_totals(frm);
	},
	charity_percent(frm) {
		calculate_totals(frm);
	},
	charity_amount(frm) {
		// calculate_totals() itself writes this field on every recompute (to
		// keep the preview live) - without this guard, that write would loop
		// straight back here and get misread as the user just having typed a
		// manual override, freezing Charity Amount instead of letting it keep
		// tracking Charity % as the bill's items change.
		if (frm._computing_totals) return;
		frm.doc.charity_amount_is_manual = flt(frm.doc.charity_amount) ? 1 : 0;
		calculate_totals(frm);
	},
	payment_mode(frm) {
		calculate_totals(frm);
	},
	advance_adjusted(frm) {
		// Only fires on a real user edit - auto_apply_advance() writes the
		// field directly, without triggering this. A typed figure means staff
		// chose it on purpose (e.g. the relative pays this bill another way),
		// so auto-apply must stop overriding it from here on.
		frm.doc.advance_adjusted_is_manual = 1;
		calculate_totals(frm);
	},
	// billing_category is itself a fetch_from off "patient" - its change event
	// still fires normally (this is a plain top-level field, not a grid row),
	// so this catches it either way: picked by hand, or arriving via the
	// patient fetch.
	billing_category(frm) {
		// A newly picked category always starts back at its own percent -
		// any earlier manual override was for the previous category's
		// figures and no longer applies here.
		frm.doc.charity_amount_is_manual = 0;
		if (!frm.doc.billing_category) {
			frm._category_adjustment = null;
			calculate_totals(frm);
			return;
		}
		frappe.call({
			method: "metta.sales.doctype.billing.billing.get_category_adjustment",
			args: { billing_category: frm.doc.billing_category },
			callback(r) {
				frm._category_adjustment = r.message || null;
				// Any patient who belongs to a company at all (Corporate
				// Customer set - regardless of whether that company's own
				// category happens to charge extra, like Woodstock, or not,
				// like most others) normally goes on their employer's credit
				// account - suggested here so Billing Staff don't have to
				// remember to pick it by hand, but still just a starting
				// point: a patient who says "bill me directly, I'll claim it
				// myself later" just has Payment Mode changed back to
				// Cash/UPI/Card, same as any other field this app auto-suggests.
				// corporate_customer's own fetch_from (patient.corporate_customer)
				// resolves in the same batch as billing_category's, both off
				// the same patient link, so it's already on frm.doc here.
				if (frm.doc.corporate_customer && !frm.doc.payment_mode) {
					frm.set_value("payment_mode", "Credit - Corporate");
				}
				calculate_totals(frm);
			},
		});
	},
	warehouse(frm) {
		// Items typed in before Warehouse was picked couldn't be batch-
		// allocated yet (no warehouse to check stock in) - resolve them now.
		// Only Pharmacy Items are ever batch-tracked - Service Items never
		// carry a batch_no at all.
		(frm.doc.pharmacy_items || []).forEach((row) => {
			if (row.item && row.qty && !row.batch_no) {
				maybe_allocate_batches(frm, row.doctype, row.name);
			}
		});
	},
});

frappe.ui.form.on("Sales Bill Item", {
	// fetch_from only pre-fills the collapsed grid row's display, not the
	// stored value - same issue already hit on Purchase Order/Purchase
	// Receipt, so UOM, Rate and GST % are fetched explicitly here instead.
	item(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		frappe.model.set_value(cdt, cdn, "batch_no", "");
		if (!row.item) {
			frappe.model.set_value(cdt, cdn, "uom", "");
			frappe.model.set_value(cdt, cdn, "item_name", "");
			return;
		}
		frappe.db.get_value(
			"Item",
			row.item,
			[
				"unit_of_measure",
				"standard_selling_rate",
				"gst_percent",
				"item_name",
				"item_type",
				"has_batch",
			],
			(r) => {
				frappe.model.set_value(cdt, cdn, "uom", r.unit_of_measure || "");
				frappe.model.set_value(cdt, cdn, "gst_percent", flt(r.gst_percent));
				frappe.model.set_value(cdt, cdn, "item_name", r.item_name || "");
				frappe.model.set_value(cdt, cdn, "item_type", r.item_type || "");
				if (r.has_batch) {
					// Batch-specific pricing - rate is resolved once Qty is
					// also known and a batch (or split of batches) can be
					// worked out, not a fixed per-item number. Awaited so
					// maybe_allocate_batches' own "already resolved" guard
					// definitely sees batch_no cleared, not a stale value.
					frappe.model.set_value(cdt, cdn, "rate", 0).then(() => {
						maybe_allocate_batches(frm, cdt, cdn);
					});
				} else {
					// Services/Assets aren't batch-tracked - unchanged.
					frappe.model.set_value(cdt, cdn, "rate", flt(r.standard_selling_rate));
				}
			}
		);
	},
	qty(frm, cdt, cdn) {
		calculate_amount(frm, cdt, cdn);
		maybe_allocate_batches(frm, cdt, cdn);
	},
	rate(frm, cdt, cdn) {
		calculate_amount(frm, cdt, cdn);
	},
	batch_no(frm, cdt, cdn) {
		// Covers a manual override - staff clearing an auto-picked batch and
		// choosing a different one themselves.
		const row = locals[cdt][cdn];
		if (!row.batch_no) return;
		frappe.db.get_value("Batch", row.batch_no, "selling_rate", (r) => {
			frappe.model.set_value(cdt, cdn, "rate", flt(r.selling_rate));
		});
	},
	gst_percent(frm) {
		calculate_totals(frm);
	},
	pharmacy_items_add(frm) {
		calculate_totals(frm);
	},
	pharmacy_items_remove(frm) {
		calculate_totals(frm);
	},
	service_items_add(frm) {
		calculate_totals(frm);
	},
	service_items_remove(frm) {
		calculate_totals(frm);
	},
});

function maybe_allocate_batches(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	if (!row.item || !row.qty || flt(row.qty) <= 0) return;
	if (row.batch_no) return; // already resolved - a later Qty edit is a deliberate manual change, not a re-split

	// Warehouse is only auto-set server-side on Save (set_pharmacy_warehouse()) -
	// on a brand-new unsaved bill frm.doc.warehouse is still blank, so the
	// same "one active Pharmacy warehouse" lookup is done here too, rather
	// than silently skipping allocation until after the first Save.
	const warehouse_ready = frm.doc.warehouse
		? Promise.resolve(frm.doc.warehouse)
		: frappe.db
				.get_list("Warehouse", {
					filters: { warehouse_type: "Pharmacy", is_active: 1 },
					fields: ["name"],
					limit: 1,
				})
				.then((rows) => (rows && rows[0] ? rows[0].name : null));

	warehouse_ready.then((warehouse) => {
		if (!warehouse) return; // no active Pharmacy warehouse set up - nothing to allocate against yet
		allocate_batches_for_row(frm, cdt, cdn, warehouse);
	});
}

function allocate_batches_for_row(frm, cdt, cdn, warehouse) {
	const row = locals[cdt][cdn];
	if (row.batch_no) return; // resolved by the time the warehouse lookup came back

	frappe.call({
		method: "metta.stock.doctype.stock_ledger_entry.stock_ledger_entry.allocate_batches_for_qty",
		args: { item: row.item, warehouse, qty_needed: row.qty },
		callback(r) {
			const allocations = r.message || [];
			if (!allocations.length) return;

			// First allocation lands on this same row.
			const first = allocations[0];
			frappe.model.set_value(cdt, cdn, "batch_no", first.batch);
			frappe.model.set_value(cdt, cdn, "qty", first.qty);
			frappe.model.set_value(cdt, cdn, "rate", first.rate);

			// Anything left over becomes its own row(s) for the same item -
			// staff never has to work this split out themselves.
			if (allocations.length > 1) {
				const current_row = locals[cdt][cdn];
				allocations.slice(1).forEach((alloc) => {
					const new_row = frm.add_child(current_row.parentfield, {
						item: current_row.item,
						item_name: current_row.item_name,
						item_type: current_row.item_type,
						uom: current_row.uom,
						gst_percent: current_row.gst_percent,
						batch_no: alloc.batch,
						qty: alloc.qty,
						rate: alloc.rate,
					});
					calculate_amount(frm, new_row.doctype, new_row.name);
				});
				frm.refresh_field(current_row.parentfield);
				const summary = allocations
					.map((a) => `${a.qty} @ ${format_currency(a.rate)} (${a.batch})`)
					.join(", ");
				frappe.show_alert({
					message: __("{0} split across {1} batches - {2}", [
						current_row.item,
						allocations.length,
						summary,
					]),
					indicator: "blue",
				});
			}
			calculate_amount(frm, cdt, cdn);
		},
	});
}

function calculate_amount(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	const amount = flt(row.qty) * flt(row.rate);
	frappe.model.set_value(cdt, cdn, "amount", amount);
	calculate_totals(frm);
}

// A Corporate category like Woodstock's own +10% is the hospital charging
// MORE, not a concession - finance doesn't want it called "Charity"
// anywhere they see it, "TDS" is their own term for this specific markup.
// The stored value stays "Increase" everywhere in code/reports (renaming
// that would mean touching every exact-match check across the app) - only
// what a human actually reads switches to "TDS".
function update_charity_field_labels(frm, adjustment_type) {
	const is_increase = adjustment_type === "Increase";
	frm.set_df_property(
		"charity_amount",
		"label",
		is_increase ? __("TDS Amount") : __("Charity Amount")
	);
	frm.set_df_property("charity_percent", "label", is_increase ? __("TDS %") : __("Charity %"));
	frm.set_df_property(
		"charity_scope",
		"label",
		is_increase ? __("Apply TDS To") : __("Apply Charity To")
	);
	frm.refresh_field("charity_amount");
	frm.refresh_field("charity_percent");
	frm.refresh_field("charity_scope");
}

function calculate_totals(frm) {
	// Mirrors the server's validate() exactly: an Inactive category (or one
	// with no adjustment_type) contributes nothing, and "Increase" flips the
	// sign so it grows the bill instead of shrinking it.
	const adjustment = frm._category_adjustment;
	const adjustment_type =
		adjustment && adjustment.charity_status === "Active" ? adjustment.adjustment_type : null;
	update_charity_field_labels(frm, adjustment_type);
	// Charity % is never forced to 0 here just because the current Billing
	// Category has no active Charity/Increase rate - staff can always
	// hand-type a Charity % on any bill, same freedom Charity Amount already
	// has. adjustment_type only decides the sign below.
	const raw_percent = flt(frm.doc.charity_percent);

	let pharmacy_total = 0;
	let service_total = 0;

	// Rounded to currency precision at every step, same as the server -
	// otherwise an unrounded float preview here can flash a value that
	// differs from what actually gets saved at the 15th decimal place.
	[...(frm.doc.pharmacy_items || []), ...(frm.doc.service_items || [])].forEach((row) => {
		const amount = flt(row.amount);
		// GST is calculated on the real, full Amount - Charity never touches
		// this, only the bill-level Payable Amount further below.
		const gst_amount = flt((amount * flt(row.gst_percent)) / 100, 2);
		const row_net_amount = flt(amount + gst_amount, 2);
		frappe.model.set_value(row.doctype, row.name, "gst_amount", gst_amount);
		// CGST/SGST split for the printed invoice - same GST always applied
		// symmetrically both ways, matching the hospital's own real bill format.
		frappe.model.set_value(row.doctype, row.name, "cgst_rate", flt(row.gst_percent) / 2);
		frappe.model.set_value(row.doctype, row.name, "cgst_amount", flt(gst_amount / 2, 2));
		frappe.model.set_value(row.doctype, row.name, "sgst_rate", flt(row.gst_percent) / 2);
		frappe.model.set_value(row.doctype, row.name, "sgst_amount", flt(gst_amount / 2, 2));
		frappe.model.set_value(row.doctype, row.name, "net_amount", row_net_amount);
		// Pharmacy/Service totals include GST - the real amount each side
		// actually comes to, not just its pre-tax selling price. GST itself
		// is only ever shown per-row above - there's no separate Subtotal/
		// GST Amount at the bill level.
		if (row.parentfield === "service_items") {
			service_total += row_net_amount;
		} else {
			pharmacy_total += row_net_amount;
		}
	});
	pharmacy_total = flt(pharmacy_total, 2);
	service_total = flt(service_total, 2);

	// Net Amount = Total Pharmacy + Total Service (both GST-inclusive) - the
	// real, full amount owed before Charity is applied.
	const net_amount = flt(pharmacy_total + service_total, 2);

	// Apply Charity To decides which total Charity %/Amount actually works
	// against - Pharmacy only, Service only, or both combined (Net Amount,
	// the default).
	let charity_base = net_amount;
	if (frm.doc.charity_scope === "Pharmacy") {
		charity_base = pharmacy_total;
	} else if (frm.doc.charity_scope === "Service") {
		charity_base = service_total;
	}

	// Staff can hand-type a specific Charity Amount for this particular bill -
	// it wins over the percentage-based one, same as the server's own
	// validate(). Gated on charity_amount_is_manual (set by the charity_amount
	// change handler above, only for a real user edit) rather than just
	// checking non-zero - this function itself writes Charity Amount below on
	// every call, so a plain non-zero check would misread its own last output
	// as a manual entry and freeze it instead of letting it keep tracking
	// Charity % as items are added/edited.
	const manual_charity_amount = frm.doc.charity_amount_is_manual
		? flt(frm.doc.charity_amount)
		: 0;
	let charity_amount;
	if (manual_charity_amount) {
		// Capped at whichever total this Charity is scoped to, so it can
		// never net that section (or the whole bill) negative.
		charity_amount = Math.min(manual_charity_amount, charity_base);
		const derived_percent = charity_base ? flt((charity_amount / charity_base) * 100, 2) : 0;
		if (derived_percent !== flt(frm.doc.charity_percent)) {
			frm.set_value("charity_percent", derived_percent);
		}
	} else {
		// Charity is applied only once, right here, against whichever total
		// it's scoped to - it reduces what the patient actually pays, never
		// the real selling price or the real GST owed above. Always a plain
		// non-negative magnitude - "Charity" vs "Increase" is only decided
		// below, at Payable Amount, never baked into this figure itself.
		charity_amount = flt((charity_base * raw_percent) / 100, 2);
	}
	const payable_amount =
		adjustment_type === "Increase"
			? flt(net_amount + charity_amount, 2)
			: flt(net_amount - charity_amount, 2);
	frm.set_value("total_pharmacy_amount", pharmacy_total);
	frm.set_value("total_service_amount", service_total);
	frm.set_value("net_amount", net_amount);
	// This same function is what the charity_amount change handler calls
	// right back into - without this guard, writing the field here would
	// loop back and get misread as the user just having typed a manual
	// override.
	frm._computing_totals = true;
	frm.set_value("charity_amount", charity_amount).then(() => {
		frm._computing_totals = false;
	});
	frm.set_value("payable_amount", payable_amount);

	// Mirrors validate_advance_adjustment() on the server - just a preview,
	// the save is what actually enforces the balance cap.
	auto_apply_advance(frm);
	const previous_amount_due = flt(frm.doc.amount_due);
	// Rounded the same as the server - an unrounded float (e.g. 50.0499999)
	// never matches the stored 50.05, which would mark the form "Not Saved"
	// every time it's reopened.
	const new_amount_due = flt(flt(frm.doc.payable_amount) - flt(frm.doc.advance_adjusted), 2);
	frm.set_value("amount_due", new_amount_due);

	// Advance Available has to keep tracking what's actually still left once
	// THIS bill's own Advance Adjusted is accounted for too - otherwise it
	// keeps showing the account's full balance even after some of it has
	// just been earmarked for this very bill, and staff can't tell what's
	// really left to offer the next one.
	if (frm.doc.registration_category === "IP") {
		set_display_value(frm, "advance_available", advance_available_for_bill(frm));
	}

	// Defaults to fully collected - staff reduce this by hand only for a
	// genuine partial payment, as the LAST step before submitting. Only reset
	// it when Amount Due itself actually changed (a real edit - items,
	// charity, advance) - calculate_totals() also runs on every refresh()
	// (e.g. right after Save, when the form re-renders), and resetting
	// unconditionally there would silently wipe out a partial payment the
	// moment the page redraws, even though nothing was actually edited.
	if (new_amount_due !== previous_amount_due) {
		frm.set_value("amount_collected", new_amount_due);
	}
}

function add_discharge_bill_button(frm) {
	// A real, saved, printable Discharge Bill document now - not just a
	// preview dialog - so there's an actual permanent record of exactly
	// what was billed and handed to the patient at discharge. Opens the
	// existing one for this admission if it's already been made, otherwise
	// starts a new one pre-filled with this same IP ID.
	frm.add_custom_button(__("Discharge Bill"), () => {
		frappe.db.get_value(
			"Discharge Bill",
			{ ip_id: frm.doc.patient, docstatus: ["!=", 2] },
			"name",
			(r) => {
				if (r && r.name) {
					frappe.set_route("Form", "Discharge Bill", r.name);
				} else {
					frappe.new_doc("Discharge Bill", { ip_id: frm.doc.patient });
				}
			}
		);
	});
}

// Same rule as the server's auto_apply_advance(): an IP bill uses the
// patient's advance automatically, up to the Payable Amount, unless staff
// typed their own figure. Written directly (not frm.set_value) so it doesn't
// fire the advance_adjusted handler, which would misread it as a user edit.
function auto_apply_advance(frm) {
	if (frm.doc.docstatus !== 0 || frm.doc.advance_adjusted_is_manual) return;
	const has_advance = frm.doc.registration_category === "IP" && frm.doc.patient;
	// Balance not fetched yet - leave the current figure until it arrives.
	if (has_advance && !frm._advance_balance) return;
	const available = has_advance ? flt(frm._advance_balance.balance) : 0;
	const amount = flt(Math.max(Math.min(available, flt(frm.doc.payable_amount)), 0), 2);
	if (flt(frm.doc.advance_adjusted) === amount) return;
	frm.doc.advance_adjusted = amount;
	frm.refresh_field("advance_adjusted");
}

function add_advance_button(frm) {
	// Advance is applied automatically now - this button only matters once
	// staff have typed their own Advance Adjusted and want to go back to the
	// automatic amount. The balance is re-fetched fresh on click, since
	// another bill for this patient could have been submitted (in another
	// tab, or by someone else) since this form was first opened.
	if (frm.doc.docstatus !== 0) return;
	const cached_balance = frm._advance_balance && flt(frm._advance_balance.balance);
	if (!cached_balance || cached_balance <= 0) return;
	frm.add_custom_button(__("Auto-apply Advance"), () => {
		frappe.call({
			method: "metta.sales.doctype.patient_advance.patient_advance.get_advance_balance",
			args: {
				patient_visit: frm.doc.patient,
				exclude_billing: advance_exclude_billing(frm),
			},
			callback(r) {
				frm._advance_balance = r.message || null;
				frm.doc.advance_adjusted_is_manual = 0;
				set_advance_balance_fields(frm);
				calculate_totals(frm);
			},
		});
	});
}

// A saved bill is excluded from its own advance balance lookup - otherwise
// its stored Advance Adjusted is counted by the server and subtracted again
// by advance_available_for_bill(), so the figures shift after every Save.
function advance_exclude_billing(frm) {
	return frm.is_new() ? null : frm.doc.name;
}

function advance_available_for_bill(frm) {
	const total_balance = frm._advance_balance ? flt(frm._advance_balance.balance) : 0;
	return flt(total_balance - flt(frm.doc.advance_adjusted), 2);
}

// These advance figures are read-only info, refetched on every load - set
// directly instead of via frm.set_value, which would mark the form dirty
// and show "Not Saved" right after a successful Save with nothing edited.
function set_display_value(frm, fieldname, value) {
	if (flt(frm.doc[fieldname]) === flt(value)) return;
	frm.doc[fieldname] = value;
	frm.refresh_field(fieldname);
}

function set_advance_balance_fields(frm) {
	const balance = frm._advance_balance;
	set_display_value(frm, "advance_collected", balance ? flt(balance.total_collected) : 0);
	set_display_value(frm, "advance_used", balance ? flt(balance.total_adjusted) : 0);
	set_display_value(frm, "advance_available", advance_available_for_bill(frm));
	show_advance_low_balance_indicator(frm, balance);
}

function show_advance_low_balance_indicator(frm, balance) {
	// Shown as the "Advance Available" field's own description, right under
	// it, rather than a page-level indicator - re-set on every balance
	// refetch (including outside a full form refresh, e.g. Apply Advance or
	// editing Advance Adjusted) so a top-up that clears the warning also
	// removes the text right away.
	const warning =
		balance && balance.is_low
			? `<span class="text-danger"><strong>${__(
					"Advance {0}% used — ask the patient's relative to pay more advance.",
					[Math.round(balance.percent_used)]
			  )}</strong></span>`
			: "";
	frm.set_df_property("advance_available", "description", warning);
	frm.refresh_field("advance_available");
}

function ensure_bill_type_includes(frm, kind) {
	// kind is "Pharmacy" or "Service" - widens Bill Type only as far as
	// needed to reveal that section (Pharmacy+Service both present -> Mixed),
	// never narrows a choice that already covers it.
	const bt = frm.doc.bill_type;
	if (bt === kind || bt === "Mixed") return;
	frm.set_value("bill_type", bt ? "Mixed" : kind);
}

function suggest_registration_charity(frm) {
	// A General patient can have a Charity Amount already hand-typed once,
	// right at Patient Registration - offered here as this bill's starting
	// Charity Amount so Billing Staff don't have to already know it or go
	// look the registration up themselves. Only ever a starting point -
	// never overwrites a value Billing Staff already typed into this bill.
	if (flt(frm.doc.charity_amount)) return;
	frappe.call({
		method: "metta.sales.doctype.billing.billing.get_registration_charity_amount",
		args: { patient: frm.doc.patient },
		callback(r) {
			const suggested = flt(r.message);
			if (suggested && !flt(frm.doc.charity_amount)) {
				frm.set_value("charity_amount", suggested);
			}
		},
	});
}

function add_admission_charge_if_due(frm) {
	// Mirrors the legacy system - converting a patient to IP brings a flat
	// admission charge onto the bill automatically the moment the IP visit
	// is entered here. The server checks this same patient's other bills so
	// it's never added twice for one admission.
	frappe.call({
		method: "metta.sales.doctype.billing.billing.get_admission_charge_row",
		args: { patient: frm.doc.patient },
		callback(r) {
			if (!r.message) return;
			// It's a charge, not a stock item - Service Items, not Pharmacy
			// Items. Make sure Bill Type actually reveals that section, since
			// this row is about to land in it regardless of what's picked.
			ensure_bill_type_includes(frm, "Service");
			// Reuse an existing blank row in that table if one's already
			// sitting there empty, rather than adding a second row next to it.
			const blank_row = (frm.doc.service_items || []).find((row) => !row.item);
			const row = blank_row || frm.add_child("service_items");
			Object.keys(r.message).forEach((fieldname) => {
				frappe.model.set_value(row.doctype, row.name, fieldname, r.message[fieldname]);
			});
			frm.refresh_field("service_items");
			calculate_amount(frm, row.doctype, row.name);
		},
	});
}

function offer_pending_consultations(frm) {
	// A Billing only ever covers one consultation (see the "already billed"
	// check server-side) - once its items are loaded, offering this button
	// again would just append the same rows a second time on every click.
	if (frm.doc.doctor_consultation) return;

	frappe.call({
		method: "metta.sales.doctype.billing.billing.get_unbilled_consultations_for_patient",
		args: { patient: frm.doc.patient },
		callback(r) {
			const consultations = r.message || [];
			if (!consultations.length) return;

			// One click either way - straight to loading if there's only one
			// consultation waiting, or a quick pick if there's more than one -
			// rather than making Billing go find and open it themselves.
			if (consultations.length === 1) {
				const c = consultations[0];
				frm.add_custom_button(__("Load Prescribed Items ({0})", [c.name]), () =>
					load_consultation_items(frm, c.name)
				).addClass("btn-primary");
			} else {
				// Consultation names never contain " - ", so splitting on the
				// first one to recover the name back out is safe - simpler
				// than a Link field, which would just re-show the same list
				// this button already fetched.
				const option_for = (c) =>
					`${c.name} - ${frappe.datetime.str_to_user(c.consultation_datetime)} - ${
						c.doctor
					}`;
				frm.add_custom_button(__("Load Prescribed Items..."), () => {
					const dialog = new frappe.ui.Dialog({
						title: __("Which consultation?"),
						fields: [
							{
								fieldtype: "Select",
								fieldname: "consultation",
								label: __("Consultation"),
								options: consultations.map(option_for),
							},
						],
						primary_action_label: __("Load"),
						primary_action(values) {
							dialog.hide();
							load_consultation_items(frm, values.consultation.split(" - ")[0]);
						},
					});
					dialog.show();
				}).addClass("btn-primary");
			}
		},
	});
}

function render_item_search(frm, opts) {
	// Same search-and-add pattern as Purchase Order/Stock Indent's item
	// widget - one instance of this per table (Pharmacy Items, Service
	// Items), each scoped to only search/add its own item types.
	const { field, table, css_prefix, qty_label, show_avail_qty } = opts;
	const wrapper = frm.fields_dict[field].$wrapper;
	wrapper.html(`
		<div class="${css_prefix}-item-search-widget" style="border:1px solid var(--border-color, #d1d8dd); border-radius:6px; padding:12px; margin-bottom:10px;">
			<div style="display:flex; gap:10px; align-items:flex-end; flex-wrap:wrap;">
				<div style="flex:2; min-width:220px; position:relative;">
					<label class="control-label" style="display:block; font-size:12px; margin-bottom:2px;">${__(
						"Item Name"
					)}</label>
					<input type="text" class="form-control ${css_prefix}-item-search" placeholder="${__(
		"Search item..."
	)}" autocomplete="off">
					<div class="${css_prefix}-item-results" style="display:none; position:absolute; z-index:50; background:var(--fg-color,#fff); border:1px solid var(--border-color,#d1d8dd); width:100%; max-height:260px; overflow:auto; box-shadow:0 2px 6px rgba(0,0,0,0.15);"></div>
				</div>
				<div style="width:100px;">
					<label class="control-label" style="display:block; font-size:12px; margin-bottom:2px;">${qty_label}</label>
					<input type="text" inputmode="decimal" class="form-control ${css_prefix}-item-qty" value="1">
				</div>
				<div>
					<button class="btn btn-primary btn-sm ${css_prefix}-item-add">${__("Add")}</button>
				</div>
			</div>
			<div class="${css_prefix}-item-selected text-muted" style="margin-top:6px; font-size:12px;"></div>
		</div>
	`);

	let selected = null;
	let current_rows = [];
	let highlighted = -1;
	const $search = wrapper.find(`.${css_prefix}-item-search`);
	const $results = wrapper.find(`.${css_prefix}-item-results`);
	const $qty = wrapper.find(`.${css_prefix}-item-qty`);
	const $selectedNote = wrapper.find(`.${css_prefix}-item-selected`);

	const set_highlight = (idx) => {
		highlighted = idx;
		$results
			.find(`.${css_prefix}-item-row`)
			.css("background", "")
			.each(function () {
				if ($(this).data("idx") === highlighted) {
					$(this).css("background", "var(--bg-light-gray, #f4f5f6)");
					this.scrollIntoView({ block: "nearest" });
				}
			});
	};

	const select_row = (idx) => {
		if (!current_rows[idx]) return;
		selected = current_rows[idx];
		$search.val(selected.name);
		$selectedNote.text(__("Selected: {0} ({1})", [selected.name, selected.item_code]));
		$results.hide();
		// Straight into Qty next - picking the item is done with the keyboard
		// alone (arrow keys + Enter), no mouse/touch needed at any point.
		$qty.trigger("focus").trigger("select");
	};

	const render_results = (rows) => {
		current_rows = rows || [];
		if (!current_rows.length) {
			$results
				.html(`<div class="text-muted" style="padding:8px;">${__("No matches")}</div>`)
				.show();
			return;
		}
		const avail_col = show_avail_qty ? `<th class="text-right">${__("Avail. Qty")}</th>` : "";
		const header = `
			<table class="table table-condensed" style="margin-bottom:0;">
				<thead>
					<tr>
						<th>${__("Name")}</th>
						<th class="text-right">${__("Rate (excl. GST)")}</th>
						${avail_col}
					</tr>
				</thead>
				<tbody>
					${current_rows
						.map((r, i) => {
							const avail_cell = show_avail_qty
								? `<td class="text-right" style="${
										r.avail_qty === 0 ? "color:#dc3545;" : ""
								  }">${r.avail_qty}</td>`
								: "";
							return `
						<tr class="${css_prefix}-item-row" data-idx="${i}" style="cursor:pointer;">
							<td>${frappe.utils.escape_html(r.name)}</td>
							<td class="text-right">${flt(r.rate).toFixed(2)}</td>
							${avail_cell}
						</tr>`;
						})
						.join("")}
				</tbody>
			</table>`;
		$results.html(header).show();

		$results.find(`.${css_prefix}-item-row`).on("click", function () {
			select_row($(this).data("idx"));
		});

		// First result pre-highlighted - Enter picks it immediately without
		// needing an ArrowDown first, same as most search-as-you-type boxes.
		set_highlight(0);
	};

	const do_search = frappe.utils.debounce(() => {
		const term = $search.val();
		if (!term) {
			$results.hide();
			return;
		}
		frappe.call({
			method: "metta.sales.doctype.billing.billing.search_items_for_billing",
			args: { search_term: term, table },
			callback(r) {
				render_results(r.message);
			},
		});
	}, 300);

	$search.on("input", () => {
		selected = null;
		$selectedNote.text("");
		do_search();
	});

	// Full keyboard flow: type to search, Up/Down to move through the
	// results, Enter to pick the highlighted one (or close on Escape) -
	// mouse/touch is never required to pick an item.
	$search.on("keydown", (e) => {
		if (!$results.is(":visible") || !current_rows.length) return;
		if (e.key === "ArrowDown") {
			e.preventDefault();
			set_highlight(Math.min(highlighted + 1, current_rows.length - 1));
		} else if (e.key === "ArrowUp") {
			e.preventDefault();
			set_highlight(Math.max(highlighted - 1, 0));
		} else if (e.key === "Enter") {
			e.preventDefault();
			select_row(highlighted);
		} else if (e.key === "Escape") {
			$results.hide();
		}
	});

	const try_add_item = () => {
		if (!selected) {
			frappe.msgprint(__("Please search and select an item first."));
			return;
		}
		const qty = flt($qty.val());
		if (!qty || qty <= 0) {
			frappe.msgprint(__("Please enter a Qty greater than 0."));
			return;
		}

		frappe.call({
			method: "metta.sales.doctype.billing.billing.get_billing_item_row",
			args: { item_code: selected.item_code, qty },
			callback(r) {
				const data = r.message || {};

				// Frappe auto-adds one blank starter row to the table - remove
				// it before adding the first real item, so it doesn't linger
				// as an empty row forever.
				const existing_rows = frm.doc[table] || [];
				if (existing_rows.length && existing_rows.every((row) => !row.item)) {
					frm.clear_table(table);
				}

				const new_row = frm.add_child(table, data);
				frm.refresh_field(table);
				calculate_totals(frm);

				// Medicine/Consumable pricing is batch-specific and can span
				// more than one batch - re-resolve via full allocation rather
				// than trusting the single-batch guess get_billing_item_row
				// already filled in, same logic the plain grid uses.
				if (data.item_type === "Medicine" || data.item_type === "Consumable") {
					// set_value is async - maybe_allocate_batches' own guard
					// (skip if batch_no is already set) would otherwise see
					// the stale pre-fetched value and bail out immediately.
					frappe.model
						.set_value(new_row.doctype, new_row.name, "batch_no", "")
						.then(() => {
							maybe_allocate_batches(frm, new_row.doctype, new_row.name);
						});
				}

				selected = null;
				$search.val("");
				$qty.val("1");
				$selectedNote.text("");
				$results.hide();
				// Back to Item Name, ready for the next one - the whole
				// add-a-line loop never needs the mouse.
				$search.trigger("focus");
			},
		});
	};

	wrapper.find(`.${css_prefix}-item-add`).on("click", try_add_item);
	// Enter in Qty submits the same as clicking Add - the last step of the
	// keyboard-only flow (search -> arrow keys -> Enter -> type qty -> Enter).
	$qty.on("keydown", (e) => {
		if (e.key === "Enter") {
			e.preventDefault();
			try_add_item();
		}
	});

	// Clicking elsewhere on the form closes the results dropdown.
	$(document).on(`click.${css_prefix}-item-search`, (e) => {
		if (!$(e.target).closest(`.${css_prefix}-item-search-widget`).length) {
			$results.hide();
		}
	});
}

function load_consultation_items(frm, consultation) {
	// Guards against a fast double-click on "Load Prescribed Items" - the
	// button only disappears on the next refresh, which hasn't happened yet
	// the instant a second click lands, so this check has to live here too.
	if (frm.doc.doctor_consultation) return;

	frappe.call({
		method: "metta.sales.doctype.billing.billing.get_billing_items_for_consultation",
		args: { consultation },
		callback(r) {
			if (!r.message) return;
			const data = r.message;
			frm.set_value("doctor_consultation", consultation);
			frm.set_value("prescribed_by", data.doctor);
			frm.set_value("billing_category", data.billing_category);
			// A brand-new Billing starts with one blank row in each grid the
			// grid adds on its own - loading the prescribed items should
			// replace those, not leave them sitting there as extra rows with
			// no Item on them.
			frm.doc.pharmacy_items = (frm.doc.pharmacy_items || []).filter((row) => row.item);
			frm.doc.service_items = (frm.doc.service_items || []).filter((row) => row.item);
			// A full prefill (item, rate, uom, gst, amount) rather than just
			// the item code - child-row fetch_from/change-handlers don't fire
			// for values set this way, so everything Billing needs to see is
			// filled in directly. Medicines go to Pharmacy Items, tests go to
			// Service Items.
			const fill_row = (table, i) => {
				const row = frm.add_child(table);
				row.item = i.item;
				row.item_name = i.item_name;
				row.qty = i.qty;
				row.uom = i.uom;
				row.rate = i.rate;
				row.gst_percent = i.gst_percent;
				row.amount = i.amount;
				row.batch_no = i.batch_no;
			};
			data.pharmacy_items.forEach((i) => fill_row("pharmacy_items", i));
			data.service_items.forEach((i) => fill_row("service_items", i));
			if (data.pharmacy_items.length) ensure_bill_type_includes(frm, "Pharmacy");
			if (data.service_items.length) ensure_bill_type_includes(frm, "Service");
			frm.refresh_field("pharmacy_items");
			frm.refresh_field("service_items");
			// Only "Load Prescribed Items" itself is meant to go away once used -
			// but clear_custom_buttons() removes every button, so Apply Advance
			// (added earlier by the patient(frm) handler) has to be put back
			// here, using the already-cached balance rather than refetching it.
			frm.clear_custom_buttons();
			add_advance_button(frm);
			calculate_totals(frm);
		},
	});
}
