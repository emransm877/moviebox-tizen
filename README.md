# MovieBox Samsung Tizen TV App

## Source 0.9.5

Samsung TV 0.9.5. The developer bundle includes the unsigned widget. Signing requires the original author profile and target TV authorization. Do not install an older version over a newer TV build.

The Home carousel checks up to eight recent US and Hindi Indian movies and series. It excludes unavailable and CAM offers and hides when no eligible title is confirmed. The catalog below stays available. Higher unlocked playback options can return without interrupting the current video. Plain 14px captions are the default. Existing preferences and logo choices are retained.

[Version notes](docs/releases/0.9.5.md) · [Local package checksums](docs/releases/SHA256SUMS-0.9.5.txt)

Device installation, upgrades and playback remain unverified for this version. The existing download links below refer to the previous public version.

[Shared MovieBox project hub](https://emransm877.github.io/moviebox-projects/) · [Samsung TV guide](https://emransm877.github.io/moviebox-projects/samsung-tv/)

A small, independent Samsung Tizen client, installed on the TV as **MovieBox**.
The interface is designed for the Samsung remote and runs independently on the TV.
Auto uses the TV's HTML video engine for MP4 with app-scoped media request headers;
Samsung AVPlay remains selectable for alternate formats and embedded audio tracks.

**Historical hardware capture from version 0.9.3**

![MovieBox 0.9.3 home on Samsung U8000F with the 20-theme interface](docs/images/samsung-home-v0.9.3.png)

*Actual Samsung U8000F/Tizen 10 capture of the 0.9.3 interface. This is the TV app,
not a browser mockup; other TV models and future firmware remain unverified.*

Version 0.9.3 introduced 20 selectable themes, compact 3D poster carousels, a consistent
left sidebar, Continue watching cards and visual settings. Each poster opens its
own title details; playback and library features remain available there.

Earlier source builds were exercised on the Samsung U8000F after its upgrade to
Tizen 10, including playback, seeking and English/Bangla captions. Earlier
hardware checks also cover Tizen 9. The minimum remains Tizen 7; other models
and future firmware need their own validation. See
[compatibility and update recovery](docs/COMPATIBILITY.md).
See [hardware validation](docs/hardware-validation.md).

## Download and install

[**Previously published 0.9.3 TV bundle**](https://github.com/emransm877/moviebox-tizen/releases/download/v0.9.3/MovieBox-TV-0.9.3-install-bundle.zip)

This is a developer-install bundle: an unsigned WGT plus a Windows helper that
signs and installs using your own Samsung TV certificate profile. Extract it,
read `INSTALL-TV.md`, then open `Install-MovieBoxTV.cmd`. The PC needs official
Tizen SDK tools and a certificate authorized for the target TV. The app itself
does not need the PC after installation. See [installation steps](docs/INSTALL-TV.md).

**There is no universal Samsung TV sideload file or approved Samsung Store listing
in this release.** Another TV requires its own authorization. This is not an
Android TV, webOS, Roku or Apple TV package.

## Features

- Discover titles, live search suggestions, movie details and series episodes.
- Separate Movies and TV Shows catalogues with live server pagination and combined
  year, genre, country, language/edition, sorting and minimum-rating filters.
- Equal portrait catalogue frames crop artwork proportionally to fill the border;
  detail posters retain full-image framing. Loading more results retains the
  current section and moves focus to the new cards.
- Native API BlurHash placeholders are distinguished from image URLs, so artwork
  renders in My list, search and detail pages without decoding enormous originals.
- Arrows/OK/Return navigation, remote transport keys and remote-friendly option menus.
- Content-sized option menus and a compact right-side episode drawer with
  reduced-motion support.
- Samsung's native on-screen keyboard through a focused HTML search input;
  Samsung IME Done/Cancel/composition keys are handled without swallowing text input.
- Fullscreen AVPlay playback, seeking, automatically hidden controls, real source
  qualities and automatic quality reduction when buffering persists.
- Embedded audio tracks and actual dubbed editions. Audio switches preserve
  position and paused state only between matching runtimes; subtitle-only
  editions and truncated source variants are excluded from audio choices.
- Automatic per-episode subtitle discovery/download and persistent IndexedDB caching.
- Continue watching, saved titles, audio/subtitle preferences and next-episode playback.

The API adapter respects upstream access restrictions. Catalog/artwork/media
availability belongs to the service. A missing source or subtitle cannot be
created by changing a resolution label. Desktop downloads, local file import,
and desktop QR account login are not included in this TV preview.

Quality choices reflect the actual supplied file. A service request for 720p can
return 480p; that fallback remains labelled 480p. Genuine available 720p files are
retained. The app does not invent missing tiers or bypass restricted streams.

## Package

Python 3.11+ can create the unsigned development widget without an npm toolchain:

```powershell
python tools/package.py
python tools/build_bundle.py
```

The output is `dist/MovieBox-TV-0.9.5-unsigned.wgt` with a SHA-256 file. It is an
unsigned build artifact, **not an installable signed release**. The package
contains only the app's HTML/CSS/JavaScript and icons; it does not contain Python,
an emulator, a browser engine, or the Android APK.
`build_bundle.py` also creates the Windows installation bundle and checksums. It
rejects a changed payload with an outdated reviewed helper digest or identity.

## Install on a Samsung TV

1. Install the official Tizen Studio tools, Samsung TV Extension and Samsung
   Certificate Extension.
2. In the TV's Apps/App Settings screen, enter `12345`, enable Developer Mode,
   set the **Host PC IP** to your computer's LAN address and restart the TV.
3. Connect using `sdb connect TV_IP:26101`. Create a Samsung **TV** certificate
   profile in Certificate Manager, sign in to your Samsung account locally and
   include the connected TV's DUID in the distributor certificate.
4. Sign the application directory with your existing profile:

```powershell
tizen package -t wgt -s YOUR_PROFILE -- app
```

5. Install the signed widget using the Tizen Studio device tools, then launch
   application ID `MBoxTV2025.MovieBox`.

Keep certificates, certificate passwords, DUIDs and device profiles private.
Another TV may need its own signed distributor profile. Do not commit signing
files or publish a personal developer certificate.

Official references: [TV device setup](https://developer.samsung.com/smarttv/develop/getting-started/using-sdk/tv-device.html),
[Samsung certificates](https://developer.samsung.com/smarttv/develop/getting-started/setting-up-sdk/creating-certificates.html),
[AVPlay](https://developer.samsung.com/smarttv/develop/guides/multimedia/media-playback/using-avplay.html),
[keyboard/IME](https://developer.samsung.com/smarttv/develop/guides/user-interaction/keyboardime.html).

## Development and tests

Run offline protocol/access-control checks with Node.js 20+:

```powershell
node tests/api.test.cjs
```

The optional live check `node tests/native_live.cjs` makes guest API requests;
it does not establish that AVPlay works on a TV. Browser tests need Python,
Playwright and Microsoft Edge, and deliberately identify their AVPlay mock:

```powershell
python -m pip install playwright
python tests/ui_acceptance.py
```

For a live browser preview, place the desktop source in the sibling
`MovieBoxDesktop` directory and run `python tools/dev_server.py`. Open
`http://127.0.0.1:8765`. This optional loopback-only preview adapter preserves
media request headers for desktop browsers. The installed TV client makes its
own API and AVPlay requests and does not need the preview PC server.

## Project and licensing

Maintained by [Emran Hossain](https://github.com/emransm877). This project is not
affiliated with or endorsed by MovieBox or Samsung. Original project code is MIT;
MovieBox names, logos and third-party catalog assets retain their owners' rights.
See `THIRD_PARTY_NOTICES.md`, `CONTRIBUTING.md` and `SECURITY.md`.

## Themes and latest titles

Choose from 20 persistent themes in visual Settings, including matching branding and poster motion. Home shows up to eight checked picks; selecting a card opens its own details. Left/Right browses, OK selects, and automatic movement resumes after eight idle seconds. Visible carousel button rows and counters are removed. See [behavior and feature preservation](docs/THEMES_AND_SPOTLIGHT.md).

## Catalogue cache and Continue watching

Movies/TV Shows restore their cached pages and position immediately. After five minutes, the app checks for new results in the background; Apply filters can refresh manually. In Continue watching choose **Select titles**, select one/several or **Select all**, then **Remove selected**. **Undo removal** restores the last batch during the current session. My list is preserved. See [details](docs/CACHE_AND_HISTORY.md).


## Other MovieBox platforms

| Device | Separate project |
| --- | --- |
| Android phone - native client | [MovieBox Android Native](https://github.com/emransm877/moviebox-android-native) |
| Android phone - reviewed APK patch | [MovieBox Android patch](https://github.com/emransm877/moviebox-android) |
| Windows PC | [MovieBox Desktop](https://github.com/emransm877/moviebox-desktop) |
| Android TV / Google TV | [MovieBox Android TV](https://github.com/emransm877/moviebox-android-tv) |

The independently authored native phone client uses a different APK and private
library from the reviewed phone patch. Neither phone APK updates this Samsung app.

Choose the package for your operating system. These are separate independent
projects; an APK, Windows EXE and Samsung WGT are not interchangeable.
