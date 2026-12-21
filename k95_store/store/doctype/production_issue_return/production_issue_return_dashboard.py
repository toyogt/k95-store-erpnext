from frappe import _


def get_data():
	return {
		"fieldname": "production_issue_return",
		"internal_links": {
			"Store Issue": ["items", "store_issue"],
			"Production Issue Request": "production_issue_request",
		},
		"transactions": [
			{
				"label": _("Issue History"),
				"items": ["Store Issue", "Production Issue Request"],
			}
		],
	}
