# Nexus mod page and installer images (CRD-058, December 2026)

Desk research for the 1.0 Nexus page and the P.H.A.T. installer images. Sat 5 Dec 2026.

## Sites checked first (LuciDin's rule: robots.txt and terms before fetching)

| Site | robots.txt | Used? |
|---|---|---|
| www.nexusmods.com, forums, wiki | blocks AI crawlers / 403 (CRD-053) | no |
| help.nexusmods.com | 404 (no file) | yes, LuciDin's OK (5 Dec) |
| github.com | 200; AI agents may read `/blob/` pages, not `/tree/` or `/raw/` | blob pages only |
| raw.githubusercontent.com | 404 | no |
| fomod-docs.readthedocs.io | 200, allows everything | yes |
| Vortex (installed copy on this PC) | local files | yes |

## Nexus mod page images

- **Not found on the help site.** Searched help.nexusmods.com for image, header and thumbnail. The two relevant articles have no
  pixel sizes, ratios, file-size limits or formats:
  - "Best Practices for Mod Authors" (article 136, updated 5 Aug 2024): thumbnails and images are often the first impression
    users get. No sizes.
  - "File Submission Guidelines" (article 28, updated 22 Nov 2026): content rules only. Images must be relevant to the mod or
    game, with no adult content and nothing that breaks copyright. No technical specs.
- **LuciDin made the Nexus page images himself** (header, preview, gallery; 5 Dec) against Nexus's own upload form, so no sizes
  were needed here.
**Folders (LuciDin, 5 Dec):** `Releases\1.0.0\Nexus images\` (outside git): `Screenshots (originals)\` is his and never
changed, `Mod page\` holds the header, preview and gallery, and `Installer\` holds working copies of the installer images (the
shipped ones are committed in `tools\release\fomod\images\`).

## Vortex's FOMOD dialog (read from the installed Vortex, `resources\app.asar` and `app.asar.unpacked\assets\css\vortex\dialog-fomod.scss`)

- The dialog is **60% of the Vortex window** wide and tall. The image sits in a box beside the option list, with the description
  text under it.
- The image is drawn with `max-width: 100%; max-height: 100%; object-fit: contain`. It is **scaled to fit and never cropped**,
  and the player can click it to zoom.
- **Which image shows:** the option that is hovered or selected shows its own `<image path>`. With none, Vortex falls back to
  the installer's `moduleImage` (`installerInfo.image.path`). So a `moduleImage` gives every page a default picture, and
  per-option images override it.
- It loads the image as a `file://` URL in Vortex's Chromium (Electron). PNG and JPEG both work. GIF and WebP would load too,
  but other FOMOD managers may not show them, so stick to **PNG or JPEG**.
- No size is enforced. The box is roughly 16:9 at common window sizes. **Planned:** 16:9, 960 x 540. JPEG (quality about 85)
  for screenshots and PNG for flat title cards. Each option image is one file, reused where options share a picture, so the
  package stays small (it is about 200 KB today).

## FOMOD 5.0 schema facts (fomod-docs.readthedocs.io, generated XSD reference)

- `<moduleImage path="..." showImage showFade height/>` is a child of `<config>` in ModuleConfig.xml, placed after
  `<moduleName>`. All attributes are optional.
- A plugin's `<image path="..."/>` sits after `<description>` and before `<files>` / `<conditionFlags>`. `path` is
  required and is relative to the package root (e.g. `fomod\images\hub.jpg`). There is no format or size constraint.
- The fomod-docs tutorial uses PNG examples and calls an option image "highly recommended", not required.

## The animated AI Use card (5 Dec)

- LuciDin's picks: the sparkle seal, its ring and ring text turning clockwise, one full turn in 10 s at 30 fps; "and I want this in
  the Installer"; wording "Ship as written". Shipped as `tools/release/fomod/images/ai-use.png`, an animated PNG (APNG), 960 x 540,
  300 frames, one shared 64-colour palette, 4.6 MB (full colour would be 17 MB; a GIF can't do exact frame times below 1/100 s).
- The builder caps an animated PNG (acTL chunk before IDAT) at 6 MB, a still at 300 KB, all pictures at 8 MB.
- Mock-ups and the other versions (5 s and 10 s at 45 fps, GIFs) are in `Releases\1.0.0\Nexus images\Installer\AI card mockups\`.

**Row for LuciDin's final Vortex pass:**

| Check | Where | Expected | If not |
|---|---|---|---|
| The AI Use card animates | Vortex installer, third page (AI Use Disclaimer), the "AI use" choice | The seal's ring and ring text turn clockwise, one turn in 10 s, looping | A viewer without APNG support shows the first frame only: the still card, which reads the same, so nothing breaks; say if so |

## What ships (commits 4c76335, afe6c4b, 1129628, 6222ff9; LuciDin, 5-6 Dec)

Two more Vortex facts found on the way (from his test runs): the orange Next button shows the **next page's name** (so he renamed
the Custom World Demo page "[REDACTED]"), and a choice without its own picture shows the installer's `<moduleImage>`; there is
none now, so those choices show no picture.

His own shots (960 x 540, originals in `External Assets\Installer\`, outside git), photo-like ones saved as JPEG quality 90:

| Page | Choice(s) | Picture |
|---|---|---|
| Main Hub Mod | Portal Hub (required) | `welcome.jpg` |
| Scrolling Text (group "Text that scrolls", 6222ff9) | We scrollin'? | `scroll.png` (his own art, 23 KB) |
| AI Use Disclaimer | AI use | `ai-use.png` (animated) |
| UE4SS, UE4SS is needed | all three | `ue4ss.png` (the UE4SS Nexus page; "Use D as is") |
| Portal Hub Config Tool | "Yes, I have it installed", "Yes, I'll download it" | `config-tool.png` |
| Portal Hub Config Tool | "No, I'll set portals up by hand" | `hub-entrance.jpg` |
| Without the config tool (group NOTICE) | I know what I'm doing | `hub-entrance.jpg` |
| The config tool in Vortex | Adding it to Vortex's Tools | none |
| Install a preset? | No Preset, thanks. I want to start fresh | `hub-empty.jpg` |
| Install a preset? | Show me the options, I'd like to start with a preset | `preset-p4.jpg` |
| [REDACTED] (Custom World Demo) | Nope, Yeah | none |
| Presets | P1 .. P4 | `preset-p1.jpg` .. `preset-p4.jpg` |
| Custom worlds are a preview | About P4 - Custom World Demo | `preset-p4.jpg` |
| Thank you; Final Word Part 1/3 to 3/3 | Thank you for installing Portal Hub; Acknowledged | `thank-you.jpg` |

12 pictures, 6.1 MB; the package (P.H.A.T. V1.02) is 6.6 MB. Last test build of the package alone (8da8040 + commit 7, in a scratch
clone): `Releases\testing\CRD-058 installer pictures test\P.H.A.T. - Portal Hub Assignment Tool V1.02.zip`, SHA-1 5fb00c41. Not
for upload; CRD-053's build for the final pass replaces it.
