# Gate Entry

Arrival record. Submitting it does not receive stock. Stock starts only when a Purchase Receipt (GRN) linked to this gate is submitted.

Naming: `GE-.YYYY.-.#####`. Example: `GE-2026-00004`.

## Status

Status is read-only. Nobody types it.

| Status | Meaning |
|---|---|
| OPEN | This arrival can still be received. |
| CLOSED | Receiving is finished. |

It becomes CLOSED in either of these ways:

- A non-return GRN linked to this gate is submitted. No reason is stored.
- After the gate is submitted, Actions → **Mark Closed**. Store Manager or System Manager only. A reason is required and is saved in Close Reason.

Workflow states are separate from Status. Workflow is Draft → Pending Verification → Submitted, and from Submitted the actions are Mark Closed and Cancel. What each action is for is in [Purchase, gate, and asset workflows](../../purchase_gate_workflows.md).

| Workflow state | Document state |
|---|---|
| Draft | Draft |
| Pending Verification | Draft |
| Submitted | Submitted |
| Closed | Still submitted. Status is CLOSED. |
| Cancelled | Cancelled |

## Arrival Type

Options: **PO**, **Invoice**, **LOCAL**, **RETURN**, **COURIER**.

LOCAL does not require an invoice photo. Every other arrival type does.

## Transport

Options: vehicle, courier, on foot.

For vehicle, these are required:

- Vehicle number
- Driver mobile: 10 digits, starting 6, 7, 8, or 9
- At least one vehicle photo

Material photo is always required.

Vehicle and material photos are stored at half width and half height. Invoice photos are not compressed.

## Who does what

| Action | Who |
|---|---|
| Send for Verification | Guard, Factory Guard, Gate Entry Editor, Gate Security, Store User, Store Manager, System Manager |
| Send Back, Submit | Gate Entry Editor, Store Manager, System Manager |
| Mark Closed | Store Manager, System Manager, and only while Status is OPEN |
| Cancel from the workflow | Gate Entry Editor, Store Manager, System Manager |

Create GRN is the first button, in front of Actions (Mark Closed and Cancel). It is available while the gate is not cancelled and Status is not CLOSED, for System Manager, Administrator, Store Manager, Store User, and Gate Entry Editor. The gate must have a Supplier link. A party name alone is not enough.

Create QC Inspection shows on a submitted, open gate for anyone who can create a Quality Inspection. It is not tied to a role name. It opens a new Quality Inspection with this gate entry already filled. The item is chosen on that page, including an item already in stock. The GRN cannot be submitted for a QC item until an Accepted inspection exists for the gate or the GRN. Submitting the GRN then writes the GRN onto the inspection.

The header is Purchase Order and one Material Request link. Photos sit under that header. Invoice Number and Invoice Date are not on the gate. The typed PO Number stays hidden. Material Request is one link to a submitted Purchase material request.

Print uses the standard print icon only. The extra Print button is gone. The print is a bordered goods document: company, gate number, supplier, purchase order, material request, and the three photo groups. It does not show an invoice number or invoice date.

## Scenarios

**A vehicle arrives against a purchase order.**  
Arrival Type PO, transport vehicle, supplier selected, photos taken, then Send for Verification and Submit. Status stays OPEN. Stock is unchanged.

**The invoice seller is not the transporter.**  
The gate supplier can be the transporter (for example Delhivery). The GRN supplier can be the seller on the tax invoice. The gate is not rewritten to match the invoice.

**A purchase material request is known at the gate.**  
Set the Material Request link. It has to be a submitted Purchase request. The Purchase Order link stays for the order itself. A typed PO number is not asked for on the gate.

**Create GRN is clicked.**  
If a draft or submitted GRN already points at this gate, that GRN opens. A second one is not created. If Status is CLOSED and there is no such GRN, creation is refused.

**The GRN is submitted.**  
Status becomes CLOSED. Workflow can still say Submitted. Mark Closed is hidden because Status is already CLOSED.

**That GRN is cancelled, and it was the only submitted GRN.**  
Status returns to OPEN, unless Close Reason is filled. A Store Manager close is not undone by cancelling a GRN. Create GRN can then start a new draft. The cancelled GRN remains linked and is ignored.

**Putaway already moved the stock out of Receiving.**  
The gate rule would reopen the gate, but ERPNext can refuse to cancel the GRN until the quantity is back in the receiving warehouse.

**Someone tries to delete a closed gate, or a gate that has a submitted GRN.**  
Delete is refused.

**Two GRNs for one gate.**  
The Create GRN button will not do it while a draft or submitted GRN exists. A Purchase Receipt made by hand can still be linked to the same gate. Submit of any of those GRNs sets the gate CLOSED. Cancel reopens it only when no other submitted GRN remains and Close Reason is empty.

## Print

The standard print icon opens the Gate Entry format. Counts, the company name, and the signature row stay inside the page. Supplier is printed once. Material requests are listed under arrival details.
