# Changelog

Release images and checksums: <https://github.com/lachyn/leanlink/releases>. Versions are the build number the
adapter shows (*Build Number* `<version>.<project>.2.LL`).

## 26122232-LL

> [!WARNING]
> **This version changes the default behaviour.** In Android Auto mode the phone now connects right after power-on (*Fast
> start*). Versions 26122221 to 26122231 always waited for the car. If Android Auto starts dropping after the update, set
> *Phone connection* to *Wait for the car* on the settings page and restart the adapter: that is how it worked until now.

- **Android Auto connects quickly again.** Since 26122221 the adapter waited for the car before it switched Bluetooth on,
  which made every start about 20 s slower. The phone now connects right after power-on, as before. The new setting
  **Phone connection** brings the waiting back (*Wait for the car*): use it if the phone connects while the car is off or
  Android Auto keeps disconnecting after the car starts.
- **Fewer dropped first connections after an update (*Wait for the car*).** Every update deleted the stored picture format, so
  the adapter restarted once in the middle of the first connection. It now keeps a copy. The copy does not exist yet
  when you install this version, so it helps from the next update on.
- **Settings page: a setting that could not be saved is reported as failed**, not as changed.
- **Problem report: more identifiers are masked.** The Wi-Fi addresses of the adapter and the phone in some kernel lines and a
  chip identifier stayed readable ([issue #5](https://github.com/lachyn/leanlink/issues/5)).
- **`flash_windows.bat` checks the restart.** It sent the restart request once and printed DONE even when the adapter had
  not restarted ([issue #5](https://github.com/lachyn/leanlink/issues/5)). It now waits until the adapter is back and
  repeats the request if needed. Not tested on Windows yet.
- **README: XARI CP10** (`ly6071`) works, reported by a user.

## 26122231-LL

- **CarPlay: your own start screen picture fills the car's screen.** With the clean start screen on, the picture stayed
  in the top left corner on screens larger than the picture ([issue #3](https://github.com/lachyn/leanlink/issues/3)). The
  adapter now also remembers the size of the car's CarPlay screen, and from the next start on prepares the picture so
  that it covers the whole screen, centred and with the right proportions; edges that do not fit are cropped. Confirmed
  in a Peugeot e-208 (1920x720) with a Mini Pico. Android Auto is unchanged.
- **CarPlay: the back arrow is hidden too** when the clean start screen is on.
- **Problem report: private data is now really masked.** In reports from earlier versions the phone's Bluetooth name and
  address, the song that was playing and one of the adapter's serial numbers could stay readable. Phone numbers from calls
  are masked too. Please do not post reports made with an older version
  ([issue #3](https://github.com/lachyn/leanlink/issues/3)).
- **`flash.sh`: an interrupted update can be repeated.** After an interrupted update the adapter starts its rescue system
  (Wi-Fi `CAR2-xxxx`); the script refused to write to it and now does.

## 26122229-LL

- **CarPlay diagnostics is a switch on the settings page.** Off by default. Switched on, the screen size the car sends in
  CarPlay is part of the problem report, so testers no longer need a separate test build
  ([issue #3](https://github.com/lachyn/leanlink/issues/3)). It replaces creating the file `/mnt/logo/ll_cp_debug` by hand,
  which was not possible without a shell on the adapter.

## 26122228-LL

- **A large start screen picture can be replaced again.** With a large picture on the adapter the next upload failed with
  *write failed*, because the new file was written next to the old one and both did not fit. The adapter now checks the
  new picture in RAM first and, if there is no room, deletes the old one before writing. Until you update: *Restore
  default*, then upload.
- **Start screen picture without bars.** *Start screen image* has a new choice: *Show the whole picture* (as before) or
  *Fill the screen*, which crops the edges instead of adding bars when the picture has another shape than the screen.
- **Calibration chart for the start screen picture.** *Start screen image → Calibration chart* uploads a test picture
  that shows on the car screen which picture size the car uses, where it crops, whether it stretches and where the
  centre is ([issue #3](https://github.com/lachyn/leanlink/issues/3)). The settings guide describes the known cases
  (Volvo XC60 and Peugeot e-208 in CarPlay, VW Amarok in Android Auto).
- **CarPlay: optional log of the car's CarPlay screen size, for testers.** Off by default. With the file
  `/mnt/logo/ll_cp_debug` on the adapter, the display size and view areas the car sends (at most 100 lines) go to the
  system log and so to the problem report, as a first step towards placing the picture by the car's real CarPlay window
  ([issue #3](https://github.com/lachyn/leanlink/issues/3)).
  Since 26122229-LL this is the *CarPlay diagnostics* switch on the settings page.

## 26122226-LL

- **CarPlay with your own start screen picture uses much less memory** (the pictures are linked instead of copied,
  about 9 MB less RAM), so CarPlay starts reliably next to a custom picture.
- **A new picture that does not fit no longer deletes the old one.** The pictures are prepared first and replaced only
  when all of them fit; space taken by the current picture now counts as free for its replacement.
- *Restore default* and *Restore factory settings → Everything* check that the picture was really removed (and retry
  if the adapter is busy) instead of reporting success.

## 26122225-LL

- **Android Auto no longer drops right after the car starts it.** Some cars send a short "show your own screen for a
  moment" message right after start-up (logo, volume, reversing camera). If it came before the phone had joined, the
  vendor program closed the connection and the car had to try again; some cars gave up and the adapter had to be
  unplugged. This was more likely when the phone took long to join, for example after the parking heater had been on.
  LeanLink now fixes this at every start (a two-byte change to the program in memory only, applied to the exact known
  version; it can be switched off, see
  [How it works, fix 13](https://github.com/lachyn/leanlink/blob/main/docs/HOW-IT-WORKS.md#bugs-fixed-with-the-evidence)).

## 26122224-LL

- **The clean start screen stays on after a firmware update.** The vendor's update step clears the adapter's settings
  storage, so after an update the custom start screen picture came back with the adapter's name and version on top.
  The setting now lives next to the picture and survives updates; adapters updated from 26122223 keep it.
- *Restore factory settings → Everything* also switches the clean start screen off.

## 26122223-LL

- **Renewed Android Auto certificate** (valid until February 2027) on both models. The one in earlier versions
  expires on 23 December 2026; on the cars and phones we tested that makes no difference, but a car or phone that
  checks it could refuse the adapter, so updating is recommended.
- **The adapter no longer gets stuck invisible to the car.** The *Android Auto certificate* setting is removed: choosing
  *Built-in* left the adapter invisible to the car; the same repair also covers a certificate rejected as expired. Adapters affected by it are repaired
  automatically at start.
- **Your own start screen picture.** New *Start screen image* setting: pick any photo or logo on the phone and it is
  fitted to the car screen and shown while the adapter waits for the phone. Uploading it also hides the adapter's
  name, version and icons; *Restore default* brings the LeanLink screen back (issue #1).
- **Restart from the settings page.** After a change that needs a restart, the page shows a bar with *Restart now*.
- **Restore factory settings → Everything** also removes your start screen picture.
- **Mini Cube 3.0 (ly5140)** now uses the vendor's newer firmware (December 2026, CarPlay updates). Mini Pico stays on
  the current vendor firmware.

## 26122222-LL

- **Clean start screen (optional, off by default).** New switch on the settings page: hides the adapter's
  Bluetooth name, version and icons on the car screen while it waits for the phone (suggested and first tested by
  the reporter of issue #1 on ly5140). Takes effect after the adapter restarts; pair the phone first. Tested in
  Android Auto on ly5140; CarPlay feedback welcome in issue #1.
- README: where the supported adapters are sold (Alza product links and order codes), related untested models,
  installation guide in Czech.

## 26122221-LL

- **Phone no longer connects before the car is ready.** In Android Auto mode the adapter's Bluetooth starts only
  when the car starts Android Auto (ignition on). Before, the phone connected as soon as the adapter had power
  (car off, after-run, charger), the session ended after 10 s, the Android Auto service crashed and the phone
  could keep an `UNKNOWN` car or duplicate cars in its list. Projection now starts 7 to 9 s after the car asks
  for Android Auto. Pair a new phone in the car, not on a charger. CarPlay mode is unchanged.
- USB watchdog merged into the same loop; it re-binds USB only when a USB function is configured (no more
  failed re-bind at boot).
- Docs: how to pair after the change, saved Wi-Fi network on the phone blocking projection, removing old
  `UNKNOWN` cars.

## 26122220-LL

- Settings page: words are no longer split across lines in dialogs; Czech, Slovak and Polish texts keep
  one-letter prepositions and number + unit together.

## 26122219-LL

- Clearer installation guide.
- The settings page no longer checks for updates online (a phone has no internet on the adapter's Wi-Fi); it
  links to the newest release.
- Options are a tap list; factory reset offers *Forget phones* / *Everything*.
- The release includes `flasher.html`, `flash.sh` and `flash_windows.bat`.
