---
name: patched-copy-of-busy-file
description: "How to build, test and demo a change to a shared file another session is editing, without writing it"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 62700375-d711-42bd-a9d9-7d63e84551c1
  modified: 2026-11-26T16:41:51.384Z
---

When a shared file such as `site/page_lieu.py` carries another session's uncommitted work in the lines I need (or is being written while I work), prepare the lot on a copy instead of editing it: a small script applies anchored insertions (each anchor must match exactly once) to the current checkout file and writes the result in the scratchpad; a launcher loads that copy under the real module name and real path (`importlib.util.spec_from_file_location("page_lieu", <real path>)`, `sys.modules[...] = module`, `exec(compile(<copy source>, <real path>, "exec"), module.__dict__)`) before `import build`. The same trick loads a patched `tests/test_site.py`, so the whole suite, the `i18n.RAPPORT` translation state and a scratch demo run against the change while the checkout stays untouched. Run the launcher once on the checkout as is to get the failures and the translation counts that belong to other lots.

**Why:** on 2026-11-26 the task said to wait for the commit if the target section was in the diff; it was (D052 lot 4), and the file was rewritten twice by another session (D061) during the work. Line numbers moved by six between two reads.

**How to apply:** set `sys.dont_write_bytecode = True`; never write through the demo's symlinked folders; leave the scripts, the exact insertions and the ready STATUS lines in the shared notes folder, then ask for the go to apply. `STATUS.md` is written when the lot lands, not before. See [[scratch-demo-build]], [[shared-checkout-commit]] and [[site-tests-run]].
