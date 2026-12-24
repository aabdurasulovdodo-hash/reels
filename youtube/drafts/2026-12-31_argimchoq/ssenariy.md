# Short: The Seesaw / Arg‘imchoq (24 s, wordless)
One idea: weight alone does not win on a seesaw, distance from the middle does. No words, letters or numbers on screen. 1080x1920, 30 fps.

| # | s | Visual | Sound (all generated) |
|---|---|---|---|
|1|0.00-1.30|**HOOK.** Frame 0: bear's bottom touches the raised right end, mouse waits on the low left end. The bear sinks, **THUMP** at 0.23 (bear end hits the grass, plank and bear squash a little). Mouse shoots up in a clean arc and lands softly on the bear's nose at 1.10|soft "flump" at 0; deep THUMP 0.23; rising slide whistle; tiny "boop" 1.10|
|2|1.30-3.00|Bear goes cross-eyed at the mouse, both blink. Bear lowers a paw like a lift; mouse steps onto the plank and trots uphill to its own end|two blinks (wood ticks), light patter|
|3|3.00-5.00|Mouse jumps on its end three times (3.3, 3.9, 4.5), each time harder. Plank stays still. Mouse looks at its feet, then at the bear, who shrugs kindly|three small "tik", each a little louder; a silent beat|
|4|5.00-9.60|Friends hop up from the left and stack on the mouse's end: fox (5.4), hare (6.4), hedgehog (7.4), mouse climbs to the top (8.0). Plank only bends 8 px and creaks. All push down together at 8.6: nothing. **BELL reminder 7.2-9.2**|a rising plucked note per friend, creak, held breath|
|5|9.60-11.60|Pile wobbles and topples in slow motion, forward and right, into a deep clover cushion in front of the plank. Friends sit up at once, clover on their heads, smiling. Mouse has caught the plank edge and pulls itself back up|wobble tone, three soft "poof"s, small giggle-like chirps|
|6|11.60-13.40|Friends move behind the seesaw. Mouse alone on its high end: ears droop, shoulders sink, tail hangs. Bear sees this and tilts its head|two slow falling notes, light breeze|
|7|13.40-16.40|**TWIST.** Bear's eyes light up. Five bottom-shuffles towards the middle (13.8, 14.3, 14.8, 15.3, 15.8). Mouse's ears lift a little with each. Plank still does not move; bear stops almost exactly over the pivot|five wooden "shup"s, each higher in pitch, then silence|
|8|16.40-17.00|Bear leans in a tiny bit. The mouse's end sinks to the grass, the far end and the bear's outer foot rise. Mouse's eyes go huge|long rising creak, soft "tup" 16.92, bright chime|
|9|17.00-21.20|Joyful rocking, three full cycles of 1.4 s, driven by the bear's small leans. Friends behind bounce in time. **LIKE reminder 17.6-19.4**|bouncy marimba and soft kick, one "tup" per landing|
|10|21.20-23.50|Mouse's end is down. Friends wave and leave behind the bushes, fully hidden by 22.8. Bear looks at its old end, wiggles, moves exactly over the pivot. Mouse grins and braces. **END BELL 21.2-22.9**|music thins out, tiny drum roll from 22.9|
|11|23.50-24.00|Bear pushes off and slides through the air just above the plank, back to its end; its bottom touches at 24.00 = frame 0, so the THUMP follows immediately|happy "whee" whistle, cut by the flump and THUMP at the loop|

## Reminders (owner's rule)
- All are drawn icons with no lettering and no YouTube logo, about 130 px, centred at x=540, y=230. Action never goes above y=540.
- BELL 7.2-9.2 (2.0 s): red round badge with a white bell; pops in, swings twice, fades. One soft ding.
- LIKE 17.6-19.4 (1.8 s): thumb icon only, fills amber with one gentle pop.
- END BELL 21.2-22.9 (1.7 s): the same bell, 110 px, one swing; zero opacity from 22.9.
- Never two at once, none in the first 5 s.

## Lever physics
Pivot in the middle. Cartoon weights, in "mice" (not real animal weights). Distances are along the plank, in px from the pivot; plank half-length 400.

| Animal | Weight | Distance | Moment |
|---|---|---|---|
|Bear, on its end|40|300|**12 000**|
|Mouse, on its end|1|380|**380**|
|Whole pile: fox 10 + hare 6 + hedgehog 2 + mouse 1|19|380|**7 220**|
|Bear, leaning out in the middle|40|14|**560**|
|Bear, leaning in|40|4|**160**|

- **Scene 3:** 380 < 12 000. The mouse would have to push with about 32 times its weight.
- **Scene 4:** 7 220 < 12 000. The pile weighs under half a bear, and its slightly longer arm does not make up for that. It would need about 32 mice of weight at 380 px.
- **Scene 7:** the mouse can balance the bear only at 380 / 40 = **9.5 px** from the pivot. Shuffles: 300, 240, 180, 120, 60, 14 px. At 14 px the bear still wins (560 > 380), so the plank must stay still.
- **Scene 8:** leaning in to 4 px gives 160 < 380, so the mouse alone tips it. Not a trick of strength: the pivot carries nearly all the bear's weight. The bear's centre rises only a couple of px; the visible lift is the far end and the outer foot. Do not float the bear upwards.
- **Rocking:** centre of mass shifts between 4 px (mouse sinks, about 0.53 s) and 14 px (bear side sinks, about 0.60 s), then a short rest to fill each 0.7 s half-cycle.
- **Upright bear:** in the middle its torso stays vertical and the hinge pin is level with the plank's top. If it tilted with the plank, its high centre of mass would move far past 9.5 px and the mouse could not win.
- **Scene 11:** the push-off is exactly over the pivot (no moment), and in the air the bear does not load the plank, so the mouse's end stays down until 24.00. An ordinary slide along the plank would tip it too early, past 9.5 px.
- **Launch:** the plank throws the mouse up at about 1 150 px/s; the mouse's own leap adds sideways speed (total about 650 px/s). In flight it follows a true parabola, g = 2 450 px/s².

## Layout
- Pivot x=500, y=1230; grass y=1330; maximum tilt 14.5° (ends 100 px above or below the pivot). Everything important lies in x 90-960, y 540-1340; the bottom 300 px is only grass.
- Bear's end is on the right, mouse's on the left; both face the middle.
- Morning meadow: pale mint-to-peach sky, two soft hills, round bushes at both sides, clover cushion in front at x 170-470 (grass level, clear of the plank's landing point). No snow, fir trees, gifts, red hats or fireworks.

## Character sheet (original designs, no clothes, no resemblance to known characters)
| Character | Size, px | Colours | Shape |
|---|---|---|---|
|Mouse|80 tall + 70 tail|slate lilac #8E8AA8, belly #E9E2EE, inner ear #F0A9A0|teardrop body, one ear folded at the tip, short tufted tail; oval ears, not round black discs|
|Bear|380 tall, 330 wide|cinnamon #A8663F, muzzle #E3BE94, nose #4A2E25|pear shape, small ears set low, pale crescent on one shoulder, wide flat nose for landing; no shirt, no honey|
|Fox|210 tall|apricot #E88B4A, chest #FFF1DC, paws #6B3F35|long flat body, very wide tail with a cream stripe|
|Hare|150 + ears 70|oat #CDB592, ear tips #7A6248|round body, ears of unequal length, no buck teeth|
|Hedgehog|100 tall|cocoa #7B5B4C, face #EBCFAE|dome of rounded, leaf-like soft spines|
|Seesaw|800 x 24|honey wood #D9A35B, pivot teal #3F8F8C|rounded ends, triangular stand|

Eyes: dark ovals with one highlight. Faces carry the story: large brows, clear eye direction, no spoken mouth shapes.

## Loop
- Pose(24.000) = Pose(0.000): plank 14.5° with the mouse's end down; bear's bottom touching at 300 px, falling at about 460 px/s, arms up; mouse at 380 px, crouched, ears back; friends hidden; no icons.
- Speeds match as well as poses, so motion runs through the join. Clouds, grass, tails and blinks use whole cycles in 24 s; camera and light are back at start values from 23.5.
- Render frames 0-719. Frame 720 is computed only for the test and must equal frame 0 pixel for pixel; exporting it would repeat a frame and cause a hitch.
- Audio: the tail of the last sounds is wrapped onto the start, no fade-out.

## Render notes (Python/cairo, two CPUs)
- Draw sky, hills and bushes once to a cached surface. Only grass, plank, characters and icons are redrawn.
- Soft shading: radial gradients plus one offset shadow shape per body; contact shadows are pre-blurred sprites. No per-frame blur.
- pose(t) is a pure function with no carried state or unseeded random, so two worker processes can each render half of the frames; pipe PNG or raw frames to ffmpeg.
- One plank_angle(t) drives everything on the plank; feet and seats are placed from it, never by hand.
- Squash at most 12 %, volume kept; one 6 px camera dip at THUMP; no flashes.
- Check stills at 0, 0.23, 0.7, 1.1, 8.6, 10.3, 15.9, 16.92, 19, 23.75 s: five characters whole, no plank through a body, friends never under the falling end, nobody looks hurt.
- Sound is synthesised in numpy: sines, filtered noise, simple plucks. No samples.
