frappe.listview_settings["Store Location"] = {
	onload(listview) {
		listview.page.add_actions_menu_item(__("Download QR Stickers"), () => {
			const names = listview.get_checked_items().map((row) => row.name);
			k95_store.label.download_bulk("Store Location", names);
		});
	},
};
