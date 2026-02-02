# Netflix Launcher - Kodi Addon

A Kodi addon that launches and controls the [netflix-remote-control](https://github.com/dowerner/netflix-remote-control) application, providing a TV-like Netflix experience controlled via CEC/remote inputs.

## Features

- **Automatic Installation**: Downloads and sets up netflix-remote-control from GitHub
- **CEC/Remote Control**: Navigate Netflix using your TV remote via HDMI-CEC
- **Session Management**: Save and restore Netflix login sessions
- **Auto-Update**: Optionally checks for updates on launch
- **Kiosk Mode**: Fullscreen browser experience
- **Remote App Support**: Play/pause controls work from Kodi remote apps (Kore, Yatse)
- **Session Reuse**: Re-launching the addon reconnects to running Netflix session
- **Background Service**: Maintains player state even when navigating away

## Requirements

- **Kodi 21 (Omega)** or newer
- **Linux** (Ubuntu, Debian, Raspberry Pi OS, etc.)
- **Python 3.8+** (system Python)
- **Git** (for installation)
- **Chromium, Google Chrome, or Brave** browser

> **Note**: This addon will NOT work on LibreELEC or other minimal Kodi distributions that don't allow running external applications.

## Installation

1. Download the `script.netflix.launcher` folder
2. Zip the folder: `zip -r script.netflix.launcher.zip script.netflix.launcher`
3. In Kodi, go to **Add-ons** → **Install from zip file**
4. Select the zip file

Or copy the folder directly to your Kodi addons directory:
```bash
cp -r script.netflix.launcher ~/.kodi/addons/
```

Or use the development install script:
```bash
./dev-install.sh
```

## Usage

1. Launch from **Programs** → **Netflix Launcher**
2. On first run, the addon will download and install netflix-remote-control
3. Complete Netflix login in the browser (first time only)
4. Use your remote to navigate:

| Remote Button | Action |
|---------------|--------|
| Arrow keys | Navigate |
| OK/Select | Select item |
| Play/Pause | Toggle playback |
| Stop | Exit Netflix |
| Back/Return | Go back |
| Menu/Context | Open search |
| Info | Refresh UI |
| Mute | Toggle mute |

### Focus Behavior

- If you navigate away from Netflix (e.g., press Home), the Netflix browser continues running in the background
- You can re-launch the addon from Programs to get back to Netflix
- Play/pause commands from remote apps will still work when Netflix is in player mode

## Configuration

Open addon settings to configure:

- **API Port**: REST API port (default: 8080)
- **API Host**: API binding address (default: 127.0.0.1)
- **Browser Path**: Custom browser executable path
- **Kiosk Mode**: Enable/disable fullscreen mode
- **Force Logout**: Clear session when exiting
- **Session PIN**: PIN for saved Netflix session
- **Auto-update**: Check for updates on launch
- **Installation Path**: Where to install netflix-remote-control

## Troubleshooting

### Browser not detected
Install Chromium or Chrome:
```bash
sudo apt install chromium-browser
```

Or specify the browser path in addon settings.

### Installation fails
Check that git and python3-venv are installed:
```bash
sudo apt install git python3-venv
```

### Navigation not working
Press the Info button on your remote to refresh UI element discovery.

### Netflix login issues
Go to addon settings and clear the Session PIN, then restart the addon to log in again.

### Remote app not showing play/pause
The addon needs the netflix-remote-control API to report playback state. See [UPSTREAM_CHANGES.md](UPSTREAM_CHANGES.md) for required API enhancements.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Kodi + Netflix Launcher                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────────┐     ┌──────────────────┐     ┌───────────────┐ │
│  │  default.py │────▶│    launcher.py    │────▶│   Browser     │ │
│  │  (script)   │     │  (subprocess)     │     │   (Kiosk)     │ │
│  └─────────────┘     └──────────────────┘     └───────────────┘ │
│        │                     │                        ▲         │
│        ▼                     ▼                        │         │
│  ┌─────────────┐     ┌──────────────────┐    ┌───────┴───────┐ │
│  │   Input     │────▶│   api_client.py  │◀───│ netflix-      │ │
│  │   Window    │     │   (REST API)     │    │ remote-control│ │
│  └─────────────┘     └──────────────────┘    └───────────────┘ │
│        │                     ▲                                  │
│        ▼                     │                                  │
│  ┌─────────────┐     ┌──────┴───────────┐                      │
│  │  service.py │────▶│  netflix_player  │                      │
│  │ (background)│     │  (Kodi player)   │                      │
│  └─────────────┘     └──────────────────┘                      │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

## Development

### File Structure

```
script.netflix.launcher/
├── addon.xml                 # Addon manifest (script + service)
├── default.py                # Manual launch entry point
├── service.py                # Background service
└── resources/
    ├── settings.xml          # Configuration UI
    ├── language/             # Localization
    └── lib/
        ├── api_client.py     # REST API wrapper
        ├── input_window.py   # Input capture window
        ├── installer.py      # GitHub clone/venv setup
        ├── launcher.py       # Process management
        └── netflix_player.py # Kodi player integration
```

### Upstream API Requirements

Some features require enhancements to the netflix-remote-control API. See [UPSTREAM_CHANGES.md](UPSTREAM_CHANGES.md) for details.

## License

MIT License - see [LICENSE.txt](script.netflix.launcher/LICENSE.txt)
