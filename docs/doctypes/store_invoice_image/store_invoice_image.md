# Store Invoice Image

Child table on the Purchase Receipt. One row is one invoice or challan image.

## Rules

- Source is Gate Entry when the photo was copied from the gate, or GRN when it was uploaded on the receipt.
- These images are not compressed.
- Read Invoice uses every one of these URLs, and every gate invoice photo. There is no six-image cap.
- Create GRN from the gate copies invoice photos that are not already on the receipt.

Parent rules are in [Purchase Receipt](../purchase_receipt/purchase_receipt.md).
