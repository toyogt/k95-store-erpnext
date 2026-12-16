frappe.ui.form.on("Store Transfer", {
	refresh(frm) {
		frm.set_query("lot_id", () => ({
			query: "k95_store.store.doctype.store_transfer.store_transfer.lot_query",
		}));
		frm.set_query("from_location", () => {
			const names = (frm._lot_places || []).map((place) => place.warehouse);
			if (!frm.doc.lot_id || !names.length) {
				return { filters: { disabled: 0, is_group: 0 } };
			}
			return { filters: { name: ["in", names], disabled: 0, is_group: 0 } };
		});
		frm.set_query("to_location", () => ({
			filters: { disabled: 0, is_group: 0 },
		}));
		frm.set_query("to_store_location", () => {
			const filters = { disabled: 0 };
			if (frm.doc.to_location) {
				filters.warehouse = frm.doc.to_location;
			}
			return { filters };
		});
		frm.set_query("from_store_location", () => {
			const filters = { disabled: 0 };
			if (frm.doc.from_location) {
				filters.warehouse = frm.doc.from_location;
			}
			return { filters };
		});
	},
	lot_id(frm) {
		if (!frm.doc.lot_id) {
			frm._lot_places = [];
			frm.set_value("item_code", "");
			frm.set_value("item_name", "");
			frm.set_value("from_location", "");
			frm.set_value("from_store_location", "");
			frm.set_value("on_hand_qty", 0);
			frm.set_value("quantity", 0);
			return;
		}
		frappe.call({
			method: "k95_store.store.doctype.store_transfer.store_transfer.lot_stock",
			args: { lot_id: frm.doc.lot_id },
			freeze: true,
			callback(r) {
				const data = r.message || {};
				frm._lot_places = data.places || [];
				frm.set_value("item_code", data.item_code || "");
				frm.set_value("item_name", data.item_name || "");
				if (!frm._lot_places.length) {
					frappe.msgprint(__("This lot has no quantity outside Receiving."));
					frm.set_value("from_location", "");
					frm.set_value("from_store_location", "");
					frm.set_value("on_hand_qty", 0);
					frm.set_value("quantity", 0);
					return;
				}
				_apply_place(frm, frm._lot_places[0]);
				if (frm._lot_places.length > 1) {
					frappe.show_alert({
						message: __("This lot is in more than one warehouse. Change From Warehouse to pick another."),
						indicator: "blue",
					});
				}
			},
		});
	},
	from_location(frm) {
		const place = (frm._lot_places || []).find((row) => row.warehouse === frm.doc.from_location);
		if (place) {
			_apply_place(frm, place);
		}
		if (frm.doc.to_store_location) {
			frappe.db.get_value("Store Location", frm.doc.to_store_location, "warehouse").then((r) => {
				if (r.message && r.message.warehouse && r.message.warehouse !== frm.doc.to_location) {
					frm.set_value("to_store_location", "");
				}
			});
		}
	},
	to_location(frm) {
		if (!frm.doc.to_store_location) {
			return;
		}
		frappe.db.get_value("Store Location", frm.doc.to_store_location, "warehouse").then((r) => {
			if (r.message && r.message.warehouse !== frm.doc.to_location) {
				frm.set_value("to_store_location", "");
			}
		});
	},
});

function _apply_place(frm, place) {
	frm.set_value("from_location", place.warehouse);
	frm.set_value("from_store_location", place.store_location || "");
	frm.set_value("on_hand_qty", place.qty);
	frm.set_value("quantity", place.qty);
}
