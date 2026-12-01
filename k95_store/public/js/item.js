frappe.ui.form.on("Item", {
	refresh(frm) {
		if (frm.doc.custom_lot_required && !frm.doc.has_batch_no) {
			frm.set_df_property(
				"has_batch_no",
				"description",
				__("Store lots need batch tracking. Lot id is LOT-…; supplier batch is a separate field on the GRN.")
			);
		}
		if (frm.doc.custom_qc_required) {
			frm.dashboard.add_comment(
				__(
					"QC required: the GRN stays a draft until an Accepted Quality Inspection allows this item to be used."
				),
				"orange",
				true
			);
		}
		if (frm.doc.custom_lot_required) {
			frm.dashboard.add_comment(
				__(
					"Lot at GRN: one receipt line = one lot. Place stock on Store Putaway (same lot can split across warehouses). MFG/expiry only if Has Expiry Date is on."
				),
				"blue",
				true
			);
		}
	},
	custom_lot_required(frm) {
		if (!frm.doc.custom_lot_required) {
			_sync_date_flags(frm);
			return;
		}
		frm.set_value("is_stock_item", 1);
		frm.set_value("has_batch_no", 1);
		frm.set_value("create_new_batch", 0);
		_sync_date_flags(frm);
	},
	has_expiry_date(frm) {
		_sync_date_flags(frm);
	},
	custom_qc_required(frm) {
		if (frm.doc.custom_qc_required) {
			frm.set_value("inspection_required_before_purchase", 1);
		}
	},
});

function _sync_date_flags(frm) {
	const need_dates = cint(frm.doc.has_expiry_date);
	if (cint(frm.doc.custom_mfg_date_required) !== need_dates) {
		frm.set_value("custom_mfg_date_required", need_dates);
	}
	if (cint(frm.doc.custom_expiry_required) !== need_dates) {
		frm.set_value("custom_expiry_required", need_dates);
	}
}
