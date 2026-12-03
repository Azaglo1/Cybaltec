# Cybaltec Staff Portal desktop app

The desktop app opens the hosted staff portal in a persistent, always-on-top
window. Closing the regular browser does not close this app. Staff still sign
in with their portal credentials, and the server's eight-hour session limit
continues to apply.

## Run locally

From the repository root in PowerShell:

```powershell
cd desktop
npm ci
$env:CYB_STAFF_PORTAL_URL = "http://staff.localhost:8000"
npm start
```

Omit `CYB_STAFF_PORTAL_URL` to use `https://staff.cybaltec.com`.

## Build an installer

Run on each target operating system:

```powershell
npm run dist
```

Windows builds an NSIS installer, macOS builds a DMG, and Linux builds an
AppImage. Electron packages should be built on the matching operating system;
macOS distribution also requires Apple code signing and notarization.

## Mobile

On Android, use the browser's **Install app** prompt or menu. On iPhone and
iPad, open the Share menu and choose **Add to Home Screen**. The mobile app
opens as a standalone portal window, but iOS does not allow it to float above
other apps. The portal requires an internet connection and does not cache
private pages offline.
