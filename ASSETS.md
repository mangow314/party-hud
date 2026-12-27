# Assets and credits

## Images in `art/`: AI-generated, CC0 1.0 except the thief

`art/` has 64 images (8 portraits, 8 big portraits, 8 mini portraits, 8 squad crests, 4 report banners and 1 select-screen banner, each in five shapes, 7 heading labels). 61 of them were generated locally with an open-weight image model or drawn by code,
then post-processed by the scripts in `scripts/art/`. They are dedicated to the public domain under
[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) (full text: `art/LICENSE`).
Use them for anything; no credit required.

The other 3, `portrait-thief.png`, `portrait-big-thief.png` and `portrait-mini-thief.png`, were made with Google's
Gemini web app from a reference image. The CC0 dedication above does not cover them; see
[The thief portraits](#the-thief-portraits).

AI-generated images may not be eligible for copyright in some jurisdictions. CC0 states our intent
plainly either way. This file is a record of how the images were made, not legal advice.

### How they were made

This table is about the 61 images other than the thief portraits; those go through steps 2 and 6 too, but start from a
different picture.

| Step | What | Where |
|---|---|---|
| 1. Generate | Text-to-image only. No reference image, photo or screenshot was used as input (empty latent). | `scripts/art/generate.py` + `scripts/art/prompts.json` (exact prompt, seed, sampler, batch index of every image) |
| 2. Portraits | Crop to 8:9, cut the character out of its plain background, paint a new background (glow, rays, bokeh, stars), add a gold cut-corner octagon frame with corner gems and a translucent class-colored glow, outside it transparent (RGBA, 256 colors stored as PNG type 6; 192x216, simplified for the sidebar: 4 bevel bands, thin margin, no rivets or stars). The same steps at 2x size with the full frame (8 bevel bands, rivets, four-point stars in a wide transparent margin; 384x432) give `portrait-big-<class>.png` for the report page | `scripts/art/decor.py` |
| 3. Crests | The model draws a black silhouette only; the shield, colors and shadow are drawn by code | `scripts/art/crest_compose.py` |
| 4. Banners | The model draws one scene per banner (hill, camp, tavern map, scout ridge, guild hall notice board; 1280x320 each); code shrinks it to 320x80, reduces it to 48 colors, draws the title in gold pixel letters, and enlarges the result x3 (nearest) to 960x240 (`banner-<slug>.png`, 4:1). `banner-<slug>-<k>x1.png` (k = 5..8, 960 wide, 192/159/138/120 high) are the same scene with rows cut off at a per-scene offset and the title centered in the new height; the report page picks the shape closest to the right column. The party select screen uses its own set, `banner-select` (titled `Party Select`, guild hall notice board) with the same five shapes | `scripts/art/banner_compose.py` |
| 5. Labels | Not model-generated: code draws the 7 small-heading labels of the report page's left column (`label-took`, `waited`, `asked`, `files`, `work`, `where`, `running`) from a hand-drawn 5x7 pixel font defined in the script, with a dark outline, a glow in the label's color, a pixel gem and a fading tab plate. One terminal row tall, 44 px high and 20 px per cell wide (8, 10, 9, 9, 8, 9, 11 cells), RGBA | `scripts/art/labels.py` |
| 6. Mini portraits | Not model-generated: code shrinks each `portrait-<class>.png` to 48x54 (Lanczos, 256 colors, RGBA) as `portrait-mini-<class>.png`, the 2 x 1 cell portrait of a one-row lead on the party select screen. A separate small file keeps each send about 7.7 KB instead of 66 KB | `scripts/art/mini.py` |

Steps 2 to 4 reproduce these images byte-for-byte from the raw images; steps 5 and 6 need no raw images. The raw images (21 PNGs) are kept
out of the repository so plugin installs stay small. Each GitHub release attaches them as
`party-hud-raw-art.tar.gz`; extract it into `scripts/art/` to rerun steps 2 to 6 without ComfyUI, or regenerate
them with step 1. Regenerating on different hardware or ComfyUI versions may give slightly different pictures.
Prompts describe generic fantasy roles ("swordsman", "cleric", "lion head silhouette") and do not name
any existing game, character or artist.

### The thief portraits

The thief wears cloth instead of the plate armor of the first version. The picture was drawn by a hosted, closed model
from a reference image, so nothing above about local models, text-to-image only or seeds applies to it.

1. Reference image: the previous `art/portrait-big-thief.png` (made by the steps above) at 2x on a white 1024x1024
   square. Code filled the sword hilts behind the shoulders with the purple background and drew a flat draft of a strap
   and a dagger on the chest.
2. Generation: Google's Gemini web app, 2026-12-27, from that reference image and the prompt in
   `scripts/art/thief_cloth_prompt.txt`. It returned one 2048x2048 JPEG. The app shows no seed or sampler and the model
   version was not recorded, so this step cannot be repeated exactly.
3. `scripts/art/thief_cloth.py` cuts the character out of the frame Gemini redrew, takes the tip of the hood from the
   first version's raw image (`portrait-thief-armor` in `prompts.json`), continues the cloth past the old frame edge
   (the small portrait shows a little more of the picture) and writes `raw/portrait-thief.png`.
4. `scripts/art/decor.py` and `scripts/art/mini.py` then add the background, glow and frame and shrink it, exactly as for
   the other seven classes.

Steps 3 and 4 reproduce the three files byte-for-byte from two raw images, `raw/thief-cloth-gemini.jpeg` and
`raw/portrait-thief-armor.png`. Archives released before this change do not have these two; their
`raw/portrait-thief.png` is the armored thief, so running `decor.py` on one of them brings the armored thief back.

License: not settled. The [Google Terms of Service](https://policies.google.com/terms?hl=en-US) (effective July 30, 2026)
say "Google won’t claim ownership over that content" about original content generated with its services, but also forbid
"using AI-generated content from our services to develop machine learning models or related AI technology", a limit
CC0 does not have. This project therefore makes no CC0 claim for these three files.

### Font

Banner titles use Noto Serif Bold (`noto-fonts` package, SIL OFL 1.1 without Reserved Font Name). It is
used only by `scripts/art/` when drawing the banners; no font file is distributed with the plugin.

### Models (all run locally through ComfyUI; not used for the cloth thief)

| Model | File | License | Source |
|---|---|---|---|
| FLUX.2 [klein] 4B (Black Forest Labs), step-distilled | `flux-2-klein-4b.safetensors` | Apache-2.0 | [model card](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B), [license table](https://github.com/black-forest-labs/flux2#readme) |
| Qwen3-4B (text encoder) | `qwen_3_4b.safetensors` | Apache-2.0 | [model card](https://huggingface.co/Qwen/Qwen3-4B) |
| FLUX.2 autoencoder (VAE) | `flux2-vae.safetensors` | Apache-2.0 | [flux2 README, "FLUX.2 autoencoder"](https://github.com/black-forest-labs/flux2#readme) |

The three files were downloaded from [Comfy-Org/flux2-klein](https://huggingface.co/Comfy-Org/flux2-klein)
(repackaged for ComfyUI, Apache-2.0). Note: the 9B [klein] models and FLUX.2 [dev] use the FLUX
Non-Commercial License; they were **not** used.

Tools: [ComfyUI](https://github.com/comfyanonymous/ComfyUI) (GPL-3.0; the license covers the program,
not the images it produces), [Pillow](https://python-pillow.org/) and NumPy for post-processing.

## Icons

Icons are characters from [Nerd Fonts](https://www.nerdfonts.com/) (mostly Material Design Icons).
No font files are bundled; you need a Nerd Font installed. Nerd Fonts and its icon sets are
distributed under their own licenses (SIL OFL 1.1, MIT, Apache-2.0 and others; see the
[Nerd Fonts license](https://github.com/ryanoasis/nerd-fonts/blob/master/LICENSE)).

## Ideas borrowed

- Final Fantasy Resonance (Square Enix): playing it gave the idea of showing agents as party members with
  portraits, HP and SP. Only the idea was borrowed; the layout (a vertical sidebar of squads and cards) is party-hud's
  own. No names, art, icons or interface assets from the game are used, and the image prompts name no game.
  party-hud is not affiliated with or endorsed by Square Enix.
- [herdr](https://github.com/herdrdev/herdr) (Apache-2.0): agent status at a glance.
- [workmux](https://github.com/raine/workmux) (MIT): party-hud reads workmux's pane status
  (`@workmux_pane_status`) when present.
- The row/column diacritics for Kitty Unicode placeholders follow the
  [Kitty graphics protocol](https://sw.kovidgoyal.net/kitty/graphics-protocol/#unicode-placeholders) specification.

## Development

The code was written with AI coding assistants (Anthropic Claude via Claude Code), reviewed and
tested by the author.
