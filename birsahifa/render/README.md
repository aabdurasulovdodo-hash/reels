# Reel engine (@harkuni_birsahifa)
`python3 reel.py script.json out.mp4 [--preview] [--from s --to s]` ; one still: `--still 12.4 out.jpg`
Files: `sdf.cpp` (3-D renderer, auto-compiled with g++ into /tmp), `engine.py` (scene, camera, grading), `chars.py` (otaxon, yigit, hands, phone), `sets.py` (sets A-E), `reel.py` (CLI, texts, cross-fades). Output has no audio.

## script.json
```json
{"duration": 33.0, "fade_out": 0.4,
 "shots": [
  {"set": "A", "start": 0.0, "end": 4.0, "xf": 0.3, "tracks": {"look": [[1.8,0],[2.5,1]], "reach": [[2.4,0],[3.4,1]]}},
  {"set": "B", "start": 4.0, "frame": "wide", "cars": [1.2, 2.6]},
  {"set": "C", "start": 8.0, "lines": [{"text": "Pul keldi.", "row": 2, "page": 0, "t0": 0.4, "t1": 1.3}], "flips": [3.1]},
  {"set": "D", "start": 13.0, "caller": "O‘g‘lim"},
  {"set": "E", "start": 16.0, "end": 20.0}],
 "texts": [{"text": "Otaning *daftari*", "start": 0, "end": 3.5, "y": 260, "size": 84, "color": "white", "plate": false}]}
```
* Shot `start`/`end` and text `start`/`end` are absolute seconds. Everything INSIDE a shot (`tracks`, `lines.t0/t1`, `flips`, `cars`) is seconds from the shot's start. `end` defaults to the next shot's start. `xf` = cross-fade in (0 = hard cut).
* `tracks`: number or [[time, value], ...] with smooth easing.
  A: look (-1..1, 1 = at phone), reach 0..1, ring 0..1, glow, down (gaze lowered), smile, brow, warm (light), push (camera)
  B: look (1 = towards camera), sad, pitch, push; `frame`: wide | close; `cars`: times a car passes
  C: push, follow, warm; `lines`: row 0..7, page 0.., optional x, size, ink; `flips`: page turn times (0.8 s each; the hand leaves 0.4 s before and is back 0.95 s after, so end a line 0.4 s before a flip and start the next one 1 s after it)
  D: ring (1 = ringing, vibrates 1.05 s of every 1.5 s, counted from the shot's start), push, warm
  E: lift, smile, brow, mouth, warm, push. Defaults: phone at ear 1.1 s, smile 1.4-2.5 s; the shot needs 3.5 s or more
* `texts`: `*word*` = yellow, `\n` = line break, wraps at 90 px margins, size >= 64, `color` white | warm | #hex, `plate` = dark plate, `y` = top of the first line in px.
  Free areas: A, B-wide y 220-480; C y 1150-1450; D y 1250-1450 with plate; E y 1200-1450 with plate (the face fills the top).

## Added 2026-12-22
* A: `"frame": "mid"` (closer angle), `"notebook": ["line", ...]` (open notebook on the table), track `call` 1 = phone at his ear, soft talking and nodding.
* B: `"glow_phone": true` (lit phone in his hand), `"still": true` (stands), `"yaw"`, `"phase"` (which part of the street); tracks `read` 1 = eyes on the phone, `lower` 0..1 = phone lowered, `gx`.
* C: tracks `zoom` (>1 = wider), `x` (camera shift). Lines shorter than 0.2 s or finished before 0 are treated as already written; the pen ignores them.

## Added 2026-12-23
* Set G: father and son side by side at the table. `frame`: wide | hands | face; `hand_back`: when the son's hand leaves the gift; `phase`: idle-motion offset; tracks gift, sit, hold (0..1), look_f, look_s (1 = at each other), mouth, smile, smile_s, sad, warm, push. Free text area in wide: y 200-450.
* `sound_ovozli.py script.json voice.wav out.wav`: owner's voice + own music + effects, -16 LUFS; needs `"voice"` in script.json (written by the draft's `ovoz.py`).

## Added 2026-12-24 (`sets2.py`)
* P: smartphone held in his hand (`grip`), crisp live screen. `ui`: [[time, state], ...] with ring | talk | voice | pay | stop | hang | ended | list | dial | secret; `bubble` [time, text], `tap` [times], `play` [t0, t1], `hl`. Keep screen content above tex y 900 (captions sit at y 1215+). Top y 200-380 is free for badges.
* U: `frame` man (faceless "Begona", `red` = time the light turns red) | screen (monitor copying a voice line between `t0` and `t1`).
* B: `"ear": true` = smartphone at his ear, track `smile`. G: `"no_gifts": true`.
* script `badges`: [{"kind": "sub" | "like", "start", "end", "x", "y"}]; `sfx`: [[time, ring | tap | pop | dial | hit | chime, gain]]; `music`: {"stop", "back", "warm"} (sound_ovozli.py: minor first part, warm end).

## Added 2026-12-24, evening (`sets3.py`)
* M: own-design chat on the phone in his hand. `chat`: {name, date, old: [[me|him, text]], msgs: [[t, me|him, text]], type: [[t0, t1, text]] (t1 <= 0 = already typed), del: [t0, t1] (letter by letter), typing: [t0, t1], pulse, tap}. Tracks push.
* B: `who`: dost (friend: mustard cap, green hoodie) | split (both, side by side) | two (back to back; `unsent`: [t, text] = floating unsent message above them, `p0` continues the camera push of the previous shot).
* script `end_sub`: {start, y}: subscribe button pops in, a 3-D hand presses it at start + 1.05, turns green with a tick and particles. Needs 2.5 s. sfx to add: pop at start, tap at +1.05, chime at +1.13.

## Added 2026-12-25 (`sets4.py`, MANZIL serial)
* T: night taxi. `frame`: front (through the windscreen, TAKSI sign) | driver | rear (the stranger) | mirror (his eyes in the mirror) | lap (bag, trembling hands, brush) | key (`who`: usta | haydovchi, same framing = match cut; `glint` time). `phase` = clock offset of lamps and lights.
  Tracks: look (driver to the mirror), shock, mouth (driver), mouth_u, eyes, lean (stranger), rise (key), dark, push.
* script `part`: "1/5" = corner mark. `music.dark`: true = minor to the end. sfx: jingle, rise.

## Added 2026-12-25, 2nd part of MANZIL (`sets4.py`)
* T frames: photo (child's drawing of the family on the dashboard) | duo (both men, track `near` 0..1 = he leans to the driver's ear). lap + `"cuff": 1` = close view of his sleeve. Track `turn` 0..1 (mirror) = the car turns into another street.
* script `sleeve`: 2.3 = soot smears on the stranger's sleeves (also the noise offset). sfx: tick (turn signal).

## Added 2026-12-26, 3rd part of MANZIL (`sets5.py`, `sound_sirli.py`)
* K: the driver's phone calling "Xotinim". `ui`: [[time, call | miss]], `n` (missed-call number), `tap`. Captions at y 1385+.
* T frames: pedal (`press` = boot hits the brake) | lock (`press` = door knob drops, red light). lap + `"hands": 1` = close view of both hands, track `lamp` 0..1 = light on them.
* T shot options: `"soot": 1` = his hands are black with soot (parts 3-5); `"still": 1` = the car stands (use phase .94 for good light); `"brake"`: second when it starts to stop. Tracks: bow (he lowers his head), dive (both lean forward).
* `sound_ovozli.py script.json voice.wav out.wav --sirli [--stems]`: atmosphere for MANZIL 2-5, parameters in script `"sirli"` (see the head of `sound_sirli.py`); prints the measurements. Extra sfx: dial, brake, lock, knock, key, door.

## Added 2026-12-27, 4th part of MANZIL (`sets6.py`)
* H: the driver's house. `frame`: yard (whole house, lit window, no smoke; tracks lights = headlights, hush = darker) | flue (chimney mouth from above, `what` brush | rag | shut, `day`: 1 = the usta's memory, track put 0..1 = rag pushed in) | stove (fire behind the iron door) | door (`knock` [times], track put 1 = fist at the door, 0 = gone).
* T pedal + `"gas": 1` = right pedal. K + `"caller": "tez"` = call to 103.
* Caption y: rear / yard 1380, flue 1400-1450, stove 1450.

## Added 2026-12-28, 5th part of MANZIL (`sets7.py`)
* H frames: turnkey (tracks put = key goes in, open = it turns) | opendoor, window (track open) | grip (small hand on the father's finger, track put) | face (outside; `who` haydovchi | usta, `doc` 1 = medic's shoulder; tracks turn, gx, gy, bow, brow, sad, smile, talk, shut, amb) | kid | family. T frame dash = the driver's key under the drawing.
* H yard: `"opened": 1` = door and windows open, `"view": "up"` = chimney and snow; tracks amb (ambulance light), dawn (morning, smoke from the chimney). H stove: track fire 1..0.
* Women and children: keep smile <= .25 (above that teeth show). `chars.BROW` = brow thickness.
