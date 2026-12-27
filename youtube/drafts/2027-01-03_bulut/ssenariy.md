# Short: Bu bulut fildan og‘ir — oddiy bulutda 500 tonnacha suv (25 s)
Publish: Sun 2027-01-03, 20:25 Tashkent (uploaded private, publish_at). No voice; generated music and effects only.

"|" = line break, *...* = amber words.

| # | s | Caption | Visual | Sound |
|---|---|---|---|---|
|1|0.0-2.8|Bu bulut\|*fildan og‘ir!*|Text and full picture from frame 1. A seesaw on a low dark hill: a big soft cloud on the left holds its side DOWN, one large elephant sits UP on the right, gently bobbing and flapping an ear|warm light pad; one soft wooden creak at 0.3|
|2|2.8-6.2|Ichida *taxminan*\|*500 tonna* suv bor|Hard cut. The cloud floats inside a thin amber wire cube; the cube draws itself in 0.6 s, then fine droplets start to shimmer inside the cloud. Labels "1 km" on three edges, "to‘p-to‘p bulut, sxema" below|soft line-drawing sweep, tiny water plinks|
|3|6.2-9.4|Bu nechta\|*filga teng?*|Hard cut to the seesaw, cloud side down, right side empty. Small elephants drop in and stack row by row, 10 rows, one every 0.3 s from 6.4 to 9.4; the plank eases towards level. **OBUNA reminder 7.0-9.2**|ten soft plucks, each a step higher|
|4|9.4-12.6|Taxminan\|*100 ta fil!*|The last row lands, the plank settles exactly level at 9.8 with one small wobble. Then hold: ears flap in a slow wave through the pile, the cloud breathes. Label "sxema: 1 fil = 5 tonna deb olindi"|warm chord on level, then calm pad|
|5|12.6-15.4|Nega u\|*tushib ketmaydi?*|Hard cut: no seesaw. The same cloud floats over the hills, slow drift, its soft shadow slides over the ground; one small elephant below looks up|pad thins, one questioning two-note motif|
|6|15.4-18.8|Tomchilari mayda,\|*juda sekin tushadi*|A round lens opens over the cloud: many tiny droplets sink very slowly and evenly (about 35 px/s). Label "kattalashtirilgan". **LIKE reminder 16.2-18.0**|sparse soft water plinks|
|7|18.8-21.8|Ko‘tarilgan havo\|*ushlab turadi*|The lens closes in 0.3 s. Three soft amber air streams rise from the ground into the cloud base; droplets in the cloud sink a little, then hover. The cloud stays at its height|long soft air whoosh, rising|
|8|21.8-25.0|Yengil ko‘rinadi,\|lekin…|Hard cut to the seesaw, level, the large elephant already on the right. The cloud settles gently onto the left side, which sinks; the elephant goes up to the exact scene 1 pose. **End subscribe button 22.2-24.4**. Caption reads straight on into scene 1|pad returns; the sound tail joins the opening pad|

## Layout (1080x1920, centre coordinates unless stated)

- Captions: Poppins Bold 90 px, white with amber words, centred at x 540, two lines, block y 262-480. Shrink only if wider than 896 px.
- Text area: x 90-990, y above 1620. Labels Poppins Medium 38-42 px.
- Seesaw (scenes 1, 3, 4, 8): pivot top (540, 1240), plank 880 px long and 18 px thick, x 100-980; triangle stand down to y 1400; hills below.
  - Cloud 460x360, centre x 300, resting on the plank (tilted: bottom y ~1275; level: ~1240).
  - Tilt in scene 1: 8° + 0.8°·sin(2π·t/2.5), left side down. 25 s holds exactly 10 periods.
  - Large elephant (scenes 1, 8): about 220x175, standing on the plank at x 800, facing the cloud.
  - Small elephants (scenes 3-4): 34 px column step, 36 px row step, rows centred at x 760. From the bottom: 13, 13, 12, 12, 11, 11, 10, 9, 6, 3 = exactly 100. Level pile: x 539-981, y 880-1240. The pile tilts with the plank. New elephants fade in at y 760 or lower, below the button.
  - Scene 4 label: (540, 1500).
- Cube (scene 2): front face x 210-810, y 800-1400; back face shifted +100, -90. Cloud about 540x420, centre (555, 1070). "1 km" labels at (145, 1100), (510, 1450), (925, 1390); name label (540, 1545).
- Scenes 5 and 7: cloud 640x470, centre (540, 1000); hills from y 1450. Scene 5 elephant 90 px wide at (800, 1440). Scene 7 streams at x 330, 540, 750, y 1470 up to 1245.
- Lens (scene 6): centre (540, 1060), radius 330, thin amber ring; label (540, 1465).

## Reminders (owner's rule)

- OBUNA, 7.0-9.2 s (2.2 s): small red button "OBUNA BO‘LING" at (540, 640), text 38 px; pressed at 8.0, turns grey, "OBUNA BO‘LDINGIZ". One soft click.
- LIKE, 16.2-18.0 s (1.8 s): small thumb icon alone at (168, 720), size 50; fills amber at 17.0 with a gentle pop. Clear of the caption and the lens.
- END, 22.2-24.4 s: red "OBUNA BO‘LING" at (540, 660), text 46 px. The cloud top stays below y 780 in scene 8.
- Nothing in the first 5 s; none covers a caption, label, cloud or elephant. sub_badge and like_badge in ../2027-01-02_kvadrantidlar/render.py can be reused.

## Colours

Sky #0B1030 to indigo #2A2F78, hills #080C22, cloud #EEF1FF with shade #AEB6E6, elephants #8E97BD with a light rim #C9D0EE, amber #FFB43E, text #FFFFFF, button the same red as in the earlier videos. Scenes 5 and 7 may be one step lighter towards the horizon. No pure white frame.

## Loop

- Reads: "Yengil ko‘rinadi, lekin… / Bu bulut fildan og‘ir!"
- The picture at 25.0 equals 0.0: tilt, cloud, ear, sky, hills. Cloud and elephant are in the scene 1 motion from 24.6 on, so speed matches too. Every background motion has a period that divides 25 s.
- Button gone at 24.4. Caption 8 stays to 25.0; caption 1 replaces it at the loop, no fade.

## Rules for the picture

- The weight is only the water droplets, not the air in the cloud. Always "suv"; never "har qanday bulut" or "barcha bulutlar". The cube and the name label must stay readable: they say which cloud this is.
- "500 tonna" and "100 ta fil" appear whole and always with "taxminan"; no running counter.
- The seesaw is a drawing, not an experiment: sizes are not to scale, and the plank may ease towards level as the elephants arrive.
- Scene 6: droplets do fall, slowly. Do not show them frozen, and do not call the cloud weightless. No rain. Round droplets, no teardrop shapes.
- Elephants: grown-up, simple, natural shape, four legs, no cartoon face; calm and unharmed, they land softly. They never fall off and are never squashed.
- Captions last their whole scene, fade <=0.2 s; caption 1 has no fade-in, hard cuts swap captions at once. o‘/g‘ = U+2018; non-breaking space in "500 tonna", "1 km", "100 ta", "5 tonna".

## Check frames

0.0 (text and picture complete) · 2.0 · 4.5 (all "1 km" labels clear of the cube) · 8.3 (grey button, pile below it) · 9.3 · 11.0 (level, exactly 100 elephants, label readable) · 14.0 · 17.2 (amber like, clear of lens) · 20.5 · 23.2 (end button, cloud below it) · 24.96 against 0.0 (must match) · all cuts: 2.8, 6.2, 12.6, 15.4, 18.8, 21.8.

## Facts and sources

- USGS, reopened 27.12.2026 (stored copy through the fetch tool): https://www.usgs.gov/water-science-school/science/how-much-does-a-cloud-weigh . Cumulus about 0.5 g of droplets per m³; 1 km³ = 1 billion m³; so about 500,000 kg. It counts droplets only. "551 tons" there means US short tons; ours is 500 metric tonnes.
- Why it stays up, USGS: the cloud is less dense than the drier air below it, so it floats. The page says nothing about fall speed.
- Fall speed and rising air: https://www.scientificamerican.com/article/why-do-clouds-float-when/ . Even a large 100-micron droplet falls at only about 27 cm/s, and rising air offsets that. The two explanations fit together; the density part is in the description, not on screen. This article gives about 1 million kg for its own example of the same size, so 500 tonnes is an estimate, hence "taxminan".
- **"100 ta fil" is OUR OWN arithmetic, not from a source:** 500 t / 5 t per elephant = 100. 5 t is our round assumption for one adult elephant; real weights vary.
