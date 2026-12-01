frappe.ui.form.on("Warehouse", {
	refresh(frm) {
		if (frm.doc.docstatus === 0 || !frm.doc.__islocal) {
			frm.add_custom_button(__("Store Locations"), () => {
				frappe.set_route("List", "Store Location", { warehouse: frm.doc.name });
			}, __("Store"));
			if (!frm.is_new()) {
				frm.add_custom_button(__("New Location"), () => {
					frappe.new_doc("Store Location", { warehouse: frm.doc.name });
				}, __("Store"));
			}
		}
		frm.dashboard.add_comment(
			__(
				"Bins (floor/rack/place + QR) are Store Location records. This warehouse only holds stock and location type."
			),
			"blue",
			true
		);
	},
});
