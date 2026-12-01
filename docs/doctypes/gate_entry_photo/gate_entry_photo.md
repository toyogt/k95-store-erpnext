# Gate Entry Photo

Child table on Gate Entry. One row is one image.

## Rules

- Vehicle and material rows are compressed to half width and half height. The file name contains `-c50`.
- Invoice rows are stored at the original size so the text stays readable.
- The same photo file is not compressed twice. A URL that already contains `-c50` is left as it is.
- Identical file contents can share one file URL. That is file storage, not a second copy of the pixels.

Parent rules, including which photos are required, are in [Gate Entry](../gate_entry/gate_entry.md).
