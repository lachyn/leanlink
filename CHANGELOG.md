# Changelog

Release images and checksums: <https://github.com/lachyn/leanlink/releases>. Versions are the build number the
adapter shows (*Build Number* `<version>.<project>.2.LL`).

## 26122223-LL

- **Removed the "Android Auto certificate" setting.** Choosing *Built-in* made `raaservice` skip starting the USB
  function, so the adapter never appeared to the car and Android Auto was dead. Adapters that already have it set are
  repaired at start. The same repair covers the mark the vendor program writes itself when a phone rejects the
  certificate as expired, which would also have left the adapter invisible to the car.
- **Renewed Android Auto certificate** (valid until February 2027) on both models. The previous one expires on
  23 December 2026; please update before then.
- **Restart banner.** After any change of the clean start screen or the start screen image the settings page shows an
  amber bar "Changes take effect after the adapter restarts" with a *Restart now* button (confirmation first, vendor
  restart). `ll.cgi` reports it as `"restart":1` until the adapter reboots.
- **Restore factory settings: Everything** also removes the custom start screen picture (*Forget phones* keeps it);
  the dialog text says so in all 11 languages.
- **ly5140 (Mini Cube 3.0) is built on the vendor's newer firmware `26120715.5140.2`** (December 2026): CarPlay
  libraries updated, a renewed Android Auto certificate; the Android Auto program itself is unchanged. The start
  script unpacks the vendor's new second CarPlay package. ly6071 stays on `26101215.6071.2` (no newer stable) but
  gets the same renewed Android Auto certificate (valid until February 2027) from the vendor's test build.
- **Start screen image.** New row on the settings page: pick any picture and the browser fits it to the car
  screen, saves it as JPEG (quality lowered automatically until it fits) and uploads it for the Android Auto and
  CarPlay start screens and switches *Clean start screen* on (off again with *Restore default*). The vendor converter cannot read JPEG, so the adapter decodes the pictures into RAM at each
  start with a small built-in decoder (`ll_jpg2bmp`, stb_image); a picture that does not decode is skipped. The
  pictures are stored in the adapter's logo partition (`/mnt/logo`, never touching the Android Auto certificate), the
  page shows the sizes and the free space. Colourful, detailed photos work; dark ones look best at night.
  *Restore default* removes it. Takes effect after the adapter restarts; combine with *Clean start screen*
  (issue #1, part 1). To make room, five unused vendor pictures (BT04 remote, Ottopilot) became transparent.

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
