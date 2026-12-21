frappe.ui.form.on("BOM", {
	refresh(frm) {
		frm.set_df_property("items", "label", __("Materials"));
		if (frm.fields_dict.items) {
			frm.fields_dict.items.grid.update_docfield_property("custom_material_role", "in_list_view", 1);
			frm.fields_dict.items.grid.update_docfield_property("custom_material_role", "columns", 2);
		}
		if (!frm.is_new()) {
			frm.dashboard.set_headline_alert(
				__("Product BOM. Litres and bottles are for one batch. Each material line is an Ingredient or Packaging."),
				"blue"
			);
		}
	},
});
