# EduMotion AI (UDAAN) — E2E Factual Claim Audit

All 11 videos below were generated fresh through the running backend API (`POST /api/jobs` with `bypass_library: true`, **no external source notes attached**). Because no user-provided source document was attached to these runs, **no claim is marked `supported by provided source`**. Every claim is classified strictly as one of:

- **`supported by provided source`** — backed directly by an attached source document (0 claims here, because no source notes were attached)
- **`likely wrong`** — demonstrably contradicted by basic mathematics, physics, biology, history, or internal logic (requires human correction before showing to students)
- **`needs human check`** — plausible textbook/educational statement or simplification that a qualified human teacher must verify (an AI reviewing its own output is **not** counted as verification)

---

## Summary Table

| # | Video label | Model | Age | Scenes | `supported by provided source` | `likely wrong` | `needs human check` |
|---|---|---|---|---:|---:|---:|---:|
| 1 | `heart_qwen` | `qwen3.5:4b` | 11–15 | 5 | 0 | 1 | 10 |
| 2 | `photo_qwen` | `qwen3.5:4b` | 11–15 | 7 | 0 | 2 | 7 |
| 3 | `fridge_qwen` | `qwen3.5:4b` | 11–15 | 6 | 0 | 3 | 7 |
| 4 | `frac_qwen` | `qwen3.5:4b` | 11–15 | 5 | 0 | 1 | 6 |
| 5 | `press_qwen` | `qwen3.5:4b` | 11–15 | 6 | 0 | 4 | 6 |
| 6 | `heart_gemma` | `gemma4:e2b-it-qat` | 11–15 | 6 | 0 | 1 | 10 |
| 7 | `photo_gemma` | `gemma4:e2b-it-qat` | 11–15 | 6 | 0 | 1 | 8 |
| 8 | `fridge_gemma` | `gemma4:e2b-it-qat` | 11–15 | 7 | 0 | 1 | 9 |
| 9 | `frac_gemma` | `gemma4:e2b-it-qat` | 11–15 | 5 | 0 | 2 | 6 |
| 10 | `press_gemma` | `gemma4:e2b-it-qat` | 11–15 | 5 | 0 | 2 | 7 |
| 11 | `age4_7_rainbow` | `qwen3.5:4b` | 4–7 | 6 | 0 | 1 | 7 |
| + | `/api/explain-another-way` (fridge) | `qwen3.5:4b` | 13 | — | 0 | 1 | 0 |

**Note on automated self-review reliability:** Both models showed false positives and false negatives when asked to review their own scenes. Notably, `gemma4:e2b-it-qat` flagged every single scene across its 5 videos even when writing `"None; None"` or `"No factual errors found"` (bug fixed in `lesson_generator.py`), argued with itself in `frac_gemma` Scene 4, and falsely challenged *correct* condensation in `fridge_gemma` Scene 5. Self-review is **never** independent verification.

---

## 1. `heart_qwen` — `qwen3.5:4b` (`how-does-the-human-heart-w_171901_b338a4`)

| Scene | Claim | Verdict | Notes |
|---|---|---|---|
| S1 | Heart is a muscular organ with four distinct chambers. | `needs human check` | Standard anatomy claim; no source attached. |
| S1 | Atria receive blood; ventricles push blood out into the body. | `needs human check` | Oversimplification: right ventricle pumps to the lungs, left ventricle pumps to the body. |
| S2 | Valves act like one-way doors that stop blood from flowing backward. | `needs human check` | Standard analogy. |
| S2 | Without valves, the heart could not efficiently push blood forward. | `needs human check` | Plausible physiology claim. |
| S3 | Oxygen-poor blood flows from right ventricle into the lungs, where gas exchange occurs in alveoli. | `needs human check` | Via pulmonary artery; textbook claim. |
| S3 | Gas exchange replaces carbon dioxide with oxygen, turning blood oxygenated as it returns to the heart. | `needs human check` | Verify phrasing for age 11–15 (returns to left atrium via pulmonary veins). |
| S4 | Oxygen-rich blood travels from lungs into left atrium, then down to left ventricle. | `needs human check` | Standard pathway (via pulmonary veins). |
| S4 | Left ventricle pumps oxygenated blood out to supply the entire body. | `needs human check` | Via aorta; textbook claim. |
| S5 | Heart pumps blood through two separate loops simultaneously (right→lungs, left→body). | `needs human check` | Double circulation; textbook claim. |
| Misconception | "Many believe the heart pumps blood in both directions at once." | `likely wrong` | Poorly worded myth: the heart *does* simultaneously pump blood in two separate circuits (pulmonary and systemic); the real misconception is that blood mixes or reverses. |
| Quiz | Left side of the heart receives oxygen-rich blood from lungs and pumps it to the body. | `needs human check` | Matches narration; verify option wording with teacher. |

## 2. `photo_qwen` — `qwen3.5:4b` (`how-does-photosynthesis-wo_171902_9ee720`)

| Scene | Claim | Verdict | Notes |
|---|---|---|---|
| S1 | Yellowing in a sunflower leaf is because green chlorophyll broke down without enough sunlight to build food. | `likely wrong` | Oversimplified/misleading cause of yellowing (chlorosis is commonly caused by nutrient deficiency, water stress, disease, or senescence, not merely lack of sunlight alone). |
| S2 | Photosynthesis mixes sunlight, water from roots, and CO₂ from air to create energy. | `needs human check` | Note: converts light energy into stored chemical energy (glucose), does not "create energy". |
| S3 | Chlorophyll acts like a solar panel to catch sunlight and start the reaction. | `needs human check` | Common analogy; verify limitations with teacher. |
| S4 | Plant combines CO₂ and water to build glucose (`CO2 + H2O → Glucos` — visual typo missing `e`). | `likely wrong` | Visual formula string truncated/unbalanced (`Glucos`, missing stoichiometry and O₂ output). |
| S5 | Oxygen is released as waste through tiny pores called stomata on the leaf surface. | `needs human check` | "Byproduct" is more accurate than "waste" (plants also use O₂ for respiration). |
| S6 | Sunlight provides energy to combine CO₂ and water, creating glucose and releasing O₂ as a byproduct. | `needs human check` | Standard summary. |
| S7/Quiz | Main purpose of chlorophyll is to capture light energy. | `needs human check` | Matches narration. |

## 3. `fridge_qwen` — `qwen3.5:4b` (`how-does-a-refrigerator-ke_171902_1650e3`)

| Scene | Claim | Verdict | Notes |
|---|---|---|---|
| S1 | Fridge pulls heat out of the interior rather than creating cold. | `needs human check` | Correct principle, though narration says "out of the room" instead of "out of the fridge interior". |
| Misconception | "The misconception is that the refrigerator removes cold from the food..." | `likely wrong` | Garbled myth phrasing ("removes cold" instead of "creates/adds cold"). |
| S2 | Refrigerant turns from liquid to gas while absorbing heat, cooling air around food. | `needs human check` | Standard evaporation stage. |
| S3 | Compressor increases pressure and temperature of gas, **turning it into a hot liquid**. | `likely wrong` | **False:** compressor turns low-pressure *gas* into high-pressure, high-temperature *gas*. Condensation to liquid happens in the condenser coils when heat is rejected. |
| S3 | High-pressure fluid goes through expansion valve before evaporating. | `needs human check` | Skips the condenser step. |
| S4 | Hot gas travels to outside coils and releases energy into kitchen air. | `needs human check` | Condenser coils; heat flows from hot coil to cooler kitchen air. |
| S4 | "Heat flows naturally from this hot coil to your **warm room**." | `likely wrong` | Misleading phrasing — heat flows *only* because the coil is **hotter than** the kitchen air (`visual_data`: 4°C inside / 25°C outside lacks coil temperature). |
| S5 | Fridge absorbs heat inside, compresses refrigerant with work, releases heat outside. | `needs human check` | High-level cycle summary (note reviewer falsely complained about "uses work"). |
| Quiz | Fridge removes heat and transfers it outside. | `needs human check` | Matches S1/S5. |

## 4. `frac_qwen` — `qwen3.5:4b` (`how-do-fractions-work-when_171902_8b3e03`)

| Scene | Claim | Verdict | Notes |
|---|---|---|---|
| S1 | A fraction tells how many equal pieces we have out of the total number of slices. | `needs human check` | Standard part-of-a-whole definition (for proper fractions). |
| S2 | "Three slices might look like more than two, **but only if each slice is smaller**." | `likely wrong` | **Reversed logic:** three *smaller* slices are NOT automatically more than two *larger* slices; three slices are definitely more only when all slices are the *same size*. |
| S3 | Convert fractions to same denominator by multiplying numerator and denominator equally. | `needs human check` | By the same non-zero number (standard rule). |
| S4 | Once denominators match, add numerators and keep denominator unchanged. | `needs human check` | Standard addition rule. |
| S5/Quiz | 3/4 is larger than 1/2 (1/2 = 2/4 < 3/4). | `needs human check` | Arithmetically correct (`2/4 < 3/4`); still no source attached. |

## 5. `press_qwen` — `qwen3.5:4b` (`how-did-the-printing-press_171902_55c1eb`)

| Scene | Claim | Verdict | Notes |
|---|---|---|---|
| S1 | "**Before Johannes Gutenberg's invention**, news like the **discovery of America** took years to travel." | `likely wrong` | **Anachronism:** Gutenberg developed movable type c. 1440; Columbus reached the Americas in **1492** (~50 years *after* Gutenberg's press). |
| S1 | Copying books by hand was expensive and rare. | `needs human check` | Standard historical statement. |
| S2 & S6 | "Historical evidence shows Gutenberg's main goal was faster communication for merchants / profit margins rather than religion." | `likely wrong` | **Overclaim:** Gutenberg's earliest major printed book was the 42-line Bible and indulgences; historians generally view printing as a commercial craft serving *both* religious and secular demand, not an anti-religious merchant venture. |
| S3 | Movable type allowed mass production and drastically reduced cost per book. | `needs human check` | Standard historical claim. |
| S3 Visual | `textCost downarrow textas textQuantity uparrow` | `likely wrong` | Stripped LaTeX formatting artifact (fixed in `narration_prep.py`). |
| S4 | Cheaper books led to rapid literacy increase during 1600s and 1700s. | `needs human check` | Literacy varied widely across Europe; verify dates & nuance. |
| S4 Visual | Timeline included `1450s` next to literacy surge. | `needs human check` | Unjustified timeline placement flagged by reviewer. |
| S5 | Printing press allowed ideas to travel quickly, often bypassing strict Church censorship, fueling Renaissance & Reformation. | `needs human check` | Overstates "bypassing" (the Church actively censored printed books via the *Index Librorum Prohibitorum*, though cross-border printing made enforcement harder). |
| Quiz | Primary driver for Gutenberg besides religion was enabling faster communication and business. | `likely wrong` | Echoes overclaim from S2/S6; needs historian review. |

## 6. `heart_gemma` — `gemma4:e2b-it-qat` (`how-does-the-human-heart-w_171902_ae5724`)

| Scene | Claim | Verdict | Notes |
|---|---|---|---|
| S1 | Heart acts like a powerful muscular pump pushing blood through the circulatory system. | `needs human check` | Standard analogy. |
| S2 | Four chambers: two upper atria, two lower ventricles; **ventricles pump blood out to the rest of the body**. | `likely wrong` | **Oversimplification/error:** *right* ventricle pumps blood to the **lungs**; only the *left* ventricle pumps blood to the rest of the body. |
| S3 | Right atrium receives deoxygenated blood from body → right ventricle → pulmonary artery → lungs (CO₂ out, O₂ in). | `needs human check` | Standard pathway (minor phrasing: valve/artery branching). |
| S4 | Left atrium receives oxygenated blood from lungs → left ventricle → pumped to entire body. | `needs human check` | Standard pathway (via pulmonary veins and aorta). |
| S5 | Heart rhythmically contracts to deliver oxygen and nutrients to body cells. | `needs human check` | Standard summary. |
| S6/Quiz | Left ventricle pumps oxygenated blood out to the rest of the body. | `needs human check` | Standard anatomy answer. |

## 7. `photo_gemma` — `gemma4:e2b-it-qat` (`how-does-photosynthesis-wo_171902_330ea3`)

| Scene | Claim | Verdict | Notes |
|---|---|---|---|
| S1 | Plant acts as a solar-powered food factory converting light energy to chemical energy. | `needs human check` | Standard analogy. |
| S2 | Plants use sunlight, water, CO₂ to create glucose and O₂; chlorophyll captures sunlight. | `needs human check` | Note visual puts `Chlorophyll` as a reactant on the left of `→` (actually a pigment/catalyst, not consumed). |
| S3 | Chlorophyll absorbs specific light energy from the sun to start the reaction. | `needs human check` | Standard textbook statement (mainly red & blue wavelengths). |
| S4 | Produces glucose as plant food and releases oxygen as byproduct. | `needs human check` | Standard summary. |
| S5 | "Photosynthesis is a continuous process, meaning the chemical reactions **can happen day and night**." | `likely wrong` | **Misleading/false overall:** light-dependent reactions require light and stop at night; overall photosynthesis does not run at night in normal conditions. |
| S6/Quiz | Primary role of chlorophyll is to capture light energy from the sun. | `needs human check` | Matches narration. |

## 8. `fridge_gemma` — `gemma4:e2b-it-qat` (`how-does-a-refrigerator-ke_171902_09d973`)

| Scene | Claim | Verdict | Notes |
|---|---|---|---|
| S1 | Fridge doesn't create cold; moves heat from cold inside to warmer outside. | `needs human check` | Standard principle (requires electrical work). |
| S2 | Compressor pressurizes refrigerant, then it condenses and expands to release heat outside. | `needs human check` | Standard cycle summary (releases heat *during* condensation, before expansion). |
| S3 | Compressor squeezes low-P/low-T gas into high-P/high-T gas sent to condenser. | `needs human check` | Accurate description of compressor stage. |
| S4 | In evaporator coils inside fridge, refrigerant absorbs heat, boils, turns into low-pressure gas. | `needs human check` | Standard evaporation stage. |
| S5 | In condenser coils, refrigerant releases heat to surrounding room and condenses back into liquid. | `needs human check` | Correct! (Self-reviewer erroneously challenged this.) |
| S6 | "Insulation materials slow down the transfer of heat **from the cold inside to the warmer outside**." | `likely wrong` | **Reversed 2nd Law of Thermodynamics:** spontaneous heat leak flows from the **warmer outside INTO the cold inside**; insulation slows heat leaking *in*. |
| S7/Quiz | Primary function of compressor is to pressurize refrigerant and increase its temperature. | `needs human check` | Matches S3. |

## 9. `frac_gemma` — `gemma4:e2b-it-qat` (`how-do-fractions-work-when_171902_ea4afe`)

| Scene | Claim | Verdict | Notes |
|---|---|---|---|
| Misconception | "Students often think that when adding fractions, the denominators must be the same before adding them." | `likely wrong` | **Self-contradictory:** that statement is *true*, not a misconception! |
| S1 | Sharing 1/4 and 1/3 needs a common way to describe pieces before adding. | `needs human check` | Accurate framing. |
| S2 | LCM of 4 and 3 is 12; common denominator divisible evenly by both. | `needs human check` | Mathematically correct (`lcm(4,3) = 12`). |
| S3 | `3/12 + 4/12 = 7/12`. | `needs human check` | Mathematically correct (`3+4=7`). |
| S4 | "If we compare one-half and two-fifths, we can turn them into **twenty-fifths and eight-fifths**." | `likely wrong` | **False arithmetic/wording:** `1/2 = 10/20` and `2/5 = 8/20` (common denominator **20**, *not* "twenty-fifths and eight-fifths"). |
| S5/Quiz | First step adding 1/4 and 1/3 is to find a common denominator. | `needs human check` | Standard rule. |

## 10. `press_gemma` — `gemma4:e2b-it-qat` (`how-did-the-printing-press_171902_e38ee0`)

| Scene | Claim | Verdict | Notes |
|---|---|---|---|
| S1 | "Hand-copying a single page took **13 days**; printing one page took **1 day**." (`bars_comparison` visual) | `likely wrong` | **Unsourced/fabricated quantitative claim:** scribes did not routinely take 13 days per single page, and presses produced hundreds of pages per day once type was set. |
| S2 | Press spread Reformation ideas and fueled Renaissance curiosity/creativity faster. | `needs human check` | Standard historical summary. |
| S3 | Mass-produced consistent script/grammar helped solidify regional dialects into national languages. | `needs human check` | Simplification; verify nuance with history teacher. |
| S4 | Books moved from elite control to wider audience, increasing literacy gradually over time. | `needs human check` | Standard summary. |
| S5/Quiz | Key long-term effect: gradually increased literacy and caused significant long-term societal changes. | `needs human check` | Matches S4. |

## 11. `age4_7_rainbow` — `qwen3.5:4b` (`why-do-rainbows-appear-aft_171902_d346b1`, age 4–7)

| Scene | Claim | Verdict | Notes |
|---|---|---|---|
| S1 | "When that light hits the **water drops in the puddle**, it bends and splits into a rainbow." | `likely wrong` | **Wrong location/mechanism:** rainbows in the sky form inside **falling/floating raindrops in the air** (with the sun behind the observer), not puddles on the ground. |
| S2 | Sunlight slows down entering water (denser than air), bends, and bounces inside. | `needs human check` | Refraction + internal reflection (simplified accurately for age 4–7). |
| S3 | Colors split because each color travels at a slightly different speed inside water. | `needs human check` | Dispersion; verify word complexity for age 4–7. |
| S4 | Colors come out in fixed order, red first and violet last, from different bend angles. | `needs human check` | Primary rainbow order (outer red to inner violet). |
| S5 | See a rainbow when sun is behind you and rain falls in front. | `needs human check` | Standard viewing geometry. |
| S6/Quiz | White sunlight bends and splits inside raindrops to make a rainbow. | `needs human check` | Matches S2–S4. |

---

## Live `/api/explain-another-way` Spot Check

- **Topic:** `"How does a refrigerator keep food cold?"` (`qwen3.5:4b`, age 13)
- **Generated analogy:** `"The Ice Cube Party"` — *"invisible bouncer constantly throws ice cubes into the air to cool down the room... keeps shoving more ice around so everyone stays chilly."*
- **Verdict:** **`likely wrong`** — teaches the exact *opposite* misconception (imagining cold being added/thrown in rather than heat being pumped out). Human teacher review is required before using AI-generated analogies in classrooms.
