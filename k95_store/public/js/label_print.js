frappe.provide("k95_store.label");

k95_store.label.print = function (doctype, name, format) {
	const url =
		"/printview?doctype=" +
		encodeURIComponent(doctype) +
		"&name=" +
		encodeURIComponent(name) +
		"&format=" +
		encodeURIComponent(format) +
		"&no_letterhead=1&_lang=en";
	window.open(url, "_blank");
};

k95_store.label.download_pdf = function (doctype, name, format) {
	const url =
		"/api/method/frappe.utils.print_format.download_pdf?doctype=" +
		encodeURIComponent(doctype) +
		"&name=" +
		encodeURIComponent(name) +
		"&format=" +
		encodeURIComponent(format) +
		"&no_letterhead=1";
	window.open(url, "_blank");
};

k95_store.label.ensure_then = function (method, name, after) {
	frappe.call({
		method: method,
		args: { name },
		freeze: true,
		freeze_message: __("Preparing QR label…"),
		callback() {
			after();
		},
	});
};
