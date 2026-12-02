# Bundled fonts

The web UI does not load fonts (or anything else) from a CDN. These files are
served by Flask from `/static/fonts/`.

| File | Family | Weight | Subset |
| --- | --- | --- | --- |
| `noto-sans-cyrillic-{400,600,700}.woff2` | Noto Sans | 400 / 600 / 700 | Cyrillic |
| `noto-sans-latin-{400,600,700}.woff2` | Noto Sans | 400 / 600 / 700 | Latin |
| `noto-color-emoji-400.woff2` | Noto Color Emoji | 400 | Only the emoji used by `templates/` and `static/js/` |

The WOFF2 files were taken from the `@fontsource/noto-sans` and
`@fontsource/noto-color-emoji` packages. The emoji font is subset to keep the
asset tiny (about 21 KB); regenerate it with FontTools when adding a new emoji
to the UI:

```bash
pyftsubset NotoColorEmoji.ttf \
  --text="⏳↩⚔⚙⛺✏❌️🌲🏘🏰💾📦🔄🗺‍" \
  --flavor=woff2 \
  --output-file=noto-color-emoji-400.woff2
```

Both families are licensed under the **SIL Open Font License 1.1**:

- `LICENSE-Noto-Sans.txt`
- `LICENSE-Noto-Color-Emoji.txt`

Upstream projects:

- <https://github.com/notofonts/latin-greek-cyrillic>
- <https://github.com/googlefonts/noto-emoji>
