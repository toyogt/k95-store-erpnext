frappe.ui.form.on("Purchase Return Request", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.docstatus !== 1) {
			return;
		}
		const accounts = ["Accounts User", "Accounts Manager", "System Manager", "Administrator"];
		if (!accounts.some((role) => frappe.user.has_role(role))) {
			return;
		}
		if (!frappe.model.can_create("Purchase Receipt")) {
			return;
		}
		frm.add_custom_button(__("Create Purchase Return"), () => {
			frappe.call({
				method: "k95_store.store.doctype.purchase_return_request.purchase_return_request.make_purchase_return",
				args: { name: frm.doc.name },
				freeze: true,
				freeze_message: __("Preparing the purchase return"),
				callback(r) {
					if (!r.message || !r.message.name) {
						return;
					}
					if (r.message.short_qty_left_on_note) {
						frappe.show_alert({
							message: __(
								"Short quantity stays on this request. The purchase return has the quantity being sent back."
							),
							indicator: "blue",
						});
					}
					if (!r.message.created) {
						frappe.show_alert({
							message: __("Opened the purchase return already created from this request."),
							indicator: "blue",
						});
					}
					frappe.set_route("Form", "Purchase Receipt", r.message.name);
				},
			});
		});
	},
});
