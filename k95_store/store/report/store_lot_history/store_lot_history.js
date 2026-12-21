frappe.query_reports["Store Lot History"] = {
	filters: [
		{ fieldname: "lot_id", label: "Lot", fieldtype: "Link", options: "Batch" },
		{ fieldname: "item_code", label: "Item", fieldtype: "Link", options: "Item" },
		{ fieldname: "warehouse", label: "Warehouse", fieldtype: "Link", options: "Warehouse" },
		{ fieldname: "from_date", label: "From Date", fieldtype: "Date" },
		{ fieldname: "to_date", label: "To Date", fieldtype: "Date" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) {
			return value;
		}
		if (column.fieldname === "in_qty" && data.in_qty) {
			return `<span style="color:#1f7a3a;font-weight:700">${value}</span>`;
		}
		if (column.fieldname === "out_qty" && data.out_qty) {
			return `<span style="color:#b42318;font-weight:700">${value}</span>`;
		}
		if (column.fieldname === "reserve_qty" && data.reserve_qty) {
			return `<span style="color:#b58105;font-weight:700">${value}</span>`;
		}
		return value;
	},
};
