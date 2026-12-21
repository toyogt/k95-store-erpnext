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
		const lots_frozen = ["Quality Review", "Approved", "Issued", "Partially Issued", "Closed"].includes(
			frm.doc.workflow_state
		);
		if (frm.fields_dict.picks) {
			["confirm_item", "confirm_lot", "confirm_location"].forEach((fieldname) => {
				frm.fields_dict.picks.grid.update_docfield_property(fieldname, "read_only", picking ? 0 : 1);
			});
			frm.fields_dict.picks.grid.update_docfield_property("lot_id", "read_only", lots_frozen ? 1 : 0);
		}
		const assign_quality = ["Picking", "Packed"].includes(frm.doc.workflow_state);
		frm.set_df_property("qc_user", "read_only", assign_quality ? 0 : 1);
		if (frm.fields_dict.proofs) {
			const proving = frm.doc.workflow_state === "Quality Review";
			frm.fields_dict.proofs.grid.update_docfield_property("image", "read_only", proving ? 0 : 1);
			if (proving && !frm.fields_dict.proofs.grid.k95_upload_bound) {
				frm.fields_dict.proofs.grid.add_custom_button(__("Upload Photo"), () => upload_quality_photo(frm));
				frm.fields_dict.proofs.grid.k95_upload_bound = true;
			}
		}
		const next_step = {
			Draft: "Choose the finished item, the product BOM, and the quantity, then Submit.",
			Submitted: "The store can Accept this request or Send Back.",
			Accepted: "Start Picking to suggest lots. Lots are reserved only after Confirm Packing.",
			Picking: "Confirm the location, item, and lot on each line, then Confirm Packing.",
			Packed: "Scan the item and the lot on each line, assign a quality person, then Send for Quality Check.",
			"Quality Review": "Add a photo, save, then Approve or Send Back.",
			Approved: "Issue posts the reserved quantity.",
			"Partially Issued": "Issue Again for the quantity still open, or Return or Close.",
			Issued: "The material has been issued. Return asks the Store Manager. Close needs the Store Manager.",
		};
		if (frm.doc.workflow_state === "Picking") {
			show_scan_guide(frm);
			frm.add_custom_button(__("Scan QR"), () => scan_pick(frm));
		} else if (next_step[frm.doc.workflow_state]) {
			frm.dashboard.set_headline_alert(__(next_step[frm.doc.workflow_state]), "blue");
		}
		show_notes(frm);

		frm.add_custom_button(__("Picklist"), () => print_fmt(frm, "Production Picklist"), __("Print"));
		if (["Issued", "Partially Issued"].includes(frm.doc.workflow_state)) {
			frm.add_custom_button(__("Return"), () => open_return(frm));
		}
	},

	finished_item(frm) {
		if (frm.doc.bom) {
			frm.set_value("bom", "");
		}
	},
});

function show_notes(frm) {
	const remarks = (frm.doc.remarks || "").trim();
	const close_remarks = (frm.doc.close_remarks || "").trim();
	const short_line = []
		.concat(frm.doc.ingredients || [], frm.doc.packaging || [])
		.some((row) => row.line_status === "Partially Issued" || (row.partial_remark || "").trim());
	const remarks_on = Boolean(remarks || frm.doc.will_partial || short_line);
	const close_on =
		Boolean(close_remarks) || ["Issued", "Partially Issued", "Closed"].includes(frm.doc.workflow_state);
	frm.toggle_display("remarks", remarks_on);
	frm.toggle_display("close_remarks", close_on);
	frm.toggle_display("section_notes", remarks_on || close_on);
}

function scan_token(value) {
	let text = (value || "").trim();
	if (text.includes("/")) {
		text = text.replace(/\/+$/, "").split("/").pop();
	}
	return text;
}

function scan_place(row) {
	return ((row && (row.location_code || row.location)) || "").trim();
}

function confirm_ok(row, kind) {
	if (kind === "location") {
		return scan_matches({ row, kind: "location", expected: scan_place(row) }, row.confirm_location);
	}
	if (kind === "item") {
		return scan_matches({ row, kind: "item", expected: row.item_code }, row.confirm_item);
	}
	return scan_matches({ row, kind: "lot", expected: row.lot_id }, row.confirm_lot);
}

function next_pick_scan(frm) {
	const row = (frm.doc.picks || []).find((pick) => !cint(pick.verified));
	if (!row) {
		return null;
	}
	if (!confirm_ok(row, "location")) {
		return { row, kind: "location", expected: scan_place(row) };
	}
	if (!confirm_ok(row, "item")) {
		return { row, kind: "item", expected: (row.item_code || "").trim() };
	}
	if (!confirm_ok(row, "lot")) {
		return { row, kind: "lot", expected: (row.lot_id || "").trim() };
	}
	return { row, kind: "save", expected: "" };
}

function scan_prompt(next) {
	if (!next) {
		return __("Every pick line is confirmed. Confirm Packing.");
	}
	const item = next.row.item_name || next.row.item_code;
	if (next.kind === "location") {
		return __("Scan location {0} for {1}, lot {2}.", [next.expected, item, next.row.lot_id]);
	}
	if (next.kind === "item") {
		return __("Location matched. Scan item {0}.", [next.expected]);
	}
	if (next.kind === "lot") {
		return __("Item matched. Scan lot {0}.", [next.expected]);
	}
	return __("Save this line, then scan the next location.");
}

function scan_matches(next, token) {
	const got = scan_token(token).toLowerCase();
	if (!got || !next) {
		return false;
	}
	if (next.kind === "location") {
		return [next.row.location_code, next.row.location]
			.map((value) => (value || "").trim().toLowerCase())
			.filter(Boolean)
			.includes(got);
	}
	return got === (next.expected || "").trim().toLowerCase();
}

function show_scan_guide(frm) {
	const next = next_pick_scan(frm);
	const colour = next ? "orange" : "green";
	frm.dashboard.clear_headline();
	frm.dashboard.set_headline_alert(scan_prompt(next), colour);
}

function scan_pick(frm) {
	if (!frappe.ui.Scanner) {
		frappe.msgprint(__("The scanner is not available. Type the location, item, and lot."));
		return;
	}
	const scanner = new frappe.ui.Scanner({
		dialog: true,
		multiple: true,
		on_scan(data) {
			const token = scan_token(data && data.result);
			if (!token) {
				return;
			}
			const next = next_pick_scan(frm);
			if (!next) {
				frappe.show_alert({ message: __("Every pick line is already confirmed."), indicator: "green" });
				if (scanner.dialog) {
					scanner.dialog.set_title(__("Every pick line is confirmed."));
				}
				return;
			}
			if (next.kind === "save") {
				frm.save();
				return;
			}
			if (!scan_matches(next, token)) {
				frappe.show_alert({
					message: __("Scan not accepted. {0}", [scan_prompt(next)]),
					indicator: "red",
				});
				if (scanner.dialog) {
					scanner.dialog.set_title(scan_prompt(next));
				}
				return;
			}
			const fieldname =
				next.kind === "location" ? "confirm_location" : next.kind === "item" ? "confirm_item" : "confirm_lot";
			frappe.model.set_value(next.row.doctype, next.row.name, fieldname, token).then(() => {
				frm.dirty();
				const filled =
					(next.row.confirm_location || "").trim() &&
					(next.row.confirm_item || "").trim() &&
					(next.row.confirm_lot || "").trim();
				if (!filled) {
					const following = next_pick_scan(frm);
					frappe.show_alert({
						message: __("Scan successful. {0}", [scan_prompt(following)]),
						indicator: "green",
					});
					show_scan_guide(frm);
					if (scanner.dialog) {
						scanner.dialog.set_title(scan_prompt(following));
					}
					return;
				}
				frm.save().then(() => {
					const following = next_pick_scan(frm);
					frappe.show_alert({
						message: following
							? __("Line verified. {0}", [scan_prompt(following)])
							: __("Scan successful. Every pick line is confirmed."),
						indicator: "green",
					});
					show_scan_guide(frm);
					if (scanner.dialog) {
						scanner.dialog.set_title(
							following ? scan_prompt(following) : __("Every pick line is confirmed.")
						);
					}
				});
			});
		},
	});
	const start = next_pick_scan(frm);
	if (scanner.dialog) {
		scanner.dialog.set_title(scan_prompt(start));
	}
}

function upload_quality_photo(frm) {
	const input = document.createElement("input");
	input.type = "file";
	input.accept = "image/*";
	input.onchange = async () => {
		const file = (input.files || [])[0];
		if (!file) {
			return;
		}
		frappe.dom.freeze(__("Compressing the photo"));
		try {
			const prepared = await compress_quality_photo(file);
			const file_url = await upload_private_file(prepared, frm);
			const row = frm.add_child("proofs");
			row.image = file_url;
			frm.refresh_field("proofs");
			frm.dirty();
		} catch (error) {
			frappe.msgprint(__("Could not upload the quality photo."));
			console.error(error);
		} finally {
			frappe.dom.unfreeze();
		}
	};
	input.click();
}

function compress_quality_photo(file) {
	return new Promise((resolve) => {
		const image = new Image();
		const url = URL.createObjectURL(file);
		image.onload = () => {
			const longest = Math.max(image.width, image.height) || 1;
			const scale = longest > 1600 ? 1600 / longest : 1;
			const canvas = document.createElement("canvas");
			canvas.width = Math.max(1, Math.round(image.width * scale));
			canvas.height = Math.max(1, Math.round(image.height * scale));
			canvas.getContext("2d").drawImage(image, 0, 0, canvas.width, canvas.height);
			canvas.toBlob(
				(blob) => {
					URL.revokeObjectURL(url);
					if (!blob) {
						resolve(file);
						return;
					}
					const name = (file.name || "quality").replace(/\.\w+$/, "") + "-qc.jpg";
					resolve(new File([blob], name, { type: "image/jpeg" }));
				},
				"image/jpeg",
				0.72
			);
		};
		image.onerror = () => {
			URL.revokeObjectURL(url);
			resolve(file);
		};
		image.src = url;
	});
}

function upload_private_file(file, frm) {
	return new Promise((resolve, reject) => {
		const data = new FormData();
		data.append("file", file, file.name);
		data.append("is_private", 1);
		data.append("doctype", frm.doctype);
		data.append("docname", frm.doc.name);
		data.append("fieldname", "image");
		fetch("/api/method/upload_file", {
			method: "POST",
			body: data,
			headers: { "X-Frappe-CSRF-Token": frappe.csrf_token },
		})
			.then((response) => response.json())
			.then((payload) => {
				const file_url = payload && payload.message && payload.message.file_url;
				if (!file_url) {
					reject(payload);
					return;
				}
				resolve(file_url);
			})
			.catch(reject);
	});
}

function print_fmt(frm, format) {
	if (!window.k95_store || !k95_store.label) {
		frappe.msgprint(__("Label print helpers are still loading. Refresh and try again."));
		return;
	}
	k95_store.label.print(frm.doctype, frm.doc.name, format);
}

function open_return(frm) {
	frappe.call({
		method: "k95_store.store.doctype.production_issue_return.production_issue_return.open_return",
		args: { request: frm.doc.name },
		freeze: true,
		freeze_message: __("Opening the issued material…"),
		callback(r) {
			if (r.message) {
				frappe.set_route("Form", "Production Issue Return", r.message);
			}
		},
	});
}
