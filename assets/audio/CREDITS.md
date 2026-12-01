# Audio sources

All bundled source recordings are released under CC0 1.0. No paid or restricted library is included. Original download pages were checked on 2026-12-01.

| Author | Original collection | License | Used for |
| --- | --- | --- | --- |
| Kenney Vleugels / Kenney.nl | [50 RPG Sound Effects](https://opengameart.org/content/50-rpg-sound-effects), [official RPG Audio](https://kenney.nl/assets/rpg-audio) | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) | Footsteps, blade swish, cloth/dash, body hit, inventory, page turn, quiet interface click |
| rubberduck | [100 CC0 metal and wood SFX](https://opengameart.org/content/100-cc0-metal-and-wood-sfx) | CC0 | Heavy gate, metal guard, slam, statue cracking |
| JaggedStone | [Magic Spell SFX](https://opengameart.org/content/magic-spell-sfx) | CC0 | Lich projectile, concentration, interruption, ritual burst, item use, completion |
| yd | [Dungeon Ambience](https://opengameart.org/content/dungeon-ambience) | CC0 | Previous unused field ambience: `dungeon002_0.ogg`, retained as `dungeon.ogg` |
| Paul Wortmann | [Dark Cavern Ambient](https://opengameart.org/content/dark-cavern-ambient) | CC0 | Previous unused battle ambience: `dark_cavern_ambient_002.ogg`, retained as `battle.ogg` |
| CogFireStudios | [Hit Swing Sword](https://freesound.org/people/CogFireStudios/sounds/547038/), [Hit Impact Sword 3](https://freesound.org/people/CogFireStudios/sounds/547042/) | CC0 | Heavy player greatsword swing and impact |
| Fission9 | [Hiking Boot Footsteps on Stone](https://freesound.org/people/Fission9/sounds/521590/) | CC0 | Individual stone footfalls for the approved armored walk |
| HaelDB | [Footsteps Leather, Cloth, Armor](https://opengameart.org/content/footsteps-leather-cloth-armor) | CC0 license option | Restrained armor movement layered over stone footfalls |

| spookymodem | [Chest Opening.wav](https://freesound.org/people/spookymodem/sounds/202092/) | CC0 | Approved initial chest latch click |

## Adaptation

Previous sourced music OGG files are unmodified and retained; current original music loops are documented below. SFX are edited for the game's darker mix: mono PCM16 at 44.1 kHz, silence trimmed, pitch lowered, treble softened, normalized to 0.82 peak with short entrance/exit fades. Layered cues combine only the above CC0 recordings.

| Cue | Source files |
| --- | --- |
| step0 / step1 | Fission9 stone footsteps + HaelDB `step_metal*.ogg`, approved stone + armor mix with low-frequency EQ; shortened pre-roll and short fades for animation contact sync |
| swing | CogFireStudios `Hit Swing Sword` (547038), approved heavy variant: 76% pitch with a quiet 57% low-air layer, bass shelf, soft saturation and fades |
| greatsword_hit | CogFireStudios `Hit Impact Sword 3` (547042) at 78% pitch, rubberduck `metal_slam_01.ogg` filtered low thud, short synthesized 82→44Hz sub thump; first 0.11s trimmed to align the impact transient |
| dash | Kenney `cloth2.ogg` |
| hit | Kenney `chop.ogg` + rubberduck `metal_hit_02.ogg` |
| guard | rubberduck `metal_hit_01.ogg` |
| slam | rubberduck `metal_slam_01.ogg` + Kenney `chop.ogg` |
| cast | JaggedStone `magical_1_0.ogg` |
| spell_hit | Original synthesized heavy-void impact, approved candidate 2; see below |
| charge | Original synthesized gathering energy, approved candidate 1, refined edition below |
| interrupt | JaggedStone `magical_2.ogg` |
| ritual_burst | JaggedStone `magical_5.ogg` + rubberduck `metal_slam_01.ogg` |
| chest | spookymodem `Chest Opening.wav` (202092), approved opening click only: source 0.12–0.57s, unchanged pitch/gain, 3ms edge fades |
| loot | Kenney `handleCoins.ogg` |
| item | Kenney `cloth1.ogg` + JaggedStone `magical_7_0.ogg` |
| gate | rubberduck `metal_open_01.ogg` lowered to 78% pitch, with `metal_slam_01.ogg` at 1.32s |
| stone | rubberduck `wood_cracking_01.ogg` lowered to 65% pitch |
| complete | JaggedStone `magical_3.ogg` |
| book / ui | Kenney `bookFlip2.ogg` / `metalClick.ogg` |

The manifest includes original file SHA-256 hashes, cue durations, playback levels and retrigger cooldowns. CC0 adaptations do not restrict reuse of the underlying recordings.

Greatsword originals were obtained from the author's public high-quality preview files under CC0; their URLs are in `cogfire-sources.json`. The approved heavyweight edits are documented in `heavy-variant-notes.json`. The older `swing.wav` is retained as an unused previous asset.

Footstep provenance and timing are recorded in `armored-steps-source.json`. New cues are `armored-step0.wav` and `armored-step1.wav`; older `step0.wav` and `step1.wav` remain unused previous assets. The gait plays on frames 0 and 4 of the unchanged 8-frame, 1-second walk cycle, with no distance-based retrigger.

The chest cue uses the approved 0.45-second stereo PCM16/44.1kHz public HQ preview crop, preserving its pitch and gain. It plays once when a closed chest begins opening; reopening its loot window does not retrigger it. The previous `chest.wav` remains unused.

## Original synthesized field lich cast

`lich-field-cast.wav` is the approved heavy-void candidate 2: original procedural synthesis from filtered noise, descending oscillators, short delay tails and saturation, with no external recordings. Mono PCM16 at 44.1kHz, duration 1.4 seconds. It is used only when a field lich creates its projectile; turn-based `cast` remains unchanged.

## Original synthesized lich impact

`lich-impact-heavy.wav` is approved impact candidate 2: original procedural synthesis from a descending low pulse, filtered noise burst, short transient, unstable harmonic tail and short delays, with no external recordings. Mono PCM16 at 44.1kHz, duration 1.1 seconds. The `spell_hit` cue uses this file for field projectile hits, obstacle collisions, range expiry and turn-based projectile hits. The previous `spell_hit.wav` remains unused.

## Refined lich audio (current runtime assets)

The current `lich_field_cast`, `spell_hit` and `charge` cues use `lich-field-cast-refined.wav` (1.4s), `lich-impact-refined.wav` (1.1s), and `lich-charge-refined.wav` (2.8s). These rebuild approved cast 2, impact 2 and charge 1 from original procedural synthesis with no external recordings. Broadband noise, detuning and harsh transients are reduced; saturation is removed. Subsonic energy and hiss are filtered, with restrained stereo early reflections and a centered low-frequency body. Synthesis runs at 88.2kHz, filtered down to 44.1kHz stereo; runtime PCM16 files use triangular dither. PCM24 masters were retained in the authoring workspace. `lich-audio-refinement.json` records the processing. Earlier cast, impact and charge assets remain unused previous versions. Only field casting changes; turn-based `cast`, concentration interruption and ritual explosion cues retain their existing audio.

## Current original background music

`field-forgotten-halls-loop.ogg` (32 seconds) and `battle-tension-loop.ogg` (38.4 seconds, 64 beats at 100 BPM) use the approved refined procedural compositions, with no external recordings or borrowed melodies. Notes and short room tails wrap around the full musical period. A tiny 20ms endpoint correction preserves the bar length without a repeated fade or gap. Stereo 44.1kHz Vorbis quality 8 encodes PCM24 masters. The existing whole-track `repeat_play()` repeats indefinitely; `bgm-loop-notes.json` records the exact sample lengths. Previous `dungeon.ogg` and `battle.ogg` remain unused assets.

## Current effect room and decay pass

All 22 active SFX cues now point to `*-room.wav` variants of the previously documented recordings and original syntheses. `sfx-room-notes.json` maps each current file back to its source. Direct attacks retain their timing and gain; damped low-level reflections add 55–420ms tails according to cue type. Short footsteps, chest and UI use restrained rooms; magical cues have longer decay. Charge starts with a 100ms ramp and fades out over 180ms during interruption/completion. The swing uses late reflections to preserve its 0.13-second strongest window and existing animation synchronization. Background loops and levels are unchanged.

## Lich ritual completion, approved candidate 1

`ritual_complete` now uses `ritual-complete-polished.wav`, the approved original synthesized dark-rupture candidate 1. Stereo PCM16/44.1kHz, duration 2.535011 seconds, derived from its PCM24 master. The pressure lead is shortened by 45ms to keep the main impact near the damage event; subsonic energy and harsh highs are filtered, with subdued stereo reflections, an 8ms entrance and a 350ms cosine release. No external recordings, clipping or dynamic compression. `ritual-complete-polish-notes.json` documents both authored candidates; candidate 1 is installed. The shared normal projectile impact retains the previous `ritual_burst` cue, while the new cue plays only on completed ritual damage, including the debug preview. Charge fade-out remains 180ms.

## Lich normal impact without chime

`ritual_burst` uses `lich-normal-impact-no-chime.wav`: the prior rubberduck `metal_slam_01.ogg` layer at 58% pitch and its original relative gain, with the JaggedStone `4.ogg` musical magic layer omitted. The previous filter, normalization reference and restrained decay are retained, so this removes the rising chime without boosting the remaining impact to fill its place. Only the normal attack cue changes; `ritual_complete` and the cast cues are unchanged.

## Sustained charge and common lich attack sound flow

`charge` now uses `lich-charge-sustain-loop.wav`, cut from 0.65–2.35s of approved refined charge candidate 1, with a 180ms overlap and 15ms endpoint correction. SDL loops the sustain indefinitely, fading in once for 100ms and out for 180ms. The normal attack starts charge after the defense choice begins its animation and uses the approved `ritual_complete` explosion at contact, including guard/dodge. The dedicated focus pattern loops until interruption, completion or death. Loop voices belong to their battle and fade out when it is replaced. `lich-charge-loop-notes.json` records sample count and processing.

## Current player steel-armor hit

`hit` uses `player-hit-steel-polished.wav`, based on approved displayed candidate 2: Kenney Impact Sounds `impactPlate_heavy_002.ogg` (CC0, https://kenney.nl/assets/impact-sounds). Original pitch and timing remain. Subsonic energy and sharp highs are gently filtered, with short damped stereo reflections, a 1.5ms entrance and 140ms release. No synthesized bass, drum, saturation or compression. PCM24 working master and dithered PCM16 runtime export; source hash and duration are in `player-hit-steel-source.json`. Replaces `hit-room.wav` for actual player damage in field and turn-based combat; guard/dodge retain their own cues.

## Main menu cricket ambience and default mix

`title-crickets-slow-loop.ogg` derives from Wolfgang_ / Ted Kerr, Crickets Ambient Noise - loopable (CC0), https://opengameart.org/content/crickets-ambient-noise-loopable . The approved original is slowed to 80% tempo with pitch preserved, and joined with a 250ms overlap and 15ms endpoint correction. No synthesized wind or new layers are added. It plays only in the main title and its settings overlay. All default SFX and music gains are balanced by measured integrated loudness and true-peak ceilings; approved effect waveforms, reaction timing and user volume percentages are unchanged. `default-mix-balance.json` records old/new gains and source details.
