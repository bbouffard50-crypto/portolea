---
name: python39-no-nested-fstrings
description: "The Mac's python3 is 3.9.6; nested f-strings reusing the same quotes break the admin and the review form, so compute pieces in variables and check with ast.parse"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 2865c273-9dc8-4a3e-a4c9-8f34ffe021a5
  modified: 2026-11-23T21:20:07.547Z
---

Nootic runs on `/usr/bin/python3` 3.9.6. An f-string nested inside another f-string that reuses the same quote character is a syntax error there (only Python 3.12+ accepts it). One such line in `etl/attributs_mouillages.py` (`carte()`, select « desc_relu ») stopped both « Relire les mouillages.command » and the admin, which imports the module; a sibling session had to fix it.

**Why:** generated HTML in this repo is built with long f-strings, where it is tempting to inline a `"".join(f'...')` with the same quotes.

**How to apply:** build inner fragments in a variable first (as `options` / `relue` in `carte()`), then insert `{variable}`. Before finishing an edit to a Python file, run `python3 -c "import ast; ast.parse(open('<file>').read())"`. See also [[etl-http-via-curl]] for the other 3.9/Apple-Python pitfall.
