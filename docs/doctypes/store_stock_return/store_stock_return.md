# Store Stock Return

Brings issued material back to a rack. It is not a supplier return. Vendor returns use [Store Vendor Return](../store_vendor_return/store_vendor_return.md).

## Rules

- At least one line. Each return quantity is at least 0.01.
- Against an issue, return quantity plus what was already returned cannot exceed what was issued.
- A standalone return is refused while that lot still has on-hand quantity. Use the issue link, or clear the balance first.
- Damaged and quality-reject returns are not auto-approved.
- Other returns auto-approve when every line is within Store Settings: default 2 quantity, and 5 percent of the issued quantity.
- Posting needs approval, and an active storage location.

## Scenarios

**10 were issued and 1 comes back unused.**  
Within the percent and quantity limits, the return can auto-approve and post to a storage rack.

**The whole issue comes back, or it is damaged.**  
A manager approves it before post.

**The lot still has stock and there is no issue to return against.**  
Standalone return is refused.
