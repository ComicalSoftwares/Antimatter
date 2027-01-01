<div align="center">

<img width="241" height="241" alt="AppIcon" src="https://github.com/user-attachments/assets/aecbdeb4-5fc7-4f77-b4b1-908c5e0626d0" />

# Antimatter
[![Version](https://img.shields.io/github/v/release/ComicalSoftwares/Antimatter?style=flat-square&color=2b6cb0)](https://github.com/ComicalSoftwares/Antimatter/releases)
[![Stars](https://img.shields.io/github/stars/ComicalSoftwares/Antimatter?style=flat-square&color=b7791f)](https://github.com/ComicalSoftwares/Antimatter/stargazers)
[![Checks](https://img.shields.io/github/check-runs/ComicalSoftwares/Antimatter/main?style=flat-square)](https://github.com/ComicalSoftwares/Antimatter/actions)
![Python](https://img.shields.io/badge/python-3.14%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![PyQt6](https://img.shields.io/badge/ui-PyQt6-2f855a?style=flat-square&logo=qt&logoColor=white)
![IDE](https://img.shields.io/badge/type-IDE-6b46c1?style=flat-square)
![Markdown](https://img.shields.io/badge/markdown-supported-000000?style=flat-square&logo=markdown&logoColor=white)

[Releases](https://github.com/ComicalSoftwares/Antimatter/releases) · 
[Flathub](https://flathub.org/en/apps/io.github.comicalsoftwares.antimatter) · 
[Wiki](https://github.com/ComicalSoftwares/Antimatter/wiki/Quick-Start-Guide) · 
[Issues](https://github.com/ComicalSoftwares/Antimatter/issues) · 
[MIT License](https://github.com/ComicalSoftwares/Antimatter/blob/main/LICENSE.md) · 
[Discord](https://discord.gg/UubHnUNEc7)


A modern, fast, and responsive Python/Markdown IDE built using **Python and PyQt6**.
</div>

> [!WARNING]
> Antimatter is currently in **BETA**. While absolutely usable as a daily driver, don't uninstall your main IDE just yet!
> 
> Antimatter is not meant for enterprise-grade workflow, it might be missing a lot of features corporate engineers and developers heavily rely on for their work.
> 
> You can still fully switch over now, but don't expect perfection... yet!

## Features
- Edit and run Python/Markdown scripts.
- Compile scripts using easy-to-make build templates.
- Clean, distraction-free interface.
- Discord Rich Presence support.
- Zero telemetry and full privacy.
- Low memory usage and snappy UI. (~42.5mb or RAM when IDLE)
- Diagnostics and suggestions for your scripts **only when you ask for them**. No more annoying popups getting in your way.
- Straightforward wiki and documentation.

## Download
Antimatter is free and open-source under the MIT License.

| Platform | Source | Status / Version | Link |
| :--- | :--- | :--- | :--- |
| **Linux** | Flathub | Latest stable | [Get it on Flathub](https://flathub.org/en/apps/io.github.comicalsoftwares.antimatter) |
| **Linux** | GitHub Releases | Latest stable / Nightly | [Get it from GitHub Releases](https://github.com/ComicalSoftwares/Antimatter/releases) |
| **Windows** | GitHub Releases | Latest stable | [Download the Installer](https://github.com/ComicalSoftwares/Antimatter/releases) |

## How does it work?
Antimatter heavily relies on these dependencies from first and third-party libraries in order to operate correctly.
> [!Note]
> To get full list of dependencies, please read the contents of `dependencies/requirements.txt`.
- **UI**: Uses `PyQt6` to draw the main window and related GUIs, also integrates very well with the KDE Plasma desktop environment and works fine on Windows at the same time and can hardware accelerate some parts of the UI, which is a plus over other GUIs like Tkinter or GTK4/LibAdwaita.
- **Editor & Syntax Highlighting**: It uses a custom code-viewer back-end built from the ground up with multi-file editing, targeting and prioritizing speed and snappiness before everything.
- **Discord RPC**: Uses `pypresence` to handle this, it is the standard way of doing so.
- **Linting**: We use `Ruff` for fast Python diagnostics and to keep memory footprint low since this library is written in `Rust` which is **perfect** for Antimatter.
- **Terminal**: We use `pyte` and `pywinpty` to emulate a live terminal interface.
- **Language**: Full project is written in `Python` (with an `HTML` project site too). The Windows installer is made in `Inno Setup`.

## Prerequisites
- **OS**: Linux or Windows (building from source is possible elsewhere, though support is limited, especially on macOS).
- **Python**: Python 3.14+ recommended.. (any modern Python 3.x release works, avoid Python 2).
- **Ruff**: Required for issue/lint checking.
- **Compiler (optional)**: Tools like `pyinstaller` or `nuitka` would be nice to have if you package standalone builds.

## Screenshots
> [!NOTE]
> Screenshots may change as the IDE evolves.
> Please note that the screenshots below are from Antimatter **1.7 Alpha** and were taken on **KDE Plasma**

<img width="1180" height="808" alt="Welcome Screen" src="https://github.com/user-attachments/assets/c8a20a9e-023a-45dd-97ab-766e819acbb6" />
<img width="1180" height="808" alt="Editing a Python Script" src="https://github.com/user-attachments/assets/88b86d99-f9f1-47b5-a7cb-170a8f0c679e" />
<img width="1180" height="808" alt="Editing a Markdown Document" src="https://github.com/user-attachments/assets/48983751-b1f8-4611-9004-c669f46d349b" />

## Roadmap

> [!Important]
> We are not trying to rush the completion of the roadmap.
> PRs that add/complete all features on the roadmap will be closed directly. Please, if your contribution adds one of the uncompleted features in the roadmap, then make sure it does not add everything at once (max. 2).. this would make maintenance incredibly hard for us and future contributors.

### Core Editor & Workflow
- [x] Code syntax highlighting
- [x] Fast, responsive UI
- [x] File opening and saving
- [x] Automated builds via [build templates](https://github.com/ComicalSoftwares/Antimatter/wiki/Quick-Start-Guide/#building-your-project)
- [x] Keyboard shortcuts
- [x] Tabs
- [x] Markdown editing *(no live preview planned)*
- [x] LSP and completions *(BETA)*
- [ ] Go to definition
- [X] Find references
- [X] Symbol/method renaming
- [X] Multi-cursor editing
- [X] Find and replace in project

### Debugging/Testing, Files/Project management & Terminal
- [x] File manager
- [x] Live terminal
- [x] Running scripts
- [x] Issues finder
- [x] Auto-fix issues
- [X] Format file (Clean up the script)

### Customization
- [x] Preferences
- [x] Custom fonts
- [ ] Custom themes
- [X] Persistent sidebar position

### Git
- [x] Git clone
- [x] Git commit
- [x] Git push
- [x] Git sync
- [x] Git dashboard

## Support
Antimatter still has rough edges and bugs, and we're happy to help you work through them:
- **Discord (Fastest)**: Hop into the [Comical Games Discord server](https://discord.gg/UubHnUNEc7) to chat, share feedback, or check out our other projects (including games).
- **Wiki**: Read usage guides and setup tips in the [Antimatter Wiki](https://github.com/ComicalSoftwares/Antimatter/wiki/Quick-Start-Guide).
- **GitHub Issues**: Report bugs and track fixes on the [issue tracker](https://github.com/ComicalSoftwares/Antimatter/issues).

## Contributing
It is very easy to contribute, choose which kind of contributor you want to be and we'll show you how to do it !
> [!Important]
> **Before touching any code/file**, please make sure to **read our** [code of conduct](https://github.com/ComicalSoftwares/Antimatter?tab=coc-ov-file) **and our** [contribution guidelines.](https://github.com/ComicalSoftwares/Antimatter/wiki/Contributing-Guidelines)
- **Translator**: Help translate Antimatter so more non-english speakers can use it ! [Learn more](https://github.com/ComicalSoftwares/Antimatter/wiki/Developer-documentation/#translating-the-app)
- **Code contributor**: Improve and help maintain Antimatter so people always get latest and most modern set of features with up-to-date dependencies and clean code ! [Learn more](https://github.com/ComicalSoftwares/Antimatter/wiki/Developer-documentation/)
- **Documentation contributor**: Improve the wiki, README, the website and everything that represents Antimatter ! [Read the wiki and edit it](https://github.com/ComicalSoftwares/Antimatter/wiki/)
