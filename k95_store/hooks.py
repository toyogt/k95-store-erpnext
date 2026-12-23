app_name = "k95_store"
app_title = "Store"
app_publisher = "K95 Foods Private Limited"
app_description = "Factory store inventory on native ERPNext stock"
app_email = "erpnextapi@gmail.com"
app_license = "mit"

required_apps = ["erpnext"]

doctype_list_js = {
	"Batch": "public/js/batch_list.js",
}

app_include_js = [
	"/assets/k95_store/js/gate_entry.js?v=20261212c",
	"/assets/k95_store/js/purchase_receipt.js?v=20261214a",
	"/assets/k95_store/js/item.js?v=20261127a",
	"/assets/k95_store/js/label_print.js?v=20261221e",
	"/assets/k95_store/js/batch.js?v=20261221a",
	"/assets/k95_store/js/warehouse.js?v=20261127a",
	"/assets/k95_store/js/bom.js?v=20261219a",
]

after_install = "k95_store.setup.after_install"
before_migrate = "k95_store.setup.before_migrate"
after_migrate = "k95_store.setup.after_migrate"

scheduler_events = {
	"daily": [
		"k95_store.store.doctype.store_settings.store_settings.renew_master_qr",
	],
}

override_doctype_class = {
	"Quality Inspection": "k95_store.inbound.qc.K95QualityInspection",
	"Purchase Receipt": "k95_store.inbound.grn.K95PurchaseReceipt",
	"Workflow": "k95_store.store.workflow.K95Workflow",
}

doc_events = {
	"Quality Inspection": {
		"validate": "k95_store.inbound.qc.link_quality_inspection",
		"on_submit": "k95_store.inbound.qc.on_submit_quality_inspection",
	},
	"Purchase Receipt": {
		"before_validate": "k95_store.inbound.grn.before_validate_purchase_receipt",
		"validate": [
			"k95_store.inbound.grn.validate_purchase_receipt",
			"k95_store.inbound.qc.attach_gate_quality_inspections",
		],
		"before_submit": "k95_store.inbound.grn.before_submit_purchase_receipt",
		"on_submit": "k95_store.inbound.grn.on_submit_purchase_receipt",
		"on_cancel": "k95_store.inbound.grn.on_cancel_purchase_receipt",
	},
	"Stock Entry": {
		"validate": "k95_store.stock.utils.validate_stock_entry",
		"on_submit": "k95_store.stock.lots.on_stock_voucher_submit",
		"on_cancel": "k95_store.stock.lots.on_stock_voucher_cancel",
	},
	"Stock Reconciliation": {
		"on_submit": "k95_store.stock.lots.on_stock_voucher_submit",
		"on_cancel": "k95_store.stock.lots.on_stock_voucher_cancel",
	},
	"Batch": {
		"validate": "k95_store.stock.lots.validate_batch",
		"after_insert": "k95_store.stock.lots.after_save_batch",
		"on_update": "k95_store.stock.lots.after_save_batch",
	},
	"Item": {
		"validate": "k95_store.masters.item.validate_item",
	},
	"Workflow": {
		"before_validate": "k95_store.store.workflow.ensure_workflow_names",
	},
	"Warehouse": {
		"validate": "k95_store.stock.locations.validate_warehouse",
	},
}

website_route_rules = [
	{"from_route": "/gate-entry", "to_route": "gate-entry"},
]

override_doctype_dashboards = {
	"Purchase Receipt": ["k95_store.inbound.grn_bridge.get_purchase_receipt_dashboard"],
}

jinja = {
	"methods": [
		"k95_store.outbound.print_helpers.pick_rows_for_request",
		"k95_store.outbound.print_helpers.issue_rows",
		"k95_store.outbound.print_helpers.request_material_rows",
		"k95_store.outbound.print_helpers.request_header",
		"k95_store.outbound.print_helpers.issue_header",
	],
}
