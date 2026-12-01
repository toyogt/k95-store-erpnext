# Store GRN Charge

Freight or unloading recorded against a GRN. When the GRN is submitted, a charge that has an amount can be turned into a landed cost voucher.

## Rules

- The landed cost account must be set in Store Settings before a charge is posted.
- A charge with option NONE, or an amount of zero, does not create a landed cost.
- Allocation basis follows the charge setup. The default on the GRN is VALUE.

## Scenario

**Freight is NONE.**  
No landed cost voucher is created. The item rate stays the invoice rate.
