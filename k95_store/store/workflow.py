import frappe


EDIT_ROLES = {
	"Draft": [
		"Guard",
		"Factory Guard",
		"Gate Entry Editor",
		"Gate Security",
		"Store User",
		"Store Manager",
		"System Manager",
	],
	"Pending Verification": [
		"Guard",
		"Factory Guard",
		"Gate Entry Editor",
		"Gate Security",
		"Store User",
		"Store Manager",
		"System Manager",
	],
	"Submitted": [
		"Guard",
		"Factory Guard",
		"Gate Entry Editor",
		"Gate Security",
		"Store User",
		"Store Manager",
		"System Manager",
	],
	"Closed": ["Store Manager", "System Manager"],
	"Cancelled": ["Gate Entry Editor", "Store Manager", "System Manager"],
}

DOCSTATUS = {
	"Draft": "0",
	"Pending Verification": "0",
	"Submitted": "1",
	"Closed": "1",
	"Cancelled": "2",
}

STATE_STYLE = {
	"Draft": "Warning",
	"Pending Verification": "Info",
	"Submitted": "Success",
	"Closed": "Inverse",
	"Cancelled": "Danger",
}

TRANSITIONS = [
	("Draft", "Send for Verification", "Pending Verification", "Guard"),
	("Draft", "Send for Verification", "Pending Verification", "Factory Guard"),
	("Draft", "Send for Verification", "Pending Verification", "Gate Entry Editor"),
	("Draft", "Send for Verification", "Pending Verification", "Gate Security"),
	("Draft", "Send for Verification", "Pending Verification", "Store User"),
	("Draft", "Send for Verification", "Pending Verification", "Store Manager"),
	("Draft", "Send for Verification", "Pending Verification", "System Manager"),
	("Pending Verification", "Send Back", "Draft", "Gate Entry Editor"),
	("Pending Verification", "Send Back", "Draft", "Store Manager"),
	("Pending Verification", "Send Back", "Draft", "System Manager"),
	("Pending Verification", "Submit", "Submitted", "Gate Entry Editor"),
	("Pending Verification", "Submit", "Submitted", "Store Manager"),
	("Pending Verification", "Submit", "Submitted", "System Manager"),
	("Submitted", "Mark Closed", "Closed", "Store Manager", "doc.status != 'CLOSED'"),
	("Submitted", "Mark Closed", "Closed", "System Manager", "doc.status != 'CLOSED'"),
	("Submitted", "Cancel", "Cancelled", "Gate Entry Editor", None),
	("Submitted", "Cancel", "Cancelled", "Store Manager", None),
	("Submitted", "Cancel", "Cancelled", "System Manager", None),
]


def ensure_gate_entry_workflow():
	if not frappe.db.exists("DocType", "Workflow"):
		return
	frappe.clear_cache(doctype="Gate Entry")
	for state, style in STATE_STYLE.items():
		_ensure_named("Workflow State", "workflow_state_name", state, {"style": style})
	for _state, action, _next, _role, *_rest in TRANSITIONS:
		_ensure_named("Workflow Action Master", "workflow_action_name", action)

	workflow_name = "Gate Entry"
	if frappe.db.exists("Workflow", workflow_name):
		doc = frappe.get_doc("Workflow", workflow_name)
	else:
		doc = frappe.new_doc("Workflow")
		doc.workflow_name = workflow_name

	doc.document_type = "Gate Entry"
	doc.is_active = 1
	doc.override_status = 1
	doc.send_email_alert = 0
	doc.workflow_state_field = "workflow_state"
	doc.set("states", [])
	doc.set("transitions", [])
	for state, roles in EDIT_ROLES.items():
		for role in roles:
			if not frappe.db.exists("Role", role):
				continue
			doc.append(
				"states",
				{
					"state": state,
					"doc_status": DOCSTATUS[state],
					"allow_edit": role,
				},
			)
	for state, action, next_state, role, *rest in TRANSITIONS:
		if not frappe.db.exists("Role", role):
			continue
		doc.append(
			"transitions",
			{
				"state": state,
				"action": action,
				"next_state": next_state,
				"allowed": role,
				"allow_self_approval": 1,
				"condition": rest[0] if rest else None,
			},
		)
	doc.save(ignore_permissions=True)


PR_EDIT_ROLES = {
	"GRN Draft": ["Store User", "Store Manager", "System Manager"],
	"Receiving Proof": ["Store User", "Store Manager", "System Manager"],
	"Pending Quality": ["Quality Officer", "Store Manager", "System Manager"],
	"Submitted": ["Store Manager", "System Manager"],
	"Cancelled": ["Store Manager", "System Manager"],
}

PR_DOCSTATUS = {
	"GRN Draft": "0",
	"Receiving Proof": "0",
	"Pending Quality": "0",
	"Submitted": "1",
	"Cancelled": "2",
}

PR_STATE_STYLE = {
	"GRN Draft": "Warning",
	"Receiving Proof": "Info",
	"Pending Quality": "Primary",
	"Submitted": "Success",
	"Cancelled": "Danger",
}

PR_TRANSITIONS = [
	("GRN Draft", "Add Receiving Proof", "Receiving Proof", "Store User", None),
	("GRN Draft", "Add Receiving Proof", "Receiving Proof", "Store Manager", None),
	("GRN Draft", "Add Receiving Proof", "Receiving Proof", "System Manager", None),
	(
		"Receiving Proof",
		"Send for Quality",
		"Pending Quality",
		"Store User",
		"doc.custom_qc_approval_required",
	),
	(
		"Receiving Proof",
		"Send for Quality",
		"Pending Quality",
		"Store Manager",
		"doc.custom_qc_approval_required",
	),
	(
		"Receiving Proof",
		"Send for Quality",
		"Pending Quality",
		"System Manager",
		"doc.custom_qc_approval_required",
	),
	(
		"Receiving Proof",
		"Submit",
		"Submitted",
		"Store User",
		"not doc.custom_qc_approval_required",
	),
	(
		"Receiving Proof",
		"Submit",
		"Submitted",
		"Store Manager",
		"not doc.custom_qc_approval_required",
	),
	(
		"Receiving Proof",
		"Submit",
		"Submitted",
		"System Manager",
		"not doc.custom_qc_approval_required",
	),
	("Pending Quality", "Submit", "Submitted", "Quality Officer", None),
	("Pending Quality", "Submit", "Submitted", "Store Manager", None),
	("Pending Quality", "Submit", "Submitted", "System Manager", None),
	("Submitted", "Cancel", "Cancelled", "Store Manager", None),
	("Submitted", "Cancel", "Cancelled", "System Manager", None),
]


def ensure_purchase_receipt_workflow():
	"""GRN Draft, then receiving proof, then quality only when a line needs it."""
	if not frappe.db.exists("DocType", "Workflow"):
		return
	frappe.clear_cache(doctype="Purchase Receipt")
	for state, style in PR_STATE_STYLE.items():
		_ensure_named("Workflow State", "workflow_state_name", state, {"style": style})
	for _state, action, _next, _role, *_rest in PR_TRANSITIONS:
		_ensure_named("Workflow Action Master", "workflow_action_name", action)

	workflow_name = "Purchase Receipt"
	if frappe.db.exists("Workflow", workflow_name):
		doc = frappe.get_doc("Workflow", workflow_name)
	else:
		doc = frappe.new_doc("Workflow")
		doc.workflow_name = workflow_name

	doc.document_type = "Purchase Receipt"
	doc.is_active = 1
	doc.override_status = 1
	doc.send_email_alert = 0
	doc.workflow_state_field = "workflow_state"
	doc.set("states", [])
	doc.set("transitions", [])
	for state, roles in PR_EDIT_ROLES.items():
		for role in roles:
			if not frappe.db.exists("Role", role):
				continue
			doc.append(
				"states",
				{
					"state": state,
					"doc_status": PR_DOCSTATUS[state],
					"allow_edit": role,
				},
			)
	for state, action, next_state, role, *rest in PR_TRANSITIONS:
		if not frappe.db.exists("Role", role):
			continue
		doc.append(
			"transitions",
			{
				"state": state,
				"action": action,
				"next_state": next_state,
				"allowed": role,
				"allow_self_approval": 1,
				"condition": rest[0] if rest else None,
			},
		)
	doc.save(ignore_permissions=True)


def _ensure_named(doctype, fieldname, value, extra=None):
	if frappe.db.exists(doctype, value):
		return
	data = {"doctype": doctype, fieldname: value}
	if extra:
		data.update(extra)
	frappe.get_doc(data).insert(ignore_permissions=True)
