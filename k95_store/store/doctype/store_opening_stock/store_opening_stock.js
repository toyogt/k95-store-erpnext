frappe.ui.form.on("Store Opening Stock", {
	refresh(frm) {
		frm.set_query("location", () => ({
			filters: { disabled: 0, is_group: 0 },
		}));
		frm.set_query("store_location", () => {
			const filters = { disabled: 0 };
			if (frm.doc.location) {
				filters.warehouse = frm.doc.location;
			}
			return { filters };
		});
		frm.set_query("supplier", () => ({
			filters: { disabled: 0 },
		}));
		if (frm.doc.docstatus === 0) {
			frm.add_custom_button(__("New Store Location"), () => _quick_location(frm), __("Store"));
		}
		_preview_lot(frm);
	},
	item_code(frm) {
		_preview_lot(frm);
	},
	auto_create_lot(frm) {
		_preview_lot(frm);
	},
	lot_source(frm) {
		_preview_lot(frm);
	},
	lot_id(frm) {
		_preview_lot(frm);
	},
	location(frm) {
		if (!frm.doc.store_location) {
			return;
		}
		frappe.db.get_value("Store Location", frm.doc.store_location, "warehouse").then((r) => {
			if (r.message && r.message.warehouse && r.message.warehouse !== frm.doc.location) {
				frm.set_value("store_location", "");
				frm.set_value("location_code", "");
			}
		});
	},
	store_location(frm) {
		if (!frm.doc.store_location) {
			frm.set_value("location_code", "");
			return;
		}
		frappe.db
			.get_value("Store Location", frm.doc.store_location, ["warehouse", "location_code", "disabled"])
			.then((r) => {
				if (!r.message) {
					return;
				}
				if (cint(r.message.disabled)) {
					frappe.msgprint(__("Location {0} is disabled.", [frm.doc.store_location]));
					frm.set_value("store_location", "");
					return;
				}
				if (r.message.warehouse && r.message.warehouse !== frm.doc.location) {
					frm.set_value("location", r.message.warehouse);
				}
				frm.set_value("location_code", r.message.location_code);
			});
	},
});

function _preview_lot(frm) {
	if (frm.doc.docstatus !== 0 || !frm.doc.auto_create_lot || frm.doc.lot_id || !frm.doc.item_code) {
		if (frm.doc.lot_preview) {
			frm.doc.lot_preview = "";
			frm.refresh_field("lot_preview");
		}
		return;
	}
	frappe.call({
		method: "k95_store.store.doctype.store_opening_stock.store_opening_stock.preview_lot_id",
		args: {
			item_code: frm.doc.item_code,
			lot_source: frm.doc.lot_source || "Item Name",
		},
		callback(r) {
			if (frm.doc.lot_id || !frm.doc.auto_create_lot) {
				return;
			}
			frm.doc.lot_preview = r.message || "";
			frm.refresh_field("lot_preview");
		},
	});
}

function _quick_location(frm) {
	const d = new frappe.ui.Dialog({
		title: __("New Store Location"),
		fields: [
			{
				fieldname: "warehouse",
				fieldtype: "Link",
				label: __("Warehouse"),
				options: "Warehouse",
				reqd: 1,
				default: frm.doc.location,
				get_query: () => ({ filters: { disabled: 0, is_group: 0 } }),
			},
			{ fieldname: "warehouse_code", fieldtype: "Data", label: __("Warehouse Code"), reqd: 1, description: "WH1" },
			{ fieldname: "floor", fieldtype: "Data", label: __("Floor"), description: "F1" },
			{ fieldname: "section", fieldtype: "Data", label: __("Section"), description: "S1" },
			{ fieldname: "rack", fieldtype: "Data", label: __("Rack"), reqd: 1, description: "R1" },
			{ fieldname: "slab", fieldtype: "Data", label: __("Slab") },
			{ fieldname: "place", fieldtype: "Data", label: __("Place") },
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
					frm.set_value("location", values.warehouse);
					frm.set_value("store_location", r.message.name);
					frm.set_value("location_code", r.message.location_code || r.message.name);
				},
			});
		},
	});
	d.show();
}
