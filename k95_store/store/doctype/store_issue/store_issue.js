frappe.ui.form.on("Store Issue", {
	refresh(frm) {
		if (frm.doc.docstatus === 0) {
			frm.add_custom_button(__("Auto fill lots (FEFO)"), () => suggest_all(frm));
			frm.add_custom_button(__("Suggest FEFO (first item)"), () => suggest(frm));
		}
		if (frm.doc.docstatus === 0 && ["draft", "quality_rejected"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Send to Quality"), () => call("send_to_quality", frm));
			frm.add_custom_button(__("Use Plant Leftover"), () => use_leftover(frm));
		}
		if (frm.doc.docstatus === 0 && frm.doc.quality_status === "pending") {
			if (frappe.user.has_role("Quality Officer") || frappe.user.has_role("System Manager")) {
				frm.add_custom_button(__("Approve"), () => call("approve_quality", frm), __("Quality"));
				frm.add_custom_button(__("Reject"), () => reject(frm), __("Quality"));
			}
		}

		if (!frm.is_new()) {
			frm.add_custom_button(__("Picklist"), () => print_fmt(frm, "Store Pick List"), __("Print"));
			frm.add_custom_button(__("Receipt"), () => print_fmt(frm, "Store Issue Receipt"), __("Print"));
			frm.add_custom_button(__("Download Receipt PDF"), () => download_fmt(frm, "Store Issue Receipt"), __("Print"));
		}

		if (frm.doc.docstatus === 0 && !frm.is_new() && !frm._leftover_prompted) {
			frm._leftover_prompted = true;
			frappe.call({
				method: "k95_store.store.doctype.store_issue.store_issue.leftover_prompt",
				args: { name: frm.doc.name },
				callback(r) {
					const rows = r.message || [];
					if (!rows.length) {
						return;
					}
					frappe.msgprint({
						title: __("Plant leftover"),
						indicator: "orange",
						message: leftover_text(rows),
					});
				},
			});
		}
	},
});

function suggest_all(frm) {
	frappe.call({
		method: "k95_store.store.doctype.store_issue.store_issue.suggest_all_fefo",
		args: { name: frm.doc.name },
		freeze: true,
		freeze_message: __("Choosing lots by FEFO / FIFO…"),
		callback: () => frm.reload_doc(),
	});
}

function suggest(frm) {
	const item = frm.doc.items && frm.doc.items[0];
	if (!item || !item.item_code) {
		frappe.msgprint(__("Add an item first."));
		return;
	}
	frappe.call({
		method: "k95_store.api.suggest_issue",
		args: { item_code: item.item_code, qty: item.requested_quantity || item.issued_quantity || 1 },
		callback(r) {
			frm.clear_table("items");
			(r.message || []).forEach((row) => {
				frm.add_child("items", {
					item_code: row.item_code,
					lot_id: row.lot_id,
					location: row.warehouse,
					location_code: row.location_code,
					requested_quantity: row.quantity,
					issued_quantity: row.quantity,
				});
			});
			frm.refresh_field("items");
		},
	});
}

function call(fn, frm, extra) {
	frappe.call({
		method: `k95_store.store.doctype.store_issue.store_issue.${fn}`,
		args: Object.assign({ name: frm.doc.name }, extra || {}),
		freeze: true,
		callback: () => frm.reload_doc(),
	});
}

function reject(frm) {
	frappe.prompt(
		{
			fieldname: "reason",
			fieldtype: "Small Text",
			label: __("Reason"),
			reqd: 1,
		},
		(values) => call("reject_quality", frm, { reason: values.reason })
	);
}

function use_leftover(frm) {
	frappe.call({
		method: "k95_store.store.doctype.store_issue.store_issue.leftover_prompt",
		args: { name: frm.doc.name },
		callback(r) {
			const rows = r.message || [];
			if (!rows.length) {
				frappe.msgprint(__("No open plant leftover for these items."));
				return;
			}
			frappe.confirm(leftover_text(rows), () => call("apply_leftovers", frm));
		},
	});
}

function leftover_text(rows) {
	const lines = rows.map(
		(row) => `${row.item_code}: ${row.quantity} ${row.uom || ""} (${row.name})`
	);
	return __("Open plant leftover:") + "<br>" + lines.join("<br>") + "<br>" + __("Use it and issue less from the rack?");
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
