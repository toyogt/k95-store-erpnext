frappe.ui.form.on("Production Issue Request", {
	refresh(frm) {
		if (frm.is_new()) {
			return;
		}
		frm.add_custom_button(__("Send to Store"), () => act("send_to_store", frm), __("Store"));
		frm.add_custom_button(__("Auto fill lots (FEFO)"), () => act("start_picking", frm), __("Store"));
		frm.add_custom_button(__("Prepare Pick"), () => act("issue_to_production", frm), __("Store"));

		frm.add_custom_button(__("Picklist"), () => print_fmt(frm, "Production Picklist"), __("Print"));
		frm.add_custom_button(__("Request"), () => print_fmt(frm, "Production Issue Request"), __("Print"));
		frm.add_custom_button(__("Download Picklist PDF"), () => download_fmt(frm, "Production Picklist"), __("Print"));

		if (frm.doc.store_issue) {
			frm.add_custom_button(__("Issue Receipt"), () => {
				k95_store.label.print("Store Issue", frm.doc.store_issue, "Store Issue Receipt");
			}, __("Print"));
		}
	},
});

function act(fn, frm) {
	frappe.call({
		method: `k95_store.store.doctype.production_issue_request.production_issue_request.${fn}`,
		args: { name: frm.doc.name },
		freeze: true,
		callback: () => frm.reload_doc(),
	});
}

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
