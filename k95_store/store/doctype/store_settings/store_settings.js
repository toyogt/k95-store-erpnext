frappe.ui.form.on("Store Settings", {
	refresh(frm) {
		frm.add_custom_button(__("Print Master QR"), () => {
			frappe.call({
				method: "k95_store.store.doctype.store_settings.store_settings.master_qr_image",
				callback(r) {
					if (!r.message) {
						return;
					}
					const win = window.open("", "_blank");
					win.document.write(
						`<html><body style="text-align:center;font-family:sans-serif">
						<h2>Master QR</h2>
						<p>${frappe.utils.escape_html(r.message.code)}</p>
						<img src="${r.message.image}" style="width:280px;height:280px">
						<p>This code changes every day. Scan it to confirm one line's lot and location.</p>
						</body></html>`
					);
					win.document.close();
				},
			});
		});
	},
});
