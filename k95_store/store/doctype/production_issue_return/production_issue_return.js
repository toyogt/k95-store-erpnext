frappe.ui.form.on("Production Issue Return", {
	refresh(frm) {
		const draft = (frm.doc.workflow_state || "Draft") === "Draft";
		frm.set_df_property("items", "read_only", draft ? 0 : 1);
		frm.set_df_property("remarks", "read_only", draft ? 0 : 1);
		if (draft && !frm.is_new()) {
			frm.add_custom_button(__("Add Issued Line"), () => add_issued_line(frm));
		}
		if (frm.doc.production_issue_request) {
			frm.add_custom_button(__("Issue History"), () => {
				frappe.set_route("List", "Store Issue", {
					reference_doctype: "Production Issue Request",
					reference_number: frm.doc.production_issue_request,
				});
			});
		}
	},
});

function add_issued_line(frm) {
	frappe.call({
		method: "k95_store.store.doctype.production_issue_return.production_issue_return.returnable_lines",
		args: { request: frm.doc.production_issue_request },
		callback(r) {
			const used = new Set((frm.doc.items || []).map((row) => row.issue_line));
			const choices = (r.message || []).filter((row) => !used.has(row.issue_line));
			if (!choices.length) {
				frappe.msgprint(__("Every issued line that can still come back is already on this return."));
				return;
			}
			frappe.prompt(
				{
					fieldname: "issue_line",
					fieldtype: "Select",
					label: __("Issued line"),
					options: choices.map((row) => row.issue_line).join("\n"),
					reqd: 1,
					description: choices
						.map(
							(row) =>
								`${row.issue_line}: ${row.item_name || row.item_code} · ${row.lot_id} · ${row.return_quantity} ${row.uom || ""}`
						)
						.join("<br>"),
				},
				(values) => {
					const row = choices.find((item) => item.issue_line === values.issue_line);
					if (row) {
						frm.add_child("items", row);
						frm.refresh_field("items");
					}
				},
				__("Add issued line")
			);
		},
	});
}
