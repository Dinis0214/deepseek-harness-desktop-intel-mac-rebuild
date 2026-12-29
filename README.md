# DeepSeek Harness Desktop for Intel macOS & Linux (Unofficial)

[![Build Intel macOS desktop release](https://github.com/Dinis0214/deepseek-harness-desktop-intel-mac-rebuild/actions/workflows/build-intel-macos-release.yml/badge.svg)](https://github.com/Dinis0214/deepseek-harness-desktop-intel-mac-rebuild/actions/workflows/build-intel-macos-release.yml)
[![Build Linux x64 desktop release](https://github.com/Dinis0214/deepseek-harness-desktop-intel-mac-rebuild/actions/workflows/build-linux-x64-release.yml/badge.svg)](https://github.com/Dinis0214/deepseek-harness-desktop-intel-mac-rebuild/actions/workflows/build-linux-x64-release.yml)

Community-built Intel (`x86_64`) desktop packages for [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness): Intel macOS DMG/ZIP and Linux x64 AppImage.

> **Disclaimer**: This repository is not officially affiliated with DeepSeek AI. Packages are built directly from official Release tags. macOS packages are neither signed nor notarized by Apple; Linux packages are unsigned.

---

## 📥 Download

**macOS**: download the newest DMG or ZIP from the **[Latest Release](../../releases/latest)**.

- `deepseek-harness-<version>-mac-x64.dmg`
- `deepseek-harness-<version>-mac-x64.zip`
- `SHA256SUMS.txt`

**Linux**: pick the newest `linux-x64-dsh-v...` release from the [Linux release list](../../releases?q=linux-x64-).

- `deepseek-harness-<version>-linux-x86_64-unsigned.AppImage`
- `SHA256SUMS.txt`
- `stable-linux.yml` (update metadata snapshot)

> Linux releases are intentionally **not** marked as GitHub "latest", because the macOS in-app update feed reads `/releases/latest/download/stable-mac.yml`. The Linux in-app update feed lives on the separate rolling release tag [`dsh-linux-update-feed`](../../releases/tag/dsh-linux-update-feed), which only carries `stable-linux.yml` and is never marked "latest" either.

---

## 💻 Compatibility

- **macOS**: Intel Mac (`x86_64`), macOS 12 (Monterey) or later. Automated builds run on GitHub's native `macos-15-intel` virtual machines.
- **Linux**: x86_64, Ubuntu 24.04-based distributions (for example Linux Mint 27 Cinnamon). Automated builds run on GitHub's `ubuntu-24.04` virtual machines.
- Upstream Linux desktop packaging exists from `dsh-v0.3.0-alpha.1` onward.

---

## 🛡️ Gatekeeper Notice

These community packages are **not signed or notarized by Apple**, so macOS may block the first launch.

1. Right-click `DeepSeek Harness.app`, choose **Open**, and confirm the prompt.
2. Alternatively, run the following command in Terminal:
   ```bash
   xattr -dr com.apple.quarantine "/Applications/DeepSeek Harness.app"
   ```

Verify the download against `SHA256SUMS.txt` before launching.

---

## 🐧 Linux Usage

The Linux build is a single self-contained AppImage; no installation is needed:

```bash
chmod +x deepseek-harness-<version>-linux-x86_64-unsigned.AppImage
./deepseek-harness-<version>-linux-x86_64-unsigned.AppImage
```

After enabling "Allow executing file as a program" you can also double-click it in the file manager. The static AppImage runtime does not need `libfuse2`; if user namespaces are unavailable, AppRun disables the Chromium sandbox automatically. Verify the download against `SHA256SUMS.txt` before launching.

The Linux workflow also patches the AppImage after building: it adds the hicolor icon sizes generated from the bundled 1024px source (upstream only ships that one size, which hicolor's `index.theme` does not list), sets `StartupWMClass=deepseek-ai-dsh-desktop` to match the real Electron `WM_CLASS`, and embeds `resources/app-update.yml`. Without the icon fixes, desktop environments show a blank document / gear icon instead of the DeepSeek whale; without `app-update.yml`, the app reports that it has no packaged update source.

### 🔄 Linux In-App Updates

Linux builds embed a generic update feed:

```yaml
provider: generic
url: https://github.com/Dinis0214/deepseek-harness-desktop-intel-mac-rebuild/releases/download/dsh-linux-update-feed
channel: stable
updaterCacheDirName: deepseek-harness-updater
```

On each release the workflow first publishes the immutable versioned assets to `linux-x64-<tag>`, then overwrites `stable-linux.yml` on `dsh-linux-update-feed`. That YAML points to the versioned AppImage with an absolute URL plus `sha512` and `size`, which is what `electron-updater` expects on Linux (`stable-linux.yml`). Existing installs therefore see the next release in the client's update UI and can install it without manually downloading the AppImage again.

> AppImages built **before** the feed was embedded have no `app-update.yml` and cannot self-update; download one newer AppImage manually once, after which in-app updates work.

---

## ⚙️ How Releases Are Built

Two GitHub Actions workflows check every six hours for the latest upstream [DeepSeek Harness Release](https://github.com/deepseek-ai/deepseek-harness/releases). When a new version is detected, they:

- **Intel macOS** (`build-intel-macos-release.yml`): builds the Electron desktop app for `x86_64` on a native Intel macOS runner, verifies the binaries and DMG, and publishes `intel-macos-<tag>` release assets (`dmg` / `zip` / `stable-mac.yml` / `SHA256SUMS.txt`).
- **Linux x64** (`build-linux-x64-release.yml`): builds the official Linux x64 AppImage on `ubuntu-24.04` with upstream's `package:linux:x64:local` pipeline, verifies the `x86_64` ELF, embeds `app-update.yml`, and publishes `linux-x64-<tag>` release assets (`*.AppImage` / `SHA256SUMS.txt` / `stable-linux.yml`), then refreshes `stable-linux.yml` on the rolling `dsh-linux-update-feed` release. Linux builds are unsigned and neither Linux release is marked GitHub "latest". If a versioned release exists but the rolling feed is missing or points elsewhere, the next scheduled run rebuilds and repairs the feed instead of skipping.

This repository intentionally does not vendor the upstream DeepSeek Harness source tree.

---

## 🙏 Acknowledgements & Inspiration

This automated build workflow is inspired by and references the implementation of [evencj11/hermes-agent-desktop-intel-mac-rebuild](https://github.com/evencj11/hermes-agent-desktop-intel-mac-rebuild), which pioneered community-driven automated Intel macOS desktop packaging pipelines using GitHub Actions.

---

## 📜 License

DeepSeek Harness is distributed under the [MIT License](LICENSE).
