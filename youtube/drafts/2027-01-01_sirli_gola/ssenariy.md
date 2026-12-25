# Short: The Log That Answers / Sirli g‘ola (24 s, wordless)
One idea: a small frog calls into a hollow log and something enormous answers. One twist: at the other end sits an equally small, equally scared bird; the log makes every little voice huge. No words, letters or numbers on screen. 1080x1920, 30 fps, 2D. Two characters.

| # | s | Visual | Sound (all generated) |
|---|---|---|---|
|1|0.00-1.30|**HOOK, close view.** Frame 0: frog's cheeks are blown up like a balloon, mouth just open, a small green ring already flying at the log's dark mouth. Ring goes in at 0.10. A bulge runs away down the log, then runs back. At 0.95 a GIANT violet petal-edged ring bursts out: the frog's cheeks flap, it slides back 50 px, leaves fly|short "krr" from frame 0; hollow rumble going away and back; big soft tuba-like "BWOOM" 0.95|
|2|1.30-3.20|Frog frozen, eyes huge. One slow blink. It looks at its own throat, then at the log, then tilts its head|silence, one wood-tick blink (1.8), small questioning "krr?" at 2.8 with mouth shut (no ring)|
|3|3.20-6.60|Frog leans in and makes the tiniest ring (3.40). Pause. Giant ring back (4.25). Frog springs straight up 120 px, lands under a broad leaf at its left, only eyes showing (5.2). The leaf shakes|tiny "kr"; "BWOOM"; spring "boing", soft landing, leaf rustle|
|4|6.60-10.40|One eye out, then the whole frog. It stretches its neck and calls twice, fast (7.00, 7.30). Two giant rings return (7.85, 8.15) and bounce it back two steps. It dives under the leaf again (9.2) and trembles. **BELL reminder 8.75-10.4**|"kr-kr"; "BWOOM-BWOOM"; quick patter; leaf trembling like a tiny shaker|
|5|10.40-12.60|**TWIST.** Camera pulls back 10.60-11.80. The whole log appears, and at its far end: a tiny violet bird under the same kind of leaf, trembling in exactly the same rhythm. Hold 0.8 s|music thins; a second, higher shaker joins the first; light bell-like chime 11.8|
|6|12.60-16.00|**The joke explained in one view.** Frog peeks out, tiny green ring in (12.80). Glow and bulge slide along the log, and it bursts out HUGE at the bird (13.30). Bird tumbles onto its soft tail, squeaks a tiny violet ring in (13.90); it bursts out HUGE at the frog (14.40). Both stop. Both look at the log. Both step up and lean forward to look inside (15.2-16.0); the bird stays upright, feet planted under its body, face at the opening|"kr", rising rumble, "BWOOM"; "pip!", rumble back, "BWOOM"; then a silent beat|
|7|16.00-18.20|**Hard cut: looking through the log.** Dark round tunnel, a bright circle at the far end. The bird's face leans into the circle from the side, upright. Blink, blink. Its tuft pops up and it smiles. It is small, just like the frog|soft breath, two blink ticks, warm little two-note chime on the smile|
|8|18.20-21.60|Hard cut to the wide view. Both pop up and laugh, bodies bouncing. They call together (19.00): a green and a violet ring go in from both ends, meet in the middle and burst from the knot-hole on top as one green-and-violet shower of petals (19.50). Petals drift down, both hop. **LIKE reminder 19.9-21.6**|giggles made of croaks and pips; both calls, now one chord; pop and sparkle; bouncy marimba|
|9|21.60-23.00|Now it is a game. Bird winks and ducks behind its leaf. Camera returns to the frog 21.70-22.90. **END BELL 21.9-23.3**|marimba thins out, small drum roll from 22.9|
|10|23.00-24.00|Frog giggles, takes a deep breath, cheeks grow and grow. Mouth opens at 23.90 and the green ring leaves it, straight into frame 0|long breath in, rubber stretch, "krr" starts at 23.90 and runs over the join|

## Why the loop works
First viewing: a monster in the log. Second viewing: the same shots read as two friends playing. The meaning changes, the pictures do not.

## Cause and effect (keep strict)
- Every giant violet ring is the bird squeaking in fright at the giant green ring that has just burst out on its side. The first viewing never shows this, but the timing must allow it.
- Close-view timing: ring in -> 0.30 s in the log -> out at the bird -> bird squeaks and its ring enters 0.25 s later -> 0.30 s back -> out at the frog. Total 0.85 s: 0.10 to 0.95, 3.40 to 4.25, 7.00 to 7.85, 7.30 to 8.15.
- Wide view: travel is slowed to 0.50 s so the eye can follow it (12.80 to 13.30, 13.90 to 14.40, 19.00 to the middle at 19.50, half speed on purpose).
- Rings: small one 60 px across at the mouth; giant one grows from 220 to 520 px, then fades within 0.45 s. The loudness growth is cartoon logic, not a science claim; the description must not present it as fact.
- Shape as well as colour tells the voices apart: frog = plain round ring, bird = petal-edged ring. This also works for colour-blind viewers and with the sound off.

## Reminders (owner's rule)
- Drawn icons only, no lettering, no YouTube logo, about 130 px, centred at x=540, y=230. Action never goes above y=540.
- BELL 8.75-10.4 (1.65 s, after the double blast and before the camera move): red round badge, white bell; pops in, two swings, fades. One soft ding, quieter than the "BWOOM"s.
- LIKE 19.9-21.6 (1.7 s): thumb icon fills amber with one gentle pop.
- END BELL 21.9-23.3 (1.4 s): same bell, 110 px, one swing, zero opacity from 23.3.
- Icons are in screen space, so the camera move does not touch them. Never two at once; none in the first 5 s.

## Layout
- World = screen in the close view. Log axis y=1215, diameter 230, grass line y=1330. Left mouth x=430, right mouth x=1200 (off screen in the close view). Frog centre x=250, bird centre x=1385.
- Camera is one zoom about the fixed screen point (58, 1060): `screen = F + (world - F) * s`, s from 1.00 (close) to 0.625 (wide), ease in-out, s interpolated on a log scale.
- Wide view check: log mouths at x=290 and x=772, grass line at y=1229; both characters with their knock-back fit in x 101-950.
- Close view: the log runs off the right edge on purpose (this hides the secret), but its mouth, all rings and the frog stay in x 90-960. Rings are clipped by the grass.
- All important action y 540-1460. Below y=1620 there is only grass.
- Above each log mouth: two knots with mossy "eyebrows", so the end looks a bit like a grumpy face. No teeth, no glowing eyes.
- Setting: warm late-afternoon forest glade, honey light, ferns, clover, blurred trunks. No snow, fir trees, gifts, lights, clocks or fireworks.

## Character sheet (original designs, no clothes, no props)
| Character | Size, px (world) | Colours | Shape |
|---|---|---|---|
|Frog|260 tall, 220 wide|teal-green #3FA58A, belly #F2E8C9, honey freckles #E2B04A|low pebble body, wide-set small eye bumps, big stretchable cheek pouches, short round toes; no crown, no collar, no red lips|
|Bird|228 tall, 216 wide|plum violet #8A68B5, belly #F4E6EE, beak #F0A54A|round like a plum, one curled tuft that shows mood (flat = scared, up = happy), short fan tail, stubby wings, thin legs; no thick angry eyebrows|
|Log|770 x 230|bark #8B6244, inside #3A2620, moss #7FA650|knot-hole on top at x=815; bulges by up to 14 % where a ring passes|
|Leaf shelters|two, 240 wide|#6FAE5A, vein #A9D08A|one broad leaf on a stem behind each character, bends down over it|

Eyes: dark ovals with one highlight. No spoken mouth shapes. Fear is always comic: wide eyes and a shaking leaf, never tears or pain.

## Loop
- Pose(24.000) = Pose(0.000): camera s=1.00; cheeks at maximum, mouth open; the green ring has left the mouth and moves right at the same speed; leaf upright; bird off screen; no petals, no icons.
- Match speeds too: ring, cheeks, breathing. Fern sway, light spots and clouds use whole cycles in 24 s.
- Petals from 19.50 are gone (faded) by 21.5.
- Render frames 0-719. Compute frame 720 only as a test: it must equal frame 0 pixel for pixel. Do not export it.
- Audio: the "krr" that begins at 23.90 is wrapped onto the start. No fade-out.

## Sound safety
"BWOOM" is a round, warm low note with a soft 30 ms attack: funny, not frightening. Target -16 LUFS overall, true peak at most -1.5 dB, "BWOOM" no more than 6 dB above the music. Add a layer around 200-400 Hz, or phone speakers will not play it. Pictures must tell the whole story when muted.

## Render notes (Python/cairo, two CPUs)
- Cache background and log at s=1.00 and s=0.625; redraw vectors only during the two camera moves (2.4 s in total).
- pose(t) is a pure function, no carried state, no unseeded random: two workers, half of the frames each, piped to ffmpeg.
- One function log_bulge(x, t) drives bark outline, glow through the cracks and the rumble, so picture and sound cannot drift apart.
- Rings are vector strokes with two softer copies, no per-frame blur. Shot 7 is a separate, very light scene (dark vignette, one bright circle, one face).
- Hard cuts into and out of shot 7, no cross-fades. One 6 px camera shake per "BWOOM", no flashes.
- Sound: numpy only (sines, filtered noise, plucks). No samples.
- Check stills at 0, 0.5, 0.95, 4.25, 5.2, 8.15, 11.8, 13.3, 14.4, 17.2, 19.5, 22.3, 23.9 s.

## Risks
1. **The twist is not understood.** The bird is only about 135 px tall in the wide view. Keep the area around it plain and light, and do not shorten the 0.8 s hold. Test: show it muted to one person who has not read this.
2. **The first giant ring comes at 0.95 s.** If a test feels slow, start the first ring already inside the log at frame 0 and move the answer to 0.80 (then change 23.90 too).
3. **Repetition in shots 3-4.** Each scare must look different: slide back, jump up, bounce twice. If it drags, cut 6.6-7.0 first.
4. **Too scary for small children.** Lower the "BWOOM", soften the mossy brows.
5. **Similar works** (web search 25.12, not exhaustive; YouTube itself could not be searched). No near-copy found. Being fooled by an echo or a voice is an old motif: *Buster's Echo* (animals fooled by their own echoes; nobody is there), *Little Bear* "Exploring" (scared by echoes in a cave), *The Gruff-Voiced Tree* (2017, a tree scolds passing animals). Ours differs: a real second animal, mutual fear, voices as rings, the loop as a game. Do not add a chain of visiting animals or a shouting tree.
6. **Bell on a made-for-kids video.** YouTube Help lists notifications among features not available on made-for-kids content. The bell stays because it is the owner's rule, but it may do nothing for viewers here. Owner to decide.
7. **Made for kids: yes.** Cartoon animals, simple play and music are child-directed signs in the FTC's list. Comments are off, so nothing asks for comments.

## Sources
- Similar works: kirkusreviews.com/book-reviews/ragnhild-scamell/busters-echo/print ; thetvdb.com/series/little-bear/episodes/1364411 ; en.unifrance.org/movie/45083/the-gruff-voiced-tree
- Made for kids: support.google.com/youtube/answer/9632097 ; ftc.gov/business-guidance/blog/2019/11/youtube-channel-owners-your-content-directed-children
