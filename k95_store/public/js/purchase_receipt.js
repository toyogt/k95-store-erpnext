frappe.ui.form.on("Purchase Receipt", {
	onload(frm) {
		if (frm.is_new() && !frm.doc.set_warehouse) {
			frappe.db.get_single_value("Store Settings", "receiving_warehouse").then((wh) => {
				if (wh && frm.is_new() && !frm.doc.set_warehouse) {
					frm.set_value("set_warehouse", wh);
				}
			});
		}
	},
	refresh(frm) {
		frm.dashboard.clear_comment();
		_compact_text(frm);
		frm.set_query("item_code", "items", () => ({
			filters: {
				disabled: 0,
				is_purchase_item: 1,
				is_stock_item: 1,
			},
		}));
		if (frm.doc.is_return) {
			// Purchase return stays simple: no lot/QC/invoice helpers.
			return;
		}
		if (frm.doc.docstatus === 1 && frappe.model.can_create("Store Putaway")) {
			frm.add_custom_button(__("Store Putaway"), () => _open_store_putaway(frm), __("Create"));
		}
		if (frm.doc.docstatus === 0) {
			frm.dashboard.add_comment(
				__(
					"Lot at GRN: one line = one lot. After submit, put the full qty away via Store Putaway (pick this GRN). Split to other places later with Store Transfer."
				),
				"blue",
				true
			);
			_workflow_hint(frm);
		}
		if (frm.doc.custom_value_flag) {
			frm.dashboard.add_comment(
				__(
					"Invoice total and GRN value differ by {0}. A difference above ₹2 is flagged.",
					[format_currency(Math.abs(frm.doc.custom_value_difference || 0))]
				),
				"red",
				true
			);
		}
		frm.set_query("custom_gate_entry", () => ({
			query: "k95_store.inbound.grn_bridge.gate_entry_link_query",
			filters: { exclude_receipt: frm.doc.name || "" },
		}));
		frm.set_query("custom_purchase_order", () => {
			const filters = { docstatus: 1 };
			if (frm.doc.supplier) {
				filters.supplier = frm.doc.supplier;
			}
			if (frm.doc.company) {
				filters.company = frm.doc.company;
			}
			return { filters };
		});
		_apply_arrival_rules(frm);
		if (frm.doc.docstatus === 0) {
			const qcItems = (frm.doc.items || []).filter(
				(row) => row.custom_qc_required && !row.custom_is_reject_line && row.item_code
			);
			const pendingQc = qcItems.filter(
				(row) => !row.quality_inspection || !row.custom_qc_approved
			);
			if (qcItems.length && pendingQc.length) {
				frm.dashboard.add_comment(
					__(
						"Quality test is required for {0}. Accept and submit the Quality Inspection before submitting this GRN.",
						[pendingQc.map((row) => row.item_name || row.item_code).join(", ")]
					),
					"orange",
					true
				);
			}
			frm.add_custom_button(__("Read Invoice"), () => _read_invoice(frm), __("Store"));
			_drop_retired_store_buttons(frm);
			if (!frm.is_new() && qcItems.length) {
				frm.add_custom_button(
					__("Create Quality Inspection"),
					() => _show_qc_popup(frm, qcItems),
					__("Store")
				);
			}
			_bind_invoice_upload(frm);
		}
		if (!frm.is_new() && _has_qty_claim(frm)) {
			frm.add_custom_button(__("Purchase Return Request"), () => _create_debit_note(frm), __("Store"));
		}
	},
	custom_gate_entry(frm) {
		if (!frm.doc.custom_gate_entry) {
			frm.set_value("custom_arrival_type", "");
			return;
		}
		frappe.db.get_doc("Gate Entry", frm.doc.custom_gate_entry).then((gate) => {
			if (gate.arrival_type) {
				frm.set_value("custom_arrival_type", gate.arrival_type);
			}
			if (gate.supplier && !frm.doc.supplier) {
				frm.set_value("supplier", gate.supplier);
			}
			if (gate.supplier_name && !frm.doc.supplier_name) {
				frm.set_value("supplier_name", gate.supplier_name);
			}
			if (gate.material_request && !frm.doc.custom_material_request) {
				frm.set_value("custom_material_request", gate.material_request);
			}
			if (gate.purchase_order && !frm.doc.custom_purchase_order) {
				frm.set_value("custom_purchase_order", gate.purchase_order);
			}
			if (gate.notes && !frm.doc.custom_grn_note) {
				frm.set_value("custom_grn_note", gate.notes);
			}
			_apply_arrival_rules(frm);
		});
	},
	custom_arrival_type(frm) {
		_apply_arrival_rules(frm);
	},
	before_workflow_action(frm) {
		if (frm.selected_workflow_action !== "Add Receiving Proof") {
			return;
		}
		const photos = (frm.doc.custom_receiving_images || []).filter((row) => row.image);
		if (frm.is_dirty() || !photos.length) {
			frappe.dom.unfreeze();
			frappe.msgprint(
				photos.length
					? __("Save the GRN before this step.")
					: __("Add the photos taken while checking the material, save, then continue.")
			);
			return Promise.reject();
		}
	},
	custom_supplier_bill_is_final(frm) {
		frm.set_value("custom_final_bill_pending", frm.doc.custom_supplier_bill_is_final ? 0 : 1);
		_apply_arrival_rules(frm);
	},
	custom_invoice_number(frm) {
		if (frm.doc.custom_invoice_number && !frm.doc.supplier_delivery_note) {
			frm.set_value("supplier_delivery_note", frm.doc.custom_invoice_number);
		}
	},
});

frappe.ui.form.on("Purchase Receipt Item", {
	item_code(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.item_code) {
			return;
		}
		_fill_supplier_rate(frm, cdt, cdn);
		frappe.db
			.get_value("Item", row.item_code, [
				"custom_qc_required",
				"custom_lot_required",
				"has_batch_no",
				"has_expiry_date",
				"custom_mfg_date_required",
				"custom_expiry_required",
			])
			.then((r) => {
				if (!r.message) {
					return;
				}
				frappe.model.set_value(cdt, cdn, "custom_qc_required", r.message.custom_qc_required ? 1 : 0);
				const needsDates =
					r.message.has_expiry_date ||
					r.message.custom_mfg_date_required ||
					r.message.custom_expiry_required;
				frappe.model.set_value(cdt, cdn, "custom_dates_required", needsDates ? 1 : 0);
				if (r.message.custom_qc_required) {
					frappe.show_alert({
						message: __("QC required for {0}. Lot will stay pending_qc until passed.", [row.item_code]),
						indicator: "orange",
					});
				}
				if (r.message.custom_lot_required || r.message.has_batch_no) {
					frappe.show_alert({
						message: __("Lot will be created for {0} on GRN submit (one line = one lot).", [
							row.item_code,
						]),
						indicator: "blue",
					});
				}
				if (r.message.has_expiry_date || r.message.custom_mfg_date_required || r.message.custom_expiry_required) {
					frappe.show_alert({
						message: __(
							"Shelf life item {0}: enter manufacture date and expiry on this line.",
							[row.item_code]
						),
						indicator: "orange",
					});
				}
			});
	},
	qty(frm, cdt, cdn) {
		_recalc_line(frm, cdt, cdn);
	},
	custom_damaged_qty(frm, cdt, cdn) {
		_recalc_line(frm, cdt, cdn);
	},
	custom_ordered_qty(frm, cdt, cdn) {
		_recalc_line(frm, cdt, cdn);
	},
	custom_gst_rate(frm, cdt, cdn) {
		_recalc_line(frm, cdt, cdn);
	},
	rate(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!flt(row.price_list_rate) && flt(row.rate)) {
			frappe.model.set_value(cdt, cdn, "price_list_rate", row.rate);
		}
		_recalc_line(frm, cdt, cdn);
	},
	custom_discount_basis(frm, cdt, cdn) {
		_sync_discount(frm, cdt, cdn);
	},
	discount_percentage(frm, cdt, cdn) {
		_sync_discount(frm, cdt, cdn);
	},
	discount_amount(frm, cdt, cdn) {
		_sync_discount(frm, cdt, cdn);
	},
});

function _drop_retired_store_buttons(frm) {
	const labels = ["Load Gate Entry Data", "Copy Invoice Images", "Copy Invoice Image"];
	const drop = () => {
		labels.forEach((label) => {
			frm.remove_custom_button(__(label), __("Store"));
			frm.remove_custom_button(__(label));
		});
	};
	drop();
	setTimeout(drop, 0);
}

function _compact_text(frm) {
	if (frm._k95_sections_collapsed) {
		return;
	}
	const names = ["custom_gate_section"];
	const sections = (frm.layout.sections || []).filter((section) =>
		names.includes(section.df.fieldname)
	);
	if (!sections.length) {
		return;
	}
	sections.forEach((section) => section.collapse(true));
	frm._k95_sections_collapsed = true;
}

function _apply_arrival_rules(frm) {
	const local = frm.doc.custom_arrival_type === "LOCAL";
	const needsPapers = !!frm.doc.custom_arrival_type && !local;
	frm.toggle_reqd("custom_invoice_number", needsPapers);
	frm.toggle_reqd("custom_invoice_date", needsPapers);
	frm.toggle_reqd("custom_purchase_order", frm.doc.custom_arrival_type === "PO");
	frm.toggle_reqd("supplier_name", local);
}

function _workflow_hint(frm) {
	const state = frm.doc.workflow_state || "GRN Draft";
	if (state === "GRN Draft") {
		frm.dashboard.add_comment(
			__("Add the receiving photos, save, then use Add Receiving Proof."),
			"blue",
			true
		);
	} else if (state === "Receiving Proof") {
		const pending = (frm.doc.items || []).filter(
			(row) => row.custom_qc_required && !row.custom_is_reject_line && row.item_code
		);
		if (pending.length) {
			frm.dashboard.add_comment(
				__(
					"Submit needs an Accepted Quality Inspection on the gate entry for {0}. The GRN links that inspection after submit.",
					[pending.map((row) => row.item_name || row.item_code).join(", ")]
				),
				"orange",
				true
			);
		} else {
			frm.dashboard.add_comment(
				__("No quality check on these items. Submit receives the stock into Receiving."),
				"blue",
				true
			);
		}
	} else if (state === "Pending Quality") {
		frm.dashboard.add_comment(
			__("Accept the Quality Inspection for each QC item, then submit this GRN."),
			"orange",
			true
		);
	}
}


function _has_qty_claim(frm) {
	return (frm.doc.items || []).some(
		(row) => !row.custom_is_reject_line && (flt(row.custom_short_qty) > 0 || flt(row.custom_damaged_qty) > 0)
	);
}

function _fill_supplier_rate(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	if (!row || !row.item_code || flt(row.rate) || !frm.doc.buying_price_list) {
		return;
	}
	frappe.call({
		method: "k95_store.inbound.grn.supplier_item_rate",
		args: {
			item_code: row.item_code,
			supplier: frm.doc.supplier,
			price_list: frm.doc.buying_price_list,
			uom: row.uom,
			posting_date: frm.doc.posting_date,
		},
		callback(r) {
			if (r.message && !flt(locals[cdt][cdn].rate)) {
				frappe.model.set_value(cdt, cdn, "price_list_rate", r.message);
				frappe.model.set_value(cdt, cdn, "rate", r.message);
			}
		},
	});
}

function _recalc_line(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	if (!row || row.custom_is_reject_line) {
		return;
	}
	const billed = flt(row.custom_ordered_qty);
	const accepted = flt(row.qty);
	const rejected = flt(row.custom_damaged_qty);
	_set_if_diff(cdt, cdn, "custom_short_qty", billed ? Math.max(billed - accepted - rejected, 0) : 0);
	_set_if_diff(cdt, cdn, "custom_excess_qty", billed ? Math.max(accepted + rejected - billed, 0) : 0);
	const base = flt(row.custom_po_qty) || billed;
	_set_if_diff(cdt, cdn, "custom_fill_rate", base ? (accepted / base) * 100 : 0);
	const net = flt(row.amount) || accepted * flt(row.rate);
	const gst = Math.round((net * flt(row.custom_gst_rate)) / 100);
	_set_if_diff(cdt, cdn, "custom_gst_amount", gst);
	_set_if_diff(cdt, cdn, "custom_line_total", Math.round(net) + gst);
}

function _set_if_diff(cdt, cdn, field, value) {
	const row = locals[cdt][cdn];
	if (Math.abs(flt(row[field]) - flt(value)) > 0.0001) {
		frappe.model.set_value(cdt, cdn, field, value);
	}
}

function _sync_discount(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	const base = flt(row.price_list_rate);
	if (!base) {
		return;
	}
	if ((row.custom_discount_basis || "Percent") === "Amount") {
		_set_if_diff(cdt, cdn, "discount_percentage", (flt(row.discount_amount) / base) * 100);
	} else {
		_set_if_diff(cdt, cdn, "discount_amount", (base * flt(row.discount_percentage)) / 100);
	}
	_recalc_line(frm, cdt, cdn);
}

function _show_qc_popup(frm, qcItems) {
	const lines = qcItems
		.map(
			(row) =>
				`<div style="padding:6px 10px;border-bottom:1px solid var(--border-color,#eee);display:flex;justify-content:space-between;gap:12px;">
					<span><b>${frappe.utils.escape_html(row.item_name || row.item_code)}</b>
					<span class="text-muted"> · ${frappe.utils.escape_html(row.item_code)}</span></span>
					<span class="text-muted">${row.quality_inspection ? __("Inspection linked") : __("No inspection yet")}</span>
				</div>`
		)
		.join("");
	const dialog = new frappe.ui.Dialog({
		title: __("Quality Inspection required"),
		fields: [
			{
				fieldname: "items_html",
				fieldtype: "HTML",
				options:
					`<p class="text-muted" style="margin-bottom:6px;">` +
					__("These items on this GRN need a Quality Inspection:") +
					`</p>` +
					lines,
			},
		],
		primary_action_label: __("Create Quality Inspection"),
		primary_action() {
			dialog.hide();
			_create_quality_inspections(frm);
		},
	});
	dialog.show();
}

function _create_quality_inspections(frm) {
	if (frm.is_new()) {
		frappe.msgprint(__("Save the GRN first."));
		return;
	}
	frappe.call({
		method: "k95_store.inbound.qc.create_quality_inspections_for_grn",
		args: { purchase_receipt: frm.doc.name },
		freeze: true,
		freeze_message: __("Creating Quality Inspection"),
		callback(r) {
			if (!r.message) {
				return;
			}
			frappe.show_alert({ message: r.message.message, indicator: "green" });
			frm.reload_doc().then(() => {
				const names = r.message.opened || [];
				if (names.length === 1) {
					frappe.set_route("Form", "Quality Inspection", names[0]);
				} else if (names.length > 1) {
					frappe.route_options = {
						reference_type: "Purchase Receipt",
						reference_name: frm.doc.name,
					};
					frappe.set_route("List", "Quality Inspection");
				}
			});
		},
	});
}

function _add_invoice_images(frm, urls, source) {
	const existing = new Set((frm.doc.custom_invoice_images || []).map((row) => row.image));
	(urls || []).forEach((url) => {
		if (!url || existing.has(url)) {
			return;
		}
		const row = frm.add_child("custom_invoice_images");
		row.image = url;
		row.source = source;
		existing.add(url);
	});
	frm.refresh_field("custom_invoice_images");
}

async function _append_item(frm, item) {
	const row = frm.add_child("items");
	await frappe.model.set_value(row.doctype, row.name, "item_code", item.item_code);
	await frappe.model.set_value(row.doctype, row.name, "qty", item.qty);
	if (item.rate) {
		await frappe.model.set_value(row.doctype, row.name, "rate", item.rate);
	}
	await frappe.model.set_value(row.doctype, row.name, "custom_ordered_qty", item.custom_ordered_qty || item.qty);
	if (item.uom) {
		await frappe.model.set_value(row.doctype, row.name, "uom", item.uom);
	}
	if (item.purchase_order) {
		await frappe.model.set_value(row.doctype, row.name, "purchase_order", item.purchase_order);
	}
	if (item.purchase_order_item) {
		await frappe.model.set_value(row.doctype, row.name, "purchase_order_item", item.purchase_order_item);
	}
	if (item.gst_percent) {
		await frappe.model.set_value(row.doctype, row.name, "custom_gst_rate", item.gst_percent);
	}
	if (item.discount_amount) {
		await frappe.model.set_value(row.doctype, row.name, "custom_discount_basis", "Amount");
		await frappe.model.set_value(row.doctype, row.name, "discount_amount", item.discount_amount);
	} else if (item.discount_percent) {
		await frappe.model.set_value(row.doctype, row.name, "custom_discount_basis", "Percent");
		await frappe.model.set_value(row.doctype, row.name, "discount_percentage", item.discount_percent);
	}
	if (item.warehouse) {
		await frappe.model.set_value(row.doctype, row.name, "warehouse", item.warehouse);
	}
}

function _read_invoice(frm) {
	const urls = (frm.doc.custom_invoice_images || []).map((row) => row.image).filter(Boolean);
	frappe.call({
		method: "k95_store.inbound.invoice_ai.read_invoice",
		args: {
			gate_entry: frm.doc.custom_gate_entry,
			file_urls: urls,
			current_supplier: frm.doc.supplier,
		},
		freeze: true,
		freeze_message: __("Reading the invoice"),
		callback(r) {
			if (r.message) {
				_apply_reading(frm, r.message);
			}
		},
	});
}

async function _apply_reading(frm, data) {
	// Fill fields only. Never submit or force-change a submitted document.
	if (frm.doc.docstatus !== 0) {
		frappe.msgprint({
			title: __("Draft only"),
			message: _("Invoice reading only fills a draft Purchase Receipt."),
			indicator: "red",
		});
		return;
	}

	if (data.supplier && !frm.doc.supplier) {
		await frm.set_value("supplier", data.supplier);
	}
	if (data.supplier_gstin && frm.fields_dict.supplier_gstin && !frm.doc.supplier_gstin) {
		await frm.set_value("supplier_gstin", data.supplier_gstin);
	}
	if (data.invoice_number && !frm.doc.custom_invoice_number) {
		await frm.set_value("custom_invoice_number", data.invoice_number);
		if (!frm.doc.supplier_delivery_note) {
			await frm.set_value("supplier_delivery_note", data.invoice_number);
		}
	}
	if (data.invoice_date && !frm.doc.custom_invoice_date) {
		await frm.set_value("custom_invoice_date", data.invoice_date);
	}
	if (data.invoice_total && !frm.doc.custom_bill_grand_total) {
		await frm.set_value("custom_bill_grand_total", data.invoice_total);
	}
	if (data.po_number && !frm.doc.custom_typed_po_number) {
		await frm.set_value("custom_typed_po_number", data.po_number);
	}

	const had_items = (frm.doc.items || []).some((row) => row.item_code);
	if (!had_items) {
		for (const item of data.items || []) {
			await _append_item(frm, item);
		}
	}

	frm.dirty();

	if ((data.errors || []).length) {
		_show_match_errors(frm, data, had_items);
		return;
	}
	if (!(data.items || []).length) {
		frappe.msgprint({
			title: __("No item lines"),
			message: _("The invoice was read, but no item lines were found. Retry after a clearer photo, or fill the lines by hand."),
			indicator: "orange",
			primary_action: {
				label: __("Retry"),
				action() {
					_read_invoice(frm);
				},
			},
		});
		return;
	}
	if (had_items) {
		frappe.show_alert({
			message: _("Invoice header was filled. Existing item lines were left unchanged."),
			indicator: "blue",
		});
	} else {
		frappe.show_alert({ message: __("Invoice details were written onto this GRN."), indicator: "green" });
	}
}

function _open_store_putaway(frm) {
	frappe.call({
		method: "k95_store.inbound.putaway.lots_for_grn",
		args: { grn: frm.doc.name },
		freeze: true,
		freeze_message: __("Opening Store Putaway"),
		callback(r) {
			const rows = r.message || [];
			if (!rows.length) {
				frappe.msgprint(
					__("No quantity is left in Receiving for {0}.", [frm.doc.name])
				);
				return;
			}
			frappe.route_options = { grn: frm.doc.name };
			frappe.new_doc("Store Putaway");
		},
	});
}

function _show_match_errors(frm, data, had_items) {
	const lines = (data.errors || []).map((err) => frappe.utils.escape_html(err.message));
	const filled = [];
	if (data.supplier && !had_items) {
		filled.push(__("Matched supplier was filled where the field was empty."));
	}
	if ((data.items || []).length && !had_items) {
		filled.push(__("{0} matched item line(s) were filled.", [data.items.length]));
	}
	const message =
		"<p>" +
		__("The invoice was read. These lines did not match the master data.") +
		"</p><ul><li>" +
		lines.join("</li><li>") +
		"</li></ul>" +
		(filled.length ? "<p>" + filled.join(" ") + "</p>" : "") +
		"<p>" +
		__("Nothing was submitted. Fix the master, or fill the field by hand, then Retry.") +
		"</p>";
	frappe.msgprint({
		title: __("Supplier or item did not match"),
		message,
		indicator: "red",
		primary_action: {
			label: __("Retry"),
			action() {
				_read_invoice(frm);
			},
		},
	});
}

function _create_debit_note(frm) {
	frappe.call({
		method: "k95_store.inbound.grn_bridge.make_debit_note",
		args: { purchase_receipt: frm.doc.name },
		freeze: true,
		callback(r) {
			if (r.message && r.message.name) {
				frappe.set_route("Form", "Purchase Return Request", r.message.name);
			}
		},
	});
}

function _bind_invoice_upload(frm) {
	const field = frm.get_field("custom_invoice_images");
	if (!field || !field.grid || field.grid._k95_invoice_upload) {
		return;
	}
	field.grid._k95_invoice_upload = true;
	field.grid.add_custom_button(__("Upload Invoice Images"), () => {
		const input = document.createElement("input");
		input.type = "file";
		input.accept = "image/*";
		input.multiple = true;
		input.onchange = async () => {
			const files = Array.from(input.files || []);
			if (!files.length) {
				return;
			}
			frappe.dom.freeze(__("Uploading invoice images"));
			try {
				for (const file of files) {
					const file_url = await _upload_file(file);
					_add_invoice_images(frm, [file_url], "GRN");
				}
				frm.dirty();
			} catch (error) {
				frappe.msgprint(__("Could not upload one of the invoice images."));
				console.error(error);
			} finally {
				frappe.dom.unfreeze();
			}
		};
		input.click();
	});
}

function _upload_file(file) {
	return new Promise((resolve, reject) => {
		const data = new FormData();
		data.append("file", file, file.name);
		data.append("is_private", 1);
		fetch("/api/method/upload_file", {
			method: "POST",
			body: data,
			headers: { "X-Frappe-CSRF-Token": frappe.csrf_token },
		})
			.then((response) => response.json())
			.then((payload) => {
				if (!payload.message || !payload.message.file_url) {
					reject(payload);
					return;
				}
				resolve(payload.message.file_url);
			})
			.catch(reject);
	});
}
