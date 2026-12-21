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

k95_store.label.download_bulk = function (doctype, names) {
	k95_store.label._bulk_pdf(doctype, names, "download");
};

k95_store.label.print_bulk = function (doctype, names) {
	const clean = (names || []).filter(Boolean);
	if (clean.length === 1) {
		const format = doctype === "Batch" ? "Lot Label" : "Store Location Label";
		const method =
			doctype === "Batch"
				? "k95_store.stock.qr.regenerate_lot_qr"
				: "k95_store.stock.qr.regenerate_store_location_qr";
		k95_store.label.ensure_then(method, clean[0], () => {
			k95_store.label.print(doctype, clean[0], format);
		});
		return;
	}
	k95_store.label._bulk_pdf(doctype, names, "print");
};

k95_store.label._bulk_pdf = function (doctype, names, mode) {
	const clean = (names || []).filter(Boolean);
	if (!clean.length) {
		frappe.msgprint(__("Select at least one row."));
		return;
	}
	frappe.dom.freeze(__("Preparing QR stickers…"));
	fetch("/api/method/k95_store.stock.qr.download_bulk_qr", {
		method: "POST",
		headers: {
			"X-Frappe-CSRF-Token": frappe.csrf_token,
			"Content-Type": "application/x-www-form-urlencoded",
		},
		body: new URLSearchParams({
			doctype: doctype,
			names: JSON.stringify(clean),
		}),
	})
		.then(async (response) => {
			if (!response.ok) {
				throw new Error(await response.text());
			}
			return response.blob();
		})
		.then((blob) => {
			const url = URL.createObjectURL(blob);
			if (mode === "print") {
				const sheet = window.open("", "_blank");
				if (sheet) {
					sheet.location = url;
				} else {
					window.open(url, "_blank");
				}
				return;
			}
			const link = document.createElement("a");
			link.href = url;
			link.download = doctype === "Batch" ? "lot-qr-stickers.pdf" : "location-qr-stickers.pdf";
			document.body.appendChild(link);
			link.click();
			link.remove();
			URL.revokeObjectURL(url);
		})
		.catch(() => {
			frappe.msgprint(__("Could not download the QR stickers."));
		})
		.finally(() => {
			frappe.dom.unfreeze();
		});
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
