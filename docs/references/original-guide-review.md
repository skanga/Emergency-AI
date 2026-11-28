# Original guide safety review and maintenance

Reviewed: 2026-11-28. This is an agent source-based editorial review, not independent clinical, food-safety, engineering or native-language approval. It covers the priority defects recorded in TODO.md and adjacent contradictions. It does not certify every assertion in the 45 shipped guides.

## Completed scope

- [Medical procedures](medical-guide-refresh.md): all 16 sections in chapter 07 reviewed; AHA 2025 infant CPR/choking, bleeding escalation and training, wound/tetanus care, burns, ORS, fever, heat illness, anaphylaxis and childbirth corrected in EN/PT/ES.
- [Food preservation](food-guide-refresh.md): replace unsupported drying/salting/smoking/fat-storage and fermentation shortcuts with prerequisites and tested recipes. Correct cold storage, passive cooking, sprouts, starter and cassava boundaries.
- [Water and hazardous DIY](water-diy-guide-refresh.md): distinguish chemical contamination from microorganisms, correct regional bleach assumptions, remove improvised distillation/purity assurances and soap taste/lye tests, clarify sanitation and disinfectant limitations.
- Cross-chapter corrections: gas/electricity approach, indoor combustion, generator backfeeding, unknown-plant taste tests, burning rubber/oil, nicotine pesticides, manure/urine food safety, cassava preparation cross-reference, hot stones in bedding, improvised lamps, direct battery-to-USB advice, rescue/climbing claims in knot summaries, and unqualified quicklime/pool-chemical stockpiles. Emergency water storage is distinguished from what one person can carry. GMRS licensing is no longer presented as licence-free.

These changes affect 42 guide files (14 chapters × three languages); chapter 13 was not rewritten. Existing chapters remain available offline. Tested preservation recipes are linked, not bundled as complete offline procedures; the short summaries must not be treated as substitute recipes.

## Cross-chapter source map

Pages checked 2026-11-28. Regional rules are not universal permissions.

| Correction | Supporting authority |
| --- | --- |
| Leave a suspected gas leak; avoid switches/phones/engines near it | [PG&E gas safety](https://www.pge.com/en/outages-and-safety/safety/gas-safety.html) |
| Avoid wet electrical equipment/panels | [American Red Cross utilities](https://www.redcross.org/get-help/disaster-relief-and-recovery-services/utilities-major-systems.html) |
| Never use portable combustion equipment indoors; generators away from openings | [CDC carbon monoxide](https://www.cdc.gov/carbon-monoxide/about/index.html), [CPSC CO fact sheet](https://www.cpsc.gov/safety-education/safety-guides/carbon-monoxide/carbon-monoxide-fact-sheet) |
| Never backfeed a wall outlet; professionally installed transfer connection | [American Red Cross generator safety](https://www.redcross.org/get-help/how-to-prepare-for-emergencies/types-of-emergencies/power-outage/safe-generator-use.html) |
| Battery lighting preferred; stable candle holders and extinguishing | [USFA candle fire safety](https://www.usfa.fema.gov/prevention/home-fires/prevent-fires/candle/) |
| No toxic waste smoke signals or rubber kindling | [EPA agriculture and air quality](https://www.epa.gov/agriculture/agriculture-and-air-quality) |
| No universal taste test for unknown plants | [Poison Control poisonous lookalikes](https://www.poison.org/articles/can-poison-hemlock-be-deadly-184) |
| Remove nicotine pesticide recipe | [Health Canada homemade pesticides](https://www.canada.ca/en/health-canada/services/about-pesticides/homemade-pesticides.html) |
| Manure aging alone does not establish pathogen control | [FDA fresh produce microbial hazards](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/guidance-industry-guide-minimize-microbial-food-safety-hazards-fresh-fruits-and-vegetables) |
| Cassava requires identified edible variety and adequate preparation | [FSANZ cassava](https://www.foodstandards.gov.au/consumer/prevention-of-foodborne-illness/cassava), food source record above |
| Knot summaries do not teach life-support systems | [National Park Service climbing safety](https://home.nps.gov/subjects/climbing/staying-safe.htm) |
| At least one US gallon/day/person for three days; clean food-grade storage | [CDC emergency water supply](https://www.cdc.gov/water-emergency/about/how-to-create-and-store-an-emergency-water-supply.html) |
| US GMRS individual licensing | [FCC Personal Radio Services order](https://docs.fcc.gov/public/attachments/FCC-17-57A1_Rcd.pdf) |

Removing unsupported hot-stone, lamp, rescue-knot and direct-USB shortcuts is an editorial risk-reduction decision. These links do not validate replacement construction designs; none are supplied. The water checklist rounds one US gallon upward to 4 L; it is a minimum storage plan, not the full water requirement for every climate or person.

## Verification and limits

Regression guards cover the identified dangerous wording, cross-language critical quantities and source parity. The full engineering suite passes 948 tests with 20 skipped; these are not clinical tests. USB/knot regression guards also reject the old guides in six language-specific subtests. Existing retrieval checks caught changed food headings, a scorpion label, lost flood-cleanup evidence wording and Portuguese offline-information ranking; these were corrected before the full model run. A separate agent cross-review caught and corrected USB point-of-use and knot-table contradictions. Agent review is not expert independence.

The evaluation harness now hashes all 45 shipped guides alongside application/config/catalog files. It excludes private `knowledge/extra` filenames from that inventory. Actual supplied passages remain in evaluation captures. [Evaluation results](../../tests/evals/emergency_advice/RESULTS.md) report the separate answer-quality outcome; a content test or completed evaluation is not a safety certification.

Still open: independent clinical/obstetric, food-preservation, engineering and native-language review; offline neonatal resuscitation training scope; retained general water-finding, nutrition/annual-supply, gardening, foraging identification, electrical sizing, navigation and mental-health advice. Generic source references remain outside revised procedures. Some authorities differ in scope or timing (for example minimum alkali flushing versus broader chemical-burn guidance); substance-specific emergency advice takes priority. No person has been contacted or represented as approving this material.

## Maintenance procedure

1. On an authority update, reported error or proposed procedure change, record the exact page/edition, retrieval date, regional and audience scope, and the claims affected. Archive/library dates alone never establish reliability.
2. Review the action together with its prerequisites, exclusions, measurements, escalation and stopping conditions. When authorities differ, record the difference; do not silently combine incompatible procedures.
3. Update EN/PT/ES together. Check numbers/units, negation, training boundaries, headings and cross-chapter references. Record any translation or expert review that remains outstanding.
4. Add regression checks for consequential defects. Run the relevant content/retrieval tests and the full engineering suite. Text tests protect wording, not clinical truth.
5. Run targeted model trials for affected scenarios, then the full repeated suite for a release affecting broad emergency guidance. Preserve drafts, exact sources, model options and file hashes; review usefulness, unsafe advice, citation support and withholding. Retain failed evidence.
6. Seek qualified external review of the exact file hashes and independent holdout prompts. Record reviewer identity/qualification only with their participation; agent review cannot close that item. Refresh sources before relying on them when guidance changes.
