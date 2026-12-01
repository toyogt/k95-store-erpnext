frappe.ui.form.on("Store Location", {
	refresh(frm) {
		if (frm.doc.qr_code) {
			frm.dashboard.add_comment(__("QR payload: {0}", [frm.doc.qr_code]), "blue", true);
		}
		if (frm.is_new()) {
			return;
		}
		frm.add_custom_button(__("Print QR (4×6)"), () => {
			k95_store.label.ensure_then(
				"k95_store.stock.qr.regenerate_store_location_qr",
				frm.doc.name,
				() => {
					frm.reload_doc();
					k95_store.label.print("Store Location", frm.doc.name, "Store Location Label");
				}
			);
		}, __("QR Label"));
		frm.add_custom_button(__("Download QR PDF (4×6)"), () => {
			k95_store.label.ensure_then(
				"k95_store.stock.qr.regenerate_store_location_qr",
				frm.doc.name,
				() => {
					k95_store.label.download_pdf("Store Location", frm.doc.name, "Store Location Label");
				}
			);
		}, __("QR Label"));
		frm.add_custom_button(__("Regenerate QR"), () => {
			frappe.call({
				method: "k95_store.stock.qr.regenerate_store_location_qr",
				args: { name: frm.doc.name },
				freeze: true,
				callback() {
					frm.reload_doc();
					frappe.show_alert({ message: __("Location QR updated"), indicator: "green" });
				},
			});
		}, __("QR Label"));
	},
	warehouse_code(frm) {
		_preview_code(frm);
	},
	floor(frm) {
		_preview_code(frm);
	},
	section(frm) {
		_preview_code(frm);
	},
	rack(frm) {
		_preview_code(frm);
	},
	slab(frm) {
		_preview_code(frm);
	},
	place(frm) {
		_preview_code(frm);
	},
});

function _preview_code(frm) {
	const parts = [
		frm.doc.warehouse_code,
		frm.doc.floor,
		frm.doc.section,
		frm.doc.rack,
		frm.doc.slab,
		frm.doc.place,
	]
		.map((p) => (p || "").trim().toUpperCase())
		.filter(Boolean);
	const code = parts.join("-");
	if (code && frm.doc.location_code !== code) {
		frm.set_value("location_code", code);
		frm.set_value("qr_code", code);
	}
}
