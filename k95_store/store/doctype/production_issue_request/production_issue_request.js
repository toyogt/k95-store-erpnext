frappe.ui.form.on("Production Issue Request", {
	setup(frm) {
		frm.set_query("finished_item", () => ({
			query: "k95_store.store.doctype.production_issue_request.production_issue_request.finished_item_query",
		}));
		frm.set_query("bom", () => ({
			filters: {
				item: frm.doc.finished_item || "__none",
				is_active: 1,
				docstatus: 1,
			},
		}));
		frm.set_query("qc_user", () => ({
			query: "k95_store.store.doctype.production_issue_request.production_issue_request.quality_user_query",
		}));
	},

	refresh(frm) {
		if (frm.is_new() && !frm.doc.production_serial) {
			frappe.call({
				method: "k95_store.store.doctype.production_issue_request.production_issue_request.next_production_serial_preview",
				callback(r) {
					if (r.message && frm.is_new() && !frm.doc.production_serial) {
						frm.set_value("production_serial", r.message);
					}
				},
			});
		}

		const picking = frm.doc.workflow_state === "Picking";
		const lots_frozen = ["With Quality", "Approved", "Issued", "Partially Issue", "Closed"].includes(
			frm.doc.workflow_state
		);
		if (frm.fields_dict.picks) {
			["confirm_item", "confirm_lot", "confirm_location"].forEach((fieldname) => {
				frm.fields_dict.picks.grid.update_docfield_property(fieldname, "read_only", picking ? 0 : 1);
			});
			frm.fields_dict.picks.grid.update_docfield_property("lot_id", "read_only", lots_frozen ? 1 : 0);
		}
		const assign_quality = ["Picking", "Pick Confirmed"].includes(frm.doc.workflow_state);
		frm.set_df_property("qc_user", "read_only", assign_quality ? 0 : 1);
		if (frm.fields_dict.proofs) {
			const proving = frm.doc.workflow_state === "With Quality";
			frm.fields_dict.proofs.grid.update_docfield_property("image", "read_only", proving ? 0 : 1);
		}

		frm.add_custom_button(__("Picklist"), () => print_fmt(frm, "Production Picklist"), __("Print"));
		frm.add_custom_button(__("Request"), () => print_fmt(frm, "Production Issue Request"), __("Print"));
		frm.add_custom_button(__("Download Picklist PDF"), () => download_fmt(frm, "Production Picklist"), __("Print"));

		if (frm.doc.store_issue) {
			frm.add_custom_button(__("Issue Receipt"), () => {
				k95_store.label.print("Store Issue", frm.doc.store_issue, "Store Issue Receipt");
			}, __("Print"));
		}
	},

	finished_item(frm) {
		if (frm.doc.bom) {
			frm.set_value("bom", "");
		}
	},
});

function print_fmt(frm, format) {
	if (!window.k95_store || !k95_store.label) {
		frappe.msgprint(__("Label print helpers are still loading. Refresh and try again."));
		return;
	}
	k95_store.label.print(frm.doctype, frm.doc.name, format);
}

function download_fmt(frm, format) {
	if (!window.k95_store || !k95_store.label) {
		frappe.msgprint(__("Label print helpers are still loading. Refresh and try again."));
		return;
	}
	k95_store.label.download_pdf(frm.doctype, frm.doc.name, format);
}
