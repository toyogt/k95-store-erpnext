import frappe
from frappe.workflow.doctype.workflow.workflow import Workflow


class K95Workflow(Workflow):
	"""Create a renamed action or state before the link check."""

	def _validate_links(self):
		ensure_workflow_names(self)
		return super()._validate_links()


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
	("Receiving Proof", "Submit", "Submitted", "Store User", None),
	("Receiving Proof", "Submit", "Submitted", "Store Manager", None),
	("Receiving Proof", "Submit", "Submitted", "System Manager", None),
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


PRR_EDIT_ROLES = {
	"Draft": ["Store User", "Store Manager", "System Manager"],
	"Pending Verification": ["Store Manager", "System Manager"],
	"Submitted": ["Accounts User", "Accounts Manager", "Store Manager", "System Manager"],
}

PRR_DOCSTATUS = {
	"Draft": "0",
	"Pending Verification": "0",
	"Submitted": "1",
}

PRR_STATE_STYLE = {
	"Draft": "Warning",
	"Pending Verification": "Info",
	"Submitted": "Success",
}

PRR_TRANSITIONS = [
	("Draft", "Send for Verification", "Pending Verification", "Store User"),
	("Draft", "Send for Verification", "Pending Verification", "Store Manager"),
	("Draft", "Send for Verification", "Pending Verification", "System Manager"),
	("Pending Verification", "Send Back", "Draft", "Store Manager"),
	("Pending Verification", "Send Back", "Draft", "System Manager"),
	("Pending Verification", "Submit", "Submitted", "Store Manager"),
	("Pending Verification", "Submit", "Submitted", "System Manager"),
]


def ensure_purchase_return_request_workflow():
	"""Store drafts the request, a manager verifies it, then Accounts creates the return."""
	if not frappe.db.exists("DocType", "Workflow"):
		return
	if not frappe.db.exists("DocType", "Purchase Return Request"):
		return
	_map_return_request_states()
	frappe.clear_cache(doctype="Purchase Return Request")
	for state, style in PRR_STATE_STYLE.items():
		_ensure_named("Workflow State", "workflow_state_name", state, {"style": style})
	for _state, action, _next, _role in PRR_TRANSITIONS:
		_ensure_named("Workflow Action Master", "workflow_action_name", action)

	workflow_name = "Purchase Return Request"
	if frappe.db.exists("Workflow", workflow_name):
		doc = frappe.get_doc("Workflow", workflow_name)
	else:
		doc = frappe.new_doc("Workflow")
		doc.workflow_name = workflow_name

	doc.document_type = "Purchase Return Request"
	doc.is_active = 1
	doc.override_status = 0
	doc.send_email_alert = 0
	doc.workflow_state_field = "workflow_state"
	doc.set("states", [])
	doc.set("transitions", [])
	for state, roles in PRR_EDIT_ROLES.items():
		for role in roles:
			if not frappe.db.exists("Role", role):
				continue
			doc.append(
				"states",
				{
					"state": state,
					"doc_status": PRR_DOCSTATUS[state],
					"allow_edit": role,
				},
			)
	for state, action, next_state, role in PRR_TRANSITIONS:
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
			},
		)
	doc.save(ignore_permissions=True)


OPEN_EDIT_ROLES = {
	"Draft": ["Store User", "Store Manager", "System Manager"],
	"Posted": ["Store Manager", "System Manager"],
	"Cancelled": ["Store Manager", "System Manager"],
}

OPEN_DOCSTATUS = {
	"Draft": "0",
	"Posted": "1",
	"Cancelled": "2",
}

OPEN_STATE_STYLE = {
	"Draft": "Warning",
	"Posted": "Success",
	"Cancelled": "Danger",
}

OPEN_TRANSITIONS = [
	("Draft", "Submit", "Posted", "Store User"),
	("Draft", "Submit", "Posted", "Store Manager"),
	("Draft", "Submit", "Posted", "System Manager"),
	("Posted", "Cancel", "Cancelled", "Store Manager"),
	("Posted", "Cancel", "Cancelled", "System Manager"),
]


def ensure_opening_stock_workflow():
	"""Draft until submit posts the stock. Status on the form is this workflow state."""
	if not frappe.db.exists("DocType", "Workflow"):
		return
	if not frappe.db.exists("DocType", "Store Opening Stock"):
		return
	frappe.clear_cache(doctype="Store Opening Stock")
	for state, style in OPEN_STATE_STYLE.items():
		_ensure_named("Workflow State", "workflow_state_name", state, {"style": style})
	for _state, action, _next, _role in OPEN_TRANSITIONS:
		_ensure_named("Workflow Action Master", "workflow_action_name", action)

	workflow_name = "Store Opening Stock"
	if frappe.db.exists("Workflow", workflow_name):
		doc = frappe.get_doc("Workflow", workflow_name)
	else:
		doc = frappe.new_doc("Workflow")
		doc.workflow_name = workflow_name

	doc.document_type = "Store Opening Stock"
	doc.is_active = 1
	doc.override_status = 1
	doc.send_email_alert = 0
	doc.workflow_state_field = "workflow_state"
	doc.set("states", [])
	doc.set("transitions", [])
	for state, roles in OPEN_EDIT_ROLES.items():
		for role in roles:
			if not frappe.db.exists("Role", role):
				continue
			doc.append(
				"states",
				{
					"state": state,
					"doc_status": OPEN_DOCSTATUS[state],
					"allow_edit": role,
				},
			)
	for state, action, next_state, role in OPEN_TRANSITIONS:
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
			},
		)
	doc.save(ignore_permissions=True)
	_map_opening_stock_states()


PIR_EDIT_ROLES = {
	"Draft": ["Production Requester", "Store Manager", "System Manager"],
	"Submitted": ["Store User", "Store Manager", "System Manager"],
	"Accepted": ["Store User", "Store Manager", "System Manager"],
	"Picking": ["Store User", "Store Manager", "System Manager"],
	"Packed": ["Store User", "Store Manager", "System Manager"],
	"Quality Review": ["Quality Officer", "Recipe Quality Approver", "System Manager"],
	"Approved": ["Store User", "Store Manager", "System Manager"],
	"Partially Issued": ["Store User", "Store Manager", "System Manager"],
	"Issued": ["Store Manager", "System Manager"],
	"Closed": ["Store Manager", "System Manager"],
	"Cancelled": ["Store Manager", "System Manager"],
}

PIR_STATE_STYLE = {
	"Draft": "Warning",
	"Submitted": "Info",
	"Accepted": "Info",
	"Picking": "Warning",
	"Packed": "Primary",
	"Quality Review": "Info",
	"Approved": "Success",
	"Partially Issued": "Warning",
	"Issued": "Success",
	"Closed": "Inverse",
	"Cancelled": "Danger",
}

PIR_TRANSITIONS = [
	("Draft", "Submit", "Submitted", "Production Requester", None),
	("Draft", "Submit", "Submitted", "Store Manager", None),
	("Draft", "Submit", "Submitted", "System Manager", None),
	("Draft", "Cancel", "Cancelled", "Store Manager", None),
	("Draft", "Cancel", "Cancelled", "System Manager", None),
	("Submitted", "Accept", "Accepted", "Store User", None),
	("Submitted", "Accept", "Accepted", "Store Manager", None),
	("Submitted", "Accept", "Accepted", "System Manager", None),
	("Submitted", "Send Back", "Draft", "Store Manager", None),
	("Submitted", "Send Back", "Draft", "System Manager", None),
	("Submitted", "Cancel", "Cancelled", "Store Manager", None),
	("Submitted", "Cancel", "Cancelled", "System Manager", None),
	("Accepted", "Start Picking", "Picking", "Store User", None),
	("Accepted", "Start Picking", "Picking", "Store Manager", None),
	("Accepted", "Start Picking", "Picking", "System Manager", None),
	("Accepted", "Cancel", "Cancelled", "Store Manager", None),
	("Accepted", "Cancel", "Cancelled", "System Manager", None),
	("Picking", "Confirm Packing", "Packed", "Store User", None),
	("Picking", "Confirm Packing", "Packed", "Store Manager", None),
	("Picking", "Confirm Packing", "Packed", "System Manager", None),
	("Picking", "Cancel", "Cancelled", "Store Manager", None),
	("Picking", "Cancel", "Cancelled", "System Manager", None),
	("Packed", "Send for Quality Check", "Quality Review", "Store User", None),
	("Packed", "Send for Quality Check", "Quality Review", "Store Manager", None),
	("Packed", "Send for Quality Check", "Quality Review", "System Manager", None),
	("Packed", "Cancel", "Cancelled", "Store Manager", None),
	("Packed", "Cancel", "Cancelled", "System Manager", None),
	("Quality Review", "Approve", "Approved", "Quality Officer", None),
	("Quality Review", "Approve", "Approved", "Recipe Quality Approver", None),
	("Quality Review", "Approve", "Approved", "System Manager", None),
	("Quality Review", "Send Back", "Picking", "Quality Officer", None),
	("Quality Review", "Send Back", "Picking", "Recipe Quality Approver", None),
	("Quality Review", "Send Back", "Picking", "System Manager", None),
	("Approved", "Issue", "Issued", "Store User", "not doc.will_partial"),
	("Approved", "Issue", "Issued", "Store Manager", "not doc.will_partial"),
	("Approved", "Issue", "Issued", "System Manager", "not doc.will_partial"),
	("Approved", "Issue", "Partially Issued", "Store Manager", "doc.will_partial"),
	("Approved", "Issue", "Partially Issued", "System Manager", "doc.will_partial"),
	("Partially Issued", "Issue Again", "Picking", "Store User", None),
	("Partially Issued", "Issue Again", "Picking", "Store Manager", None),
	("Partially Issued", "Issue Again", "Picking", "System Manager", None),
	("Partially Issued", "Close", "Closed", "Store Manager", "doc.close_remarks"),
	("Partially Issued", "Close", "Closed", "System Manager", "doc.close_remarks"),
	("Issued", "Close", "Closed", "Store Manager", "doc.close_remarks"),
	("Issued", "Close", "Closed", "System Manager", "doc.close_remarks"),
]


def ensure_production_issue_workflow():
	"""Requester submits, store accepts and picks, quality approves, store issues."""
	if not frappe.db.exists("DocType", "Workflow"):
		return
	if not frappe.db.exists("DocType", "Production Issue Request"):
		return
	if not frappe.get_meta("Production Issue Request").has_field("workflow_state"):
		return
	frappe.clear_cache(doctype="Production Issue Request")
	for state, style in PIR_STATE_STYLE.items():
		_ensure_named("Workflow State", "workflow_state_name", state, {"style": style})
	for _state, action, _next, _role, *_rest in PIR_TRANSITIONS:
		_ensure_named("Workflow Action Master", "workflow_action_name", action)

	workflow_name = "Production Issue Request"
	kept_actions = {}
	if frappe.db.exists("Workflow", workflow_name):
		doc = frappe.get_doc("Workflow", workflow_name)
		for row in doc.transitions:
			kept_actions[(row.state, row.next_state, row.allowed)] = row.action
	else:
		doc = frappe.new_doc("Workflow")
		doc.workflow_name = workflow_name

	doc.document_type = "Production Issue Request"
	doc.is_active = 1
	doc.override_status = 1
	doc.send_email_alert = 0
	doc.workflow_state_field = "workflow_state"
	doc.set("states", [])
	doc.set("transitions", [])
	for state, roles in PIR_EDIT_ROLES.items():
		for role in roles:
			if not frappe.db.exists("Role", role):
				continue
			doc.append(
				"states",
				{
					"state": state,
					"doc_status": "0",
					"allow_edit": role,
				},
			)
	for state, action, next_state, role, condition in PIR_TRANSITIONS:
		if not frappe.db.exists("Role", role):
			continue
		action = kept_actions.get((state, next_state, role)) or action
		_ensure_named("Workflow Action Master", "workflow_action_name", action)
		doc.append(
			"transitions",
			{
				"state": state,
				"action": action,
				"next_state": next_state,
				"allowed": role,
				"allow_self_approval": 1,
				"condition": condition,
			},
		)
	doc.save(ignore_permissions=True)
	_rename_production_issue_states()
	_map_production_issue_states()


def _rename_production_issue_states():
	"""Move open requests onto the standard workflow words."""
	if not frappe.db.has_column("Production Issue Request", "workflow_state"):
		return
	renames = {
		"With Store": "Submitted",
		"With Quality": "Quality Review",
		"Partially Issue": "Partially Issued",
		"Pick Confirmed": "Packed",
	}
	for old, new in renames.items():
		frappe.db.sql(
			"update `tabProduction Issue Request` set workflow_state=%s where workflow_state=%s",
			(new, old),
		)
	if frappe.db.has_column("Production Issue Request Item", "line_status"):
		frappe.db.sql(
			"update `tabProduction Issue Request Item` set line_status='Partially Issued' where line_status='Partially Issue'"
		)
	quality = {
		"NOT_ASSIGNED": "Not Assigned",
		"PENDING": "Pending",
		"APPROVED": "Approved",
		"REJECTED_REPICK": "Sent Back",
		"REJECTED_PRODUCTION": "Rejected",
	}
	for old, new in quality.items():
		frappe.db.sql(
			"update `tabProduction Issue Request` set quality_status=%s where quality_status=%s",
			(new, old),
		)


def _map_production_issue_states():
	"""This request is not submittable, so a new workflow would mark every row Draft."""
	if not frappe.db.has_column("Production Issue Request", "workflow_state"):
		return
	frappe.db.sql(
		"""
		update `tabProduction Issue Request`
		set workflow_state = case
			when status in ('cancelled', 'deleted') then 'Cancelled'
			when status in ('issued', 'closed') then 'Issued'
			when status = 'picking_done' then 'Packed'
			when status = 'partially_issued' then 'Partially Issued'
			when status = 'picking' then 'Picking'
			when status = 'accepted' then 'Accepted'
			when status = 'sent_to_store' then 'Submitted'
			else 'Draft'
		end
		where ifnull(workflow_state, '') in ('', 'Draft')
			and ifnull(status, 'draft') not in ('draft', 'open', '', 'corrected')
		"""
	)


SETTINGS_ROLES = {
	"Draft": ["Store Manager", "System Manager"],
	"Active": ["Store Manager", "System Manager"],
}

SETTINGS_TRANSITIONS = [
	("Draft", "Activate", "Active", "Store Manager"),
	("Draft", "Activate", "Active", "System Manager"),
	("Active", "Revise", "Draft", "Store Manager"),
	("Active", "Revise", "Draft", "System Manager"),
]


def ensure_store_settings_workflow():
	"""Draft edits stay off the floor until Activate. Revise returns to the last active copy."""
	if not frappe.db.exists("DocType", "Workflow"):
		return
	if not frappe.db.exists("DocType", "Store Settings"):
		return
	if not frappe.get_meta("Store Settings").has_field("workflow_state"):
		return
	# A Single has no table. Workflow still updates tabStore Settings on save.
	if not frappe.db.table_exists("Store Settings"):
		frappe.db.sql_ddl(
			"""create table `tabStore Settings` (
				`name` varchar(140) not null primary key,
				`workflow_state` varchar(140),
				`docstatus` int not null default 0
			) ENGINE=InnoDB"""
		)
	frappe.clear_cache(doctype="Store Settings")
	for state, style in {"Draft": "Warning", "Active": "Success"}.items():
		_ensure_named("Workflow State", "workflow_state_name", state, {"style": style})
	for _state, action, _next, _role in SETTINGS_TRANSITIONS:
		_ensure_named("Workflow Action Master", "workflow_action_name", action)

	workflow_name = "Store Settings"
	if frappe.db.exists("Workflow", workflow_name):
		doc = frappe.get_doc("Workflow", workflow_name)
	else:
		doc = frappe.new_doc("Workflow")
		doc.workflow_name = workflow_name
	doc.document_type = "Store Settings"
	doc.is_active = 1
	doc.override_status = 1
	doc.send_email_alert = 0
	doc.workflow_state_field = "workflow_state"
	doc.set("states", [])
	doc.set("transitions", [])
	for state, roles in SETTINGS_ROLES.items():
		for role in roles:
			if not frappe.db.exists("Role", role):
				continue
			doc.append("states", {"state": state, "doc_status": "0", "allow_edit": role})
	for state, action, next_state, role in SETTINGS_TRANSITIONS:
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
			},
		)
	doc.save(ignore_permissions=True)
	if frappe.db.exists("DocType", "Store Settings"):
		state = frappe.db.get_single_value("Store Settings", "workflow_state")
		snapshot = frappe.db.get_single_value("Store Settings", "active_snapshot")
		if not state:
			frappe.db.set_single_value("Store Settings", "workflow_state", "Active")
		if not snapshot:
			from k95_store.store.doctype.store_settings.store_settings import _snapshot_json

			settings = frappe.get_single("Store Settings")
			frappe.db.set_value(
				"Store Settings",
				"Store Settings",
				"active_snapshot",
				_snapshot_json(settings),
				update_modified=False,
			)


def _map_opening_stock_states():
	if not frappe.db.has_column("Store Opening Stock", "workflow_state"):
		return
	frappe.db.sql(
		"""
		update `tabStore Opening Stock`
		set workflow_state = case
			when docstatus = 2 then 'Cancelled'
			when docstatus = 1 then 'Posted'
			else 'Draft'
		end
		where ifnull(workflow_state, '') = ''
		"""
	)


def _map_return_request_states():
	"""Fill workflow state on open drafts. Issued rows stay as they are and are not submitted."""
	if not frappe.db.has_column("Purchase Return Request", "workflow_state"):
		return
	frappe.db.sql(
		"""
		update `tabPurchase Return Request`
		set workflow_state = 'Draft'
		where ifnull(workflow_state, '') = ''
			and docstatus = 0
			and ifnull(status, 'Draft') in ('Draft', '')
		"""
	)


def ensure_production_issue_return_workflow():
	"""Store asks to return issued material. The Store Manager approves before stock moves."""
	if not frappe.db.exists("DocType", "Workflow"):
		return
	if not frappe.db.exists("DocType", "Production Issue Return"):
		return
	if not frappe.get_meta("Production Issue Return").has_field("workflow_state"):
		return
	frappe.clear_cache(doctype="Production Issue Return")
	states = {
		"Draft": (["Store User", "Store Manager", "System Manager"], "Warning"),
		"Waiting for Manager Approval": (["Store Manager", "System Manager"], "Info"),
		"Returned": (["Store Manager", "System Manager"], "Success"),
	}
	for state, (_roles, style) in states.items():
		_ensure_named("Workflow State", "workflow_state_name", state, {"style": style})
	for action in ("Submit Return", "Approve Return", "Send Back"):
		_ensure_named("Workflow Action Master", "workflow_action_name", action)

	workflow_name = "Production Issue Return"
	if frappe.db.exists("Workflow", workflow_name):
		doc = frappe.get_doc("Workflow", workflow_name)
	else:
		doc = frappe.new_doc("Workflow")
		doc.workflow_name = workflow_name
	doc.document_type = "Production Issue Return"
	doc.is_active = 1
	doc.override_status = 1
	doc.send_email_alert = 0
	doc.workflow_state_field = "workflow_state"
	doc.set("states", [])
	doc.set("transitions", [])
	for state, (roles, _style) in states.items():
		for role in roles:
			if not frappe.db.exists("Role", role):
				continue
			doc.append("states", {"state": state, "doc_status": "0", "allow_edit": role})
	transitions = [
		("Draft", "Submit Return", "Waiting for Manager Approval", "Store User"),
		("Draft", "Submit Return", "Waiting for Manager Approval", "Store Manager"),
		("Draft", "Submit Return", "Waiting for Manager Approval", "System Manager"),
		("Waiting for Manager Approval", "Approve Return", "Returned", "Store Manager"),
		("Waiting for Manager Approval", "Approve Return", "Returned", "System Manager"),
		("Waiting for Manager Approval", "Send Back", "Draft", "Store Manager"),
		("Waiting for Manager Approval", "Send Back", "Draft", "System Manager"),
	]
	for state, action, next_state, role in transitions:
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
			},
		)
	doc.save(ignore_permissions=True)


def ensure_workflow_names(doc, method=None):
	"""Create a missing action or state before the workflow save checks the links."""
	for row in doc.get("states") or []:
		state = (row.state or "").strip()
		if state:
			_ensure_named("Workflow State", "workflow_state_name", state)
	for row in doc.get("transitions") or []:
		action = (row.action or "").strip()
		if action:
			_ensure_named("Workflow Action Master", "workflow_action_name", action)
		for state in ((row.state or "").strip(), (row.next_state or "").strip()):
			if state:
				_ensure_named("Workflow State", "workflow_state_name", state)


def _ensure_named(doctype, fieldname, value, extra=None):
	if frappe.db.exists(doctype, value):
		return
	data = {"doctype": doctype, fieldname: value}
	if extra:
		data.update(extra)
	frappe.get_doc(data).insert(ignore_permissions=True)
