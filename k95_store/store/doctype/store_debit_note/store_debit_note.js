frappe.ui.form.on("Store Debit Note", {
	refresh(frm) {
		if (frm.is_new()) {
			return;
		}
		const has_rejected = (frm.doc.items || []).some((row) => flt(row.rejected_qty) > 0);
		if (!has_rejected) {
			return;
		}
		frm.add_custom_button(__("Create Purchase Return"), () => {
			frappe.call({
				method: "k95_store.store.doctype.store_debit_note.store_debit_note.make_purchase_return",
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
								"Short quantity stays on this note. The purchase return has the rejected quantity only."
							),
							indicator: "blue",
						});
					}
					if (!r.message.created) {
						frappe.show_alert({
							message: __("Opened the purchase return already created from this note."),
							indicator: "blue",
						});
					}
					frappe.set_route("Form", "Purchase Receipt", r.message.name);
				},
			});
		});
	},
});
