# KCrazyZ的汉化MOD管理器 / WH3LM

**Current version: V0.7.1 (Public Beta / Pre-release)**

[简体中文说明](README.md) · [Changelog](CHANGELOG.md) · [Test report](TEST_REPORT.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)

WH3LM is a standalone Windows desktop tool for **Total War: WARHAMMER III** (it is *not* an in-game mod).
It scans the mods and Chinese localization patches already present on your PC, estimates which localization patch best covers each mod, and merges several patches into **one personal localization PACK** so that you do not end up with overlapping, conflicting localization files.

- Works only with files **you already own and have downloaded**. It never downloads third-party localization content.
- Never modifies vanilla game files, and never writes to Wyccc / WHMM / official mod-manager configuration.
- The generated PACK is a new file; whether to disable the original localization patches is **your** decision.

![WH3LM main window](docs/screenshots/main-window.png)

> WH3LM is an independent community tool and is not affiliated with Creative Assembly, SEGA, or Games Workshop.
> Total War, WARHAMMER and related marks belong to their respective owners.

## Features

- KEY-based matching between base mods and local localization patches.
- Coverage estimates per candidate source; automatic or per-mod manual source selection.
- Merging many patches into a single personal localization PACK.
- Personal collections saved per playset (reusable mapping of "base mod → localization source").
- Shared-KEY conflict handling: one winning translation, repeated only if required by distinct original LOC directories (manual choice beats automatic).
- Export of uncovered KEYs for manual translation, plus import of manual translations.
- Playset sources: **Wyccc**, **WHMM / WH3 Mod Manager**, and **official `.twmods` profiles**.
- Local thumbnails, large covers, BBCode workshop descriptions rendered as restricted rich text.
- Two-way drag and drop, batch add/remove, context menus, pagination.
- DEBUG mode: generate into a scratch directory outside the game folder and inspect the report first.
- Safety boundary: untrusted workshop HTML/JS cannot reach local file APIs.

Default output: `!!!!!WH3CN_Custom_Mod_Compilation.pack`. Legacy `WH3LM_Custom_CN` packs are preserved; manually disable the old pack before enabling the new one.

## V0.7.1 startup update prompt and filenames

- Check on every startup in the background (enabled by default), show an update dialog for newer releases, or silently continue when offline or up to date. Users can postpone, ignore a release, or disable automatic checks.
- After confirmation, install the verified EXE under its new versioned release filename; preserve the old EXE as a backup and never overwrite an existing destination.
- When upgrading from V0.7.0 or earlier, the legacy updater may retain the outdated official versioned filename on the first launch. The next normal V0.7.1 launch corrects it automatically; alternatively download the new EXE directly. Existing shortcuts may need updating.

## V0.7.0 compatibility beta

- Preserve original enabled MOD LOC directories (`text/`, `text/db/`, nested folders); extra keys use the chosen source directory. Each output keeps a generated basename rather than replacing a whole original LOC file.
- Enable **per-playset output** in Settings. A sanitized label and stable playset-ID hash distinguish files; optional custom label per scanned playset. Default output remains unchanged. Enable only the relevant generated PACK in your mod manager; WH3LM does not change playset configuration.
- If the EXE does not launch, run `Start_Diagnostics.bat` and share `%LOCALAPPDATA%\WH3LM\logs\startup_error.log` (temporary-directory fallback). If no log exists, check the EXE integrity, Windows Security history and Microsoft Edge WebView2 Runtime. Do not disable security protections. The diagnostics check imports and frontend files, not actual rendering.
- Real-game localization precedence still requires testing with the reported mods.

## In-app update (V0.6.3+)

**Settings → Version update** checks this repository's GitHub Releases, compares semantic versions
(never downgrades), and lets you pick the stable/beta channel or ignore a version.
It downloads `WH3LM_V<version>_Windows_x64.exe` from the matching Release only, verifies it against
that Release's `SHA256SUMS.txt` (plus the GitHub asset digest when available), then — after your confirmation —
exits, installs the single-file EXE under the new versioned release name, and relaunches it. The previous EXE is kept as
`<old filename>.exe.<token>.bak` for manual rollback.

Caveats: V0.6.2 has no updater, so the first upgrade to V0.6.3 must be manual; source and `--onedir`
builds cannot be updated in place; packages are unsigned, so SHA256 only proves consistency with the
same Release, not authenticity against a compromised release account.

## Requirements

- Windows 10 or Windows 11, **x64**
- **Microsoft Edge WebView2 Runtime** (bundled with Windows 11; install it on Windows 10 if missing)
- Total War: WARHAMMER III installed
- No Python installation is required when using the released `WH3LM_V0.7.1_Windows_x64.exe`

## Installation

1. Open the **Releases** page of this repository.
2. Download `WH3LM_V0.7.1_Windows_x64.zip` and verify it against `SHA256SUMS.txt`.
3. Extract it anywhere (Chinese paths and Chinese user names are supported; do not run it from inside the archive).
4. Run `WH3LM_V0.7.1_Windows_x64.exe`.
5. Open **Settings**, pick the playset source (Wyccc / WHMM / Official) and confirm the config path, the **game directory** (containing `Warhammer3.exe`) and the **workshop / mods directory**.
6. Load the playset, select it, and start scanning.
7. Add the mods you want to localize to your personal collection and confirm the source for each one.
8. **Close the game**, then generate the personal localization PACK.
9. Enable the generated PACK in the game's mod manager, after the base mods.

> The report lists original localization patches that *may* be disabled. Review it manually — do not batch-disable blindly.
> Prefer generating into a scratch directory in DEBUG mode once before writing into the game `data` folder.

### Running from source

```bat
:: Python 3.11 or 3.12, 64-bit
Install_Web_Dependencies.bat   :: creates .venv and installs dependencies (needs internet)
Start_WH3LM.bat                :: starts the desktop app
```

- `Start_Browser_Preview.bat` — loopback-only browser preview with mock data; no real file operations.
- `Start_Legacy_Tkinter.bat` — legacy V0.5.5 Tkinter UI (needs the old dependencies).

### Building the EXE yourself

```bat
Build_Windows_EXE.bat
```

It creates `.buildvenv`, installs `requirements-build.txt`, and builds with PyInstaller. The default is `dist\WH3LM.exe`; the optional `onedir` mode creates a folder that must be distributed intact.

## Verification status

- ✅ 135 Python unit/integration tests and 31 BBCode checks pass (Python 3.12.10, Windows x64).
- ✅ PACK generation and read-back, cross-source KEY merging, shared KEYs, uncovered-KEY export.
- ✅ V0.7.0 PyInstaller single-file build and `--diagnose` import/resource checks pass. Actual WebView2 rendering remains unverified.
- ✅ Historical V0.6.4 release updater checks and rollback tests are documented in TEST_REPORT_V064.md; actual V0.7.0 upgrade verification is pending.
- ⚠️ Updater not tested under offline, disk-full, permission-denied or antivirus-blocked conditions (**pending field verification**).
- ⚠️ Not verified inside the actual game (**needs in-game verification**).
- ⚠️ Not verified against every real Wyccc / WHMM / official playset; formats are covered by fixtures (**needs field verification**).
- ⚠️ Large workshop libraries (thousands of mods) have not been timed (**needs field verification**).

See [TEST_REPORT.md](TEST_REPORT.md). Anything not actually verified is explicitly marked as *pending in-game verification*; no results are invented.

## Known limitations

- One of the three supported playset sources is required; there is no "scan everything without a playset" mode.
- WHMM "always enabled" and extra load-order rules are not recomputed.
- The official manager's unsaved current list and the legacy launcher database are not supported.
- The report window is structured text; the old Tk report tables are not fully reproduced.
- Non-LOC resource review is only available in DEBUG mode.
- In-app update only works on the single-file EXE; update packages are unsigned, and SHA256 is not a signature.
- The EXE is unsigned and may trigger SmartScreen. Verify with the source and `SHA256SUMS.txt`; do **not** disable system protection to run it.

## Issues

Use the issue templates: Bug Report / Feature Request / MOD Compatibility Issue.
Please redact user names, absolute paths, Steam account data and playset contents before posting logs.

## Credits

- [Wyccc Warhammer Mod Manager](https://github.com/scnjwyc/wyccc-warhammer-mod-manager) — earlier releases reused BBCode and PACK index-reading code. Both implementations were replaced in V0.6.4. Historical notices and licenses remain; see [provenance review](docs/PROVENANCE_V064.md).
- [Shazbot WH3 Mod Manager](https://github.com/shazbot/wh3-mod-manager) — only its `config.json` / playset data structures (v2.16.14) were referenced for compatibility; no code copied.
- Runtime/build dependencies: pywebview, Pillow, zstandard, lz4, PyInstaller — see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## License

WH3LM's own code is released under the **MIT License**, © 2026 **KCrazyZ** — see [LICENSE](LICENSE).
Third-party components and adapted code remain under their respective licenses.

---

**Disclaimer**: provided "as is", without warranty of any kind. Generated or replaced PACK files can affect game stability — validate on a test playset and back up your data.
