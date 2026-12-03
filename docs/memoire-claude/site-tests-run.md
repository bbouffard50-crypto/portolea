---
name: site-tests-run
description: "How to run the Portolea site tests quickly and which failures belong to other sessions' lots"
metadata:
  type: project
---

Run the site tests from `site/` with `python3 -m unittest tests.test_site` (the module assembles the whole site at import: about 80 s, then the tests take 10 s); `-k <name>` narrows to a few tests but still pays the build. Other modules worth running after a page or template change: `tests.test_i18n`, `tests.test_itineraire_page`, `tests.test_textes_uniques`, `tests.test_proposer`, `tests.test_classement`.

**Why:** on 2026-11-26 two failures were not mine and are tracked in STATUS.md by their owners: `test_aucune_source_citee` (Cuba, Sabana-Camagüey, « selon un témoignage ») and `test_pictos_connus_seulement` (attributs_mouillage in progress). Time is lost re-diagnosing them.

**How to apply:** compare the failure list against STATUS.md before touching anything; fix only tests that cite files of the current lot. See [[shared-checkout-test-cleanup]] and [[scratch-demo-build]].
