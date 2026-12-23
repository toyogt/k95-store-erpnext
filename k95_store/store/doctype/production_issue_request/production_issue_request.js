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
		const draft = !frm.doc.workflow_state || frm.doc.workflow_state === "Draft";
		["finished_item", "bom", "request_by", "request_qty"].forEach((fieldname) => {
			frm.set_df_property(fieldname, "read_only", draft ? 0 : 1);
		});
		const assign_quality = ["Picking", "Packed"].includes(frm.doc.workflow_state);
		frm.set_df_property("qc_user", "read_only", assign_quality ? 0 : 1);
		if (frm.fields_dict.proofs) {
			const proving = frm.doc.workflow_state === "Quality Review";
			frm.fields_dict.proofs.grid.update_docfield_property("image", "read_only", proving ? 0 : 1);
			if (proving && !frm.fields_dict.proofs.grid.k95_upload_bound) {
				frm.fields_dict.proofs.grid.add_custom_button(__("Upload Photos"), () => upload_quality_photo(frm));
				frm.fields_dict.proofs.grid.k95_upload_bound = true;
			}
		}
		const next_step = {
			Draft: "Choose the finished item, the product BOM, and the quantity, then Submit.",
			Submitted: "The store can Accept this request or Send Back.",
			Accepted: "Start Picking to suggest lots. Lots are reserved only after Confirm Packing.",
			Picking: "Scan the lot, then the location shown for that lot. Any line can be scanned.",
			Packed: "The recipe is verified. Send for Quality Check.",
			"Quality Review": "Add photos, save, then Approve or Send Back.",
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

function lot_matches(row, token) {
	return scan_token(token).toLowerCase() === (row.lot_id || "").trim().toLowerCase();
}

function location_matches(row, token) {
	const got = scan_token(token).toLowerCase();
	return [row.location_code, row.location]
		.map((value) => (value || "").trim().toLowerCase())
		.filter(Boolean)
		.includes(got);
}

function unverified_picks(frm) {
	return (frm.doc.picks || []).filter((pick) => !cint(pick.verified));
}

function scan_prompt(frm) {
	if (frm.k95_pending_pick) {
		const row = frm.k95_pending_pick;
		return __("Lot matched. Scan location {0}.", [scan_place(row)]);
	}
	if (!unverified_picks(frm).length) {
		return __("Recipe verified. Every lot and location is confirmed.");
	}
	return __("Scan a lot. Any line can be scanned.");
}

function show_scan_guide(frm) {
	const done = !frm.k95_pending_pick && !unverified_picks(frm).length;
	frm.dashboard.clear_headline();
	frm.dashboard.set_headline_alert(scan_prompt(frm), done ? "green" : "orange");
}

function mark_pick(frm, row, lot_token, location_token) {
	return frappe.model.set_value(row.doctype, row.name, "confirm_lot", lot_token).then(() => {
		return frappe.model.set_value(row.doctype, row.name, "confirm_location", location_token);
	});
}

function scan_pick(frm) {
	if (!frappe.ui.Scanner) {
		frappe.msgprint(__("The scanner is not available. Type the lot, then the location."));
		return;
	}
	frappe.call({
		method: "k95_store.store.doctype.production_issue_request.production_issue_request.current_master_qr",
		callback(r) {
			frm.k95_master_qr = ((r && r.message) || "").trim();
			open_pick_scanner(frm);
		},
	});
}

function open_pick_scanner(frm) {
	const scanner = new frappe.ui.Scanner({
		dialog: true,
		multiple: true,
		on_scan(data) {
			const token = scan_token(data && data.result);
			if (!token) {
				return;
			}
			const master = frm.k95_master_qr && token.toLowerCase() === frm.k95_master_qr.toLowerCase();
			const pending = frm.k95_pending_pick;
			const finish = (row, lot_token, location_token) => {
				mark_pick(frm, row, lot_token, location_token).then(() => {
					frm.k95_pending_pick = null;
					frm.dirty();
					frm.save().then(() => {
						const message = unverified_picks(frm).length
							? __("Line verified. Scan the next lot.")
							: __("Recipe verified. Every lot and location is confirmed.");
						frappe.show_alert({ message, indicator: "green" });
						show_scan_guide(frm);
						if (scanner.dialog) {
							scanner.dialog.set_title(scan_prompt(frm));
						}
					});
				});
			};
			if (master) {
				const row = pending || unverified_picks(frm)[0];
				if (!row) {
					frappe.show_alert({ message: __("Recipe verified. Every lot and location is confirmed."), indicator: "green" });
					return;
				}
				finish(row, token, token);
				return;
			}
			if (pending) {
				if (!location_matches(pending, token)) {
					frappe.show_alert({
						message: __("Scan not accepted. {0}", [scan_prompt(frm)]),
						indicator: "red",
					});
					if (scanner.dialog) {
						scanner.dialog.set_title(scan_prompt(frm));
					}
					return;
				}
				finish(pending, pending.lot_id, token);
				return;
			}
			const row = unverified_picks(frm).find((pick) => lot_matches(pick, token));
			if (!row) {
				frappe.show_alert({
					message: __("Scan not accepted. Scan a lot from this request."),
					indicator: "red",
				});
				return;
			}
			frm.k95_pending_pick = row;
			frappe.show_alert({
				message: __("Lot matched. Scan location {0}.", [scan_place(row)]),
				indicator: "green",
			});
			show_scan_guide(frm);
			if (scanner.dialog) {
				scanner.dialog.set_title(scan_prompt(frm));
			}
		},
	});
	if (scanner.dialog) {
		scanner.dialog.set_title(scan_prompt(frm));
	}
}

function upload_quality_photo(frm) {
	const input = document.createElement("input");
	input.type = "file";
	input.accept = "image/*";
	input.multiple = true;
	input.onchange = async () => {
		const files = Array.from(input.files || []);
		if (!files.length) {
			return;
		}
		frappe.dom.freeze(__("Compressing the photos"));
		try {
			for (const file of files) {
				const prepared = await compress_quality_photo(file);
				const file_url = await upload_private_file(prepared, frm);
				const row = frm.add_child("proofs");
				row.image = file_url;
			}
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
