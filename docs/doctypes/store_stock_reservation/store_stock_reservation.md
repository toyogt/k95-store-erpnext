# Store Stock Reservation

Holds quantity of a lot at a location so an issue cannot take it. Status is ACTIVE until it is released or an issue consumes it.

## Rules

- Only an ACTIVE reservation can be released.
- Issue availability subtracts ACTIVE reservations.
- When an issue line names the reservation and posts, the reservation becomes CONSUMED.
- Location code is filled from the warehouse.

## Scenarios

**A production request reserves 10, and on-hand is 10.**  
Another issue of that lot at that location is refused until the reservation is released or consumed.

**The issue is for the same request.**  
The line carries the reservation, so that hold is not counted against itself, and the reservation is consumed.
