frappe.ui.form.on("Batch", {
	refresh(frm) {
		if (!frm.doc.name) {
			return;
		}
		frm.add_custom_button(__("Print QR (4×6)"), () => {
			k95_store.label.ensure_then("k95_store.stock.qr.regenerate_lot_qr", frm.doc.name, () => {
				frm.reload_doc();
				k95_store.label.print("Batch", frm.doc.name, "Lot Label");
			});
		}, __("QR Label"));
		frm.add_custom_button(__("Download QR PDF (4×6)"), () => {
			k95_store.label.ensure_then("k95_store.stock.qr.regenerate_lot_qr", frm.doc.name, () => {
				k95_store.label.download_pdf("Batch", frm.doc.name, "Lot Label");
			});
		}, __("QR Label"));
		frm.add_custom_button(__("Regenerate QR"), () => {
			frappe.call({
				method: "k95_store.stock.qr.regenerate_lot_qr",
				args: { name: frm.doc.name },
				freeze: true,
				callback() {
					frm.reload_doc();
					frappe.show_alert({ message: __("Lot QR updated"), indicator: "green" });
				},
			});
		}, __("QR Label"));
		if (frm.doc.custom_lot_status === "pending_qc") {
			frm.add_custom_button(
				__("Pass QC"),
				() => {
					frappe.call({
						method: "k95_store.api.pass_qc",
						args: { batch_no: frm.doc.name },
						callback: () => frm.reload_doc(),
					});
				},
				__("Store")
			);
			frm.add_custom_button(
				__("Fail QC"),
				() => {
					frappe.prompt(
						{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
						(values) => {
							frappe.call({
								method: "k95_store.api.fail_qc",
								args: { batch_no: frm.doc.name, reason: values.reason },
								callback: () => frm.reload_doc(),
							});
						}
					);
				},
				__("Store")
			);
		}
		["rejected", "damaged"].forEach((status) => {
			frm.add_custom_button(
				__(status === "rejected" ? "Hold as Rejected" : "Hold as Damaged"),
				() => {
					frappe.prompt(
						{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
						(values) => {
							frappe.call({
								method: "k95_store.api.hold_lot",
								args: { batch_no: frm.doc.name, status, reason: values.reason },
								callback: () => frm.reload_doc(),
							});
						}
					);
				},
				__("Store")
			);
		});
	},
});
