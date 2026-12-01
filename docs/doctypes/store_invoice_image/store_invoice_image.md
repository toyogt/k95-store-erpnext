# Store Invoice Image

Child table on the Purchase Receipt. One row is one invoice or challan image.

## Rules

- Source is Gate Entry when the photo was copied from the gate, or GRN when it was uploaded on the receipt.
- These images are not compressed.
- Read Invoice uses these URLs, and the gate invoice photos, up to six images.
- Copy Invoice Images on the GRN adds gate photos that are not already on the receipt.

Parent rules are in [Purchase Receipt](../purchase_receipt/purchase_receipt.md).
