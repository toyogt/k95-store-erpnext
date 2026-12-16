frappe.ui.form.on("Store Putaway", {
	refresh(frm) {
		frm.dashboard.clear_comment();
		frm.dashboard.add_comment(
			__(
				"Pick the GRN. Manufacture and expiry come from the GRN when the item requires them. Each line needs the warehouse and the location. The same lot can use more than one line."
			),
			"blue",
			true
		);
		frm.set_query("store", () => ({
			filters: { disabled: 0, is_group: 0 },
		}));
		frm.set_query("location", "items", () => ({
			filters: { disabled: 0, is_group: 0 },
		}));
		frm.set_query("store_location", "items", (doc, cdt, cdn) => {
			const row = locals[cdt][cdn] || {};
			const warehouse = row.location || doc.store;
			const filters = { disabled: 0 };
			if (warehouse) {
				filters.warehouse = warehouse;
			}
			return { filters };
		});
		frm.set_query("grn", () => ({
			query: "k95_store.inbound.putaway.grn_query",
		}));
		const lot_field = frm.get_docfield("items", "lot_id");
		lot_field.get_route_options_for_new_doc = function (field) {
			const row = field.doc || {};
			if (!row.location || !row.store_location) {
				frappe.throw(__("Select the warehouse and the location before creating a lot."));
			}
			return {
				item: row.item_code || undefined,
				manufacturing_date: row.manufacturing_date || undefined,
				expiry_date: row.expiry_date || undefined,
			};
		};
		frm.set_query("lot_id", "items", () => {
			if (!frm.doc.grn) {
				return {};
			}
			return {
				query: "k95_store.inbound.putaway.lot_query_for_grn",
				filters: { grn: frm.doc.grn },
			};
		});
		if (frm.doc.docstatus === 0) {
			frm.add_custom_button(__("New Store Location"), () => _quick_location(frm), __("Store"));
		}
	},
	grn(frm) {
		if (!frm.doc.grn) {
			frm.clear_table("items");
			frm.refresh_field("items");
			return;
		}
		frappe.call({
			method: "k95_store.inbound.putaway.lots_for_grn",
			args: { grn: frm.doc.grn },
			freeze: true,
			freeze_message: __("Loading lots from GRN…"),
			callback(r) {
				frm.clear_table("items");
				const rows = r.message || [];
				if (!rows.length) {
					frappe.msgprint(
						__("No pending putaway qty in Receiving for {0}.", [frm.doc.grn])
					);
					frm.refresh_field("items");
					return;
				}
				rows.forEach((row) => {
					frm.add_child("items", {
						lot_id: row.lot_id,
						item_code: row.item_code,
						item_name: row.item_name,
						manufacturing_date: row.manufacturing_date,
						expiry_date: row.expiry_date,
						location: frm.doc.store,
						quantity: row.pending_putaway_qty,
					});
				});
				frm.refresh_field("items");
			},
		});
	},
	store(frm) {
		(frm.doc.items || []).forEach((row) => {
			if (frm.doc.store) {
				frappe.model.set_value(row.doctype, row.name, "location", frm.doc.store);
			}
		});
	},
});

frappe.ui.form.on("Store Putaway Item", {
	location(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (row.location && !frm.doc.store) {
			frm.set_value("store", row.location);
		}
		if (row.store_location) {
			frappe.db.get_value("Store Location", row.store_location, "warehouse").then((r) => {
				if (r.message && r.message.warehouse && r.message.warehouse !== row.location) {
					frappe.model.set_value(cdt, cdn, "store_location", "");
					frappe.model.set_value(cdt, cdn, "location_code", "");
				}
			});
		}
	},
	store_location(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.store_location) {
			frappe.model.set_value(cdt, cdn, "location_code", "");
			return;
		}
		frappe.db
			.get_value("Store Location", row.store_location, ["warehouse", "location_code", "disabled"])
			.then((r) => {
				if (!r.message) {
					return;
				}
				if (cint(r.message.disabled)) {
					frappe.msgprint(__("Store Location {0} is disabled.", [row.store_location]));
					frappe.model.set_value(cdt, cdn, "store_location", "");
					return;
				}
				if (r.message.warehouse && r.message.warehouse !== row.location) {
					frappe.model.set_value(cdt, cdn, "location", r.message.warehouse);
					if (!frm.doc.store) {
						frm.set_value("store", r.message.warehouse);
					}
				}
				frappe.model.set_value(cdt, cdn, "location_code", r.message.location_code);
			});
	},
	lot_id(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.lot_id) {
			return;
		}
		frappe.db
			.get_value("Batch", row.lot_id, ["item", "manufacturing_date", "expiry_date"])
			.then((r) => {
				if (!r.message) {
					return;
				}
				if (r.message.item) {
					frappe.model.set_value(cdt, cdn, "item_code", r.message.item);
				}
				if (!row.manufacturing_date) {
					frappe.model.set_value(cdt, cdn, "manufacturing_date", r.message.manufacturing_date);
				}
				if (!row.expiry_date) {
					frappe.model.set_value(cdt, cdn, "expiry_date", r.message.expiry_date);
				}
			});
	},
});

function _quick_location(frm) {
	const warehouse = frm.doc.store || (frm.doc.items || []).map((r) => r.location).find(Boolean);
	const d = new frappe.ui.Dialog({
		title: __("New Store Location"),
		fields: [
			{
				fieldname: "warehouse",
				fieldtype: "Link",
				label: __("Warehouse"),
				options: "Warehouse",
				reqd: 1,
				default: warehouse,
				get_query: () => ({ filters: { disabled: 0, is_group: 0 } }),
			},
			{ fieldname: "warehouse_code", fieldtype: "Data", label: __("Warehouse Code"), reqd: 1, description: "WH1" },
			{ fieldname: "floor", fieldtype: "Data", label: __("Floor"), description: "F1" },
			{ fieldname: "section", fieldtype: "Data", label: __("Section"), description: "S2" },
			{ fieldname: "rack", fieldtype: "Data", label: __("Rack"), reqd: 1, description: "R4" },
			{ fieldname: "slab", fieldtype: "Data", label: __("Slab"), description: "SL1" },
			{ fieldname: "place", fieldtype: "Data", label: __("Place"), description: "P1" },
			{
				fieldname: "location_type",
				fieldtype: "Select",
				label: __("Location Type"),
				options: "storage\nrejected\nquarantine\ndispatch\nreceiving",
				default: "storage",
			},
		],
		primary_action_label: __("Create"),
		primary_action(values) {
			frappe.call({
				method: "k95_store.store.doctype.store_location.store_location.make_store_location",
				args: values,
				freeze: true,
				callback(r) {
					d.hide();
					frappe.show_alert({
						message: __("Created {0}", [r.message.location_code || r.message.name]),
						indicator: "green",
					});
					if ((frm.doc.items || []).length === 1) {
						const row = frm.doc.items[0];
						frappe.model.set_value(row.doctype, row.name, "location", values.warehouse);
						frappe.model.set_value(row.doctype, row.name, "store_location", r.message.name);
					}
				},
			});
		},
	});
	d.show();
}
