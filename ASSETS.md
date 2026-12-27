# Assets and credits

## Images in `art/`: CC0 1.0, AI-generated

All 64 images (8 portraits, 8 big portraits, 8 mini portraits, 8 squad crests, 4 report banners and 1 select-screen banner, each in five shapes, 7 heading labels) were generated locally with an open-weight image model,
then post-processed by the scripts in `scripts/art/`. They are dedicated to the public domain under
[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) (full text: `art/LICENSE`).
Use them for anything; no credit required.

AI-generated images may not be eligible for copyright in some jurisdictions. CC0 states our intent
plainly either way. This file is a record of how the images were made, not legal advice.

### How they were made

| Step | What | Where |
|---|---|---|
| 1. Generate | Text-to-image only, except the thief (see [The thief's clothes](#the-thiefs-clothes)). No reference image, photo or screenshot was used as input (empty latent). | `scripts/art/generate.py` + `scripts/art/prompts.json` (exact prompt, seed, sampler, batch index of every image) |
| 2. Portraits | Crop to 8:9, cut the character out of its plain background, paint a new background (glow, rays, bokeh, stars), add a gold cut-corner octagon frame with corner gems and a translucent class-colored glow, outside it transparent (RGBA, 256 colors stored as PNG type 6; 192x216, simplified for the sidebar: 4 bevel bands, thin margin, no rivets or stars). The same steps at 2x size with the full frame (8 bevel bands, rivets, four-point stars in a wide transparent margin; 384x432) give `portrait-big-<class>.png` for the report page | `scripts/art/decor.py` |
| 3. Crests | The model draws a black silhouette only; the shield, colors and shadow are drawn by code | `scripts/art/crest_compose.py` |
| 4. Banners | The model draws one scene per banner (hill, camp, tavern map, scout ridge, guild hall notice board; 1280x320 each); code shrinks it to 320x80, reduces it to 48 colors, draws the title in gold pixel letters, and enlarges the result x3 (nearest) to 960x240 (`banner-<slug>.png`, 4:1). `banner-<slug>-<k>x1.png` (k = 5..8, 960 wide, 192/159/138/120 high) are the same scene with rows cut off at a per-scene offset and the title centered in the new height; the report page picks the shape closest to the right column. The party select screen uses its own set, `banner-select` (titled `Party Select`, guild hall notice board) with the same five shapes | `scripts/art/banner_compose.py` |
| 5. Labels | Not model-generated: code draws the 7 small-heading labels of the report page's left column (`label-took`, `waited`, `asked`, `files`, `work`, `where`, `running`) from a hand-drawn 5x7 pixel font defined in the script, with a dark outline, a glow in the label's color, a pixel gem and a fading tab plate. One terminal row tall, 44 px high and 20 px per cell wide (8, 10, 9, 9, 8, 9, 11 cells), RGBA | `scripts/art/labels.py` |
| 6. Mini portraits | Not model-generated: code shrinks each `portrait-<class>.png` to 48x54 (Lanczos, 256 colors, RGBA) as `portrait-mini-<class>.png`, the 2 x 1 cell portrait of a one-row lead on the party select screen. A separate small file keeps each send about 7.7 KB instead of 66 KB | `scripts/art/mini.py` |

Steps 2 to 4 reproduce `art/` byte-for-byte from the raw images; steps 5 and 6 need no raw images. The raw images (22 PNGs) are kept
out of the repository so plugin installs stay small. Each GitHub release attaches them as
`party-hud-raw-art.tar.gz`; extract it into `scripts/art/` to rerun steps 2 to 6 without ComfyUI, or regenerate
them with step 1. Regenerating on different hardware or ComfyUI versions may give slightly different pictures.
Prompts describe generic fantasy roles ("swordsman", "cleric", "lion head silhouette") and do not name
any existing game, character or artist.

### The thief's clothes

The thief's raw image is not text-to-image like the others. It is this project's first thief, who wore plate armor and
swords, with only the clothes redrawn by the same local model. The one reference image is our own picture:

1. `portrait-thief-armor` in `prompts.json` is that first thief, made by step 1 like the other classes.
2. `scripts/art/thief_cloth.py` paints a rough cloth tunic, collar and strap ends over the armor and removes the swords
   (`raw/thief-cloth-draft.png`).
3. The model redraws that draft: the `thief-cloth-edit` job in `prompts.json`, with the draft as its reference image.
4. The script matches the colors of the new clothes to the first thief, puts the first thief's hood, hair, face and mask
   back pixel for pixel, and writes `raw/portrait-thief.png`. Steps 2 and 6 above then treat it like the other classes.

The script needs `raw/portrait-thief-armor.png` and `raw/thief-cloth-edit.png`; both are among the 22 raw images, and it
runs step 3 only when the second is missing. Archives released before this change do not have them, and their
`raw/portrait-thief.png` is the armored thief.

### Font

Banner titles use Noto Serif Bold (`noto-fonts` package, SIL OFL 1.1 without Reserved Font Name). It is
used only by `scripts/art/` when drawing the banners; no font file is distributed with the plugin.

### Models (all run locally through ComfyUI)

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
