frappe.listview_settings["Batch"] = frappe.listview_settings["Batch"] || {};

(function () {
	const settings = frappe.listview_settings["Batch"];
	const previous = settings.onload;
	settings.onload = function (listview) {
		if (previous) {
			previous(listview);
		}
		listview.page.add_actions_menu_item(__("Download QR Stickers"), () => {
			const names = listview.get_checked_items().map((row) => row.name);
			k95_store.label.download_bulk("Batch", names);
		});
	};
})();
