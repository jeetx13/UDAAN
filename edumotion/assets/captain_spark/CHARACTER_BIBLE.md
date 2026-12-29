# Captain Spark — Official Character Bible (EduMotion AI)

> Source of truth: original approved sprites in `D:\AI\AdaptiveLearningDemo\assets\characters\`.
> Original files and `videos/captain_spark_pizza_mission_final.mp4` are NEVER modified.
> Isolated cleaned copies live in `edumotion/assets/captain_spark/` and `edumotion/frontend/public/captain_spark/`.

## Canonical Identity
- **Role:** EduMotion AI's recurring curious, encouraging educational guide and host.
- **Proportions:** Stylized chibi/youth hero, ~1:1 head-to-body ratio, expressive large eyes, compact athletic stance.
- **Hair & Face:** Tousled warm chestnut-brown hair (`#5b321c` / `#3e2011`), dark expressive eyebrows, large warm brown eyes with white catchlights, light peach skin with subtle cheek blush.
- **Signature Headgear:** Aviator-style cyan-blue tinted goggles (`#38c3f5`) mounted on a royal-blue strap with amber side clips, resting across the forehead.
- **Suit & Silhouette:**
  - Royal-blue fitted hero suit (`#1455c4`) with bold yellow lightning-bolt chest emblem (`#ffd41c`).
  - Bright crimson cape (`#e02424`) draped over the shoulders.
  - Crimson belt (`#e02424`) with a round golden buckle (`#f5b818`).
  - Crisp white cuffed gloves and white boot cuffs.
  - Crimson mid-calf boots (`#e02424`) with dark soles.
- **Line & Shading Style:** Clean dark ink outline with cel-shaded highlights and soft contact shadow underneath feet.

## Reusable Poses & Lesson Usage
| File | Expression / Pose | Where Used |
| --- | --- | --- |
| `idle.png` | Confident hands-on-hips smile | Studio host intro, Create Video welcome |
| `talk.png` | Open smiling mouth, presenting palm | Opening hook, concept transitions, explanations |
| `point.png` / `point_left.png` | Smiling, index finger pointing toward visual | Demonstrations, calling out key equations or parts |
| `think.png` | Hand on chin, curious smile | Thinking pauses, misconception checks, predictions |
| `excited.png` | Both fists raised, eyes happily shut | Recap payoff, quiz encouragement, completion state |

## Staging Rules (Quality Guardrails)
- **Never obstruct the teaching visual.** Place Captain Spark cleanly on the lower-left or lower-right host margin, scaled to `~28–38%` of frame height (`~200–275px` tall at `1280×720`) with a soft floor shadow and slight vertical idle breathing.
- **Let the concept own the frame.** Omit Captain Spark completely from dense full-frame technical shots (e.g., anatomical cutaways, dual comparison charts, code execution traces, electromagnetic apparatus) so he supports learning rather than distracting from it.
- **No silhouette drift.** Only reuse cleaned sprites from the approved character source; never substitute generic icons or newly invented mascots.
- **Known limitation:** The approved sprite sheet provides 5 canonical expressions (`idle`, `talk`, `point`, `think`, `excited`) — there is no separate rig/mouth-phoneme layer in the source assets, so animation uses pose switching, entrance slide, gentle breathing bob, and grounded shadow rather than fake lip-sync.
