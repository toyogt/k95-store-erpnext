# Production Issue Return

Asks to put issued production material back on the same lot and the same warehouse. The request's Return button opens this document, already filled from every submitted Store Issue on that request.

The store can remove a line, add an issued line back, and change the return quantity. The return quantity cannot be more than the quantity still out on that issue line. Location Code is the bin of that lot.

## Workflow

| Status | Who | What happens |
|---|---|---|
| Draft | Store | Lines and remarks can be edited. Submit Return sends it for approval. |
| Waiting for Manager Approval | Store Manager | Approve Return puts the stock back and reduces the issued quantity. Send Back returns it to Draft. |
| Returned | Store Manager | The stock is back. The request is Issued, Partially Issued, or Accepted, depending on what is still issued. |

Submit Return does not move stock. Stock and the issued quantity change only on Approve Return.

Connections show the Store Issue and the Production Issue Request for that return.

## Scenario

**A line is removed, then needed again.**  
Add Issued Line puts back an issued line that is not already on this return.
