# Batch Format Rule

Tells the store how to build a lot id when a rule is linked from the item.

## Fields

| Field | Options |
|---|---|
| Date source | MFG_START or LABEL_START |
| Sequence source | COUNTER or SERIAL_CHAMBER |
| Reset scope | DAILY, MONTHLY, YEARLY, or NEVER |
| Format | JSON pattern for the id |
| Active | Only an active rule is used |

GRN lots that are not covered by an item rule use the default `LOT-` date and sequence. Opening stock uses `LOT-OPEN-` or `LOT-OS-` and is not part of this rule.

## Scenario

**Two rules exist and only one is active.**  
The active rule is the one an item can point at. An inactive rule does not change new lot ids.
