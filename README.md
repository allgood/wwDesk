# wwDesk

Custom [RustDesk](https://rustdesk.com) client branded as **wwDesk**, built with [DVForge](https://github.com/VenimK/DVForge).

## Server

- **Server**: `rustdesk.ww.inf.br`
- **Ports**: 21115/TCP, 21116/TCP+UDP, 21117/TCP, 21118/TCP, 21119/TCP

## Downloads

Get the latest release from the [Releases page](../../releases).

| Platform | Format | Architecture |
|----------|--------|-------------|
| Windows | `.exe` (portable) | x86_64 |
| macOS | `.dmg` | ARM64 (Apple Silicon) |
| Linux | `.deb` | x86_64, aarch64 |
| Android | `.apk` | arm64-v8a, armeabi-v7a, x86_64 |

## Building from Source

### Prerequisites

- Python 3.8+
- Rust 1.75+ (Windows/Android) or 1.81+ (macOS)
- Flutter 3.24.5
- vcpkg
- CMake, Ninja, NASM
- Android NDK r28c + JDK 17 (for Android builds)

### Quick Build

```bash
# Clone DVForge
git clone https://github.com/VenimK/DVForge.git
cd DVForge

# Copy wwDesk config
cp /path/to/wwDesk/config/wwdesk.json configs/RustDesk.json

# Build (use DVForge's UI or CLI)
python app.py
```

### CI Build

```bash
# From the wwDesk repo root
python3 scripts/ci_build.py windows --version 1.5.1
python3 scripts/ci_build.py macos --version 1.5.1
python3 scripts/ci_build.py android --version 1.5.1 --arch arm64
```

## Project Structure

```
wwDesk/
├── .github/workflows/build.yml   # CI: Windows, macOS, Android
├── config/wwdesk.json            # DVForge config (server, key, branding)
├── assets/
│   ├── icon.png                  # 256x256 app icon
│   ├── icon.ico                  # Windows icon
│   └── mac-icon.png              # macOS icon
├── scripts/
│   ├── ci_build.py               # CI build helper (wraps DVForge API)
│   └── generate-keystore.sh      # Android signing key generator
└── README.md
```

## Android Signing

Generate a new keystore:

```bash
bash scripts/generate-keystore.sh
```

Then set GitHub secrets:

```bash
base64 -w0 wwdesk.jks | gh secret set ANDROID_SIGNING_KEY
gh secret set ANDROID_ALIAS --body 'wwdesk'
gh secret set ANDROID_KEY_STORE_PASSWORD --body 'WwDesk2024!'
gh secret set ANDROID_KEY_PASSWORD --body 'WwDesk2024!'
```

## Configuration

Edit [config/wwdesk.json](config/wwdesk.json) to change:

- `serverIP` — RustDesk relay server
- `key` — Public key from your relay server
- `appname` — Display name
- `compname` — Company name
- `themeColor` — Brand color
- `iconFile` — Path to app icon

See [DVForge docs](https://github.com/VenimK/DVForge) for all config options.

## Branding

- **App name**: wwDesk
- **Company**: WW Informática
- **Website**: https://ww.inf.br
- **Theme color**: #1a73e8

## License

wwDesk is a custom build of RustDesk. RustDesk is licensed under AGPL-3.0.
