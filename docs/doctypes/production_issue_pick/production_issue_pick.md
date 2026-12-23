# Production Issue Pick

One lot chosen for a [Production Issue Request](../production_issue_request/production_issue_request.md).

The row names the item, the lot, the bin, the quantity, and the cost. The recipe line on the request shows that lot, the location, the supplier, the manufacture date, the expiry date, the scan status, and the method. On Picking, the request names the location to scan for the unfinished line. The picker scans that location QR, then the item code, then the lot QR. A matching scan says it succeeded. A wrong scan is not accepted. Verified is set only when all three match. Send for Quality Check stops until the item and the lot are scanned. A scanned desk link is read by its last part, so the lot id or the location code still matches. Store QR Scan Bypass, when activated in Store Settings, can skip a ticked scan.
