# AI Model Key

Stores a Gemini API key used by Read Invoice. The key is a password field. It is not printed on the GRN and it is not written into the error log.

Naming: `AIK-.#####`.

## Rules

- Only System Manager and Store Manager can open this list.
- Enabled rows are tried in priority order, lowest number first.
- Provider must be Gemini. The model for invoice reading is `gemini-2.5-flash` unless the row names another model.
- A temporary failure is retried once on the same key, then the next key is used.
- A quota or rate-limit response skips to the next key.
- If every key is exhausted, Read Invoice stops with a plain message. The user fills the GRN by hand.
- If no enabled key exists, Read Invoice stops and asks for a key.

## Scenario

**The saved key is rejected.**  
That row is marked failed and the next enabled row is tried. If it was the only row, the invoice is not read. The GRN is unchanged.
