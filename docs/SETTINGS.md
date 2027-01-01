# Settings

Join the adapter's Wi-Fi (`LeanLink-xxxx`, password `88888888`) and open <http://192.168.1.101/>.
Tap a setting to change it; LeanLink tells you what the chosen value does and asks before applying it.
**Most changes restart the adapter** (about 20 s); a connected phone reconnects by itself.

The vendor never documented these options. What follows comes from reading the firmware's own programs. Each
setting says how sure we are:

- **verified**: tried on a real adapter;
- **high**: the code path is clear, not every value was tried in a car;
- **medium / low**: partly inferred, because the CarPlay part of the firmware is encrypted and could not be read.

Settings are stored in a separate settings area of the flash and survive updates.

Some options appear only on some models (the page hides what your model does not support).

---

## Contents

- [Overview](#overview)
- [Wi-Fi channel](#wi-fi-channel)
- [Status LED](#status-led)
- [Start-up delay](#start-up-delay)
- [CarPlay video mode](#carplay-video-mode)
- [CarPlay audio after calls](#carplay-audio-after-calls)
- [CarPlay GPS source](#carplay-gps-source)
- [Phone connection](#phone-connection)
- [Clean start screen](#clean-start-screen)
- [Start screen image](#start-screen-image)
- [CarPlay diagnostics](#carplay-diagnostics)
- [Unit Type](#unit-type)
- [Restore factory settings](#restore-factory-settings)
- [Android Auto or CarPlay?](#android-auto-or-carplay)
- [Firmware update](#firmware-update)
- [Problem report](#problem-report)

## Overview

| Setting | Values | Use it when |
|---|---|---|
| Wi-Fi channel | 36 (default), 6, 149, 161 | The phone connection drops, or your device cannot see 5 GHz |
| Status LED | On, Off | The light bothers you at night |
| Start-up delay | Off, 15 s, 30 s | The car misses the adapter after starting the engine |
| CarPlay video mode | Standard, Compatibility | The CarPlay picture is black, frozen or distorted |
| CarPlay audio after calls | Standard, Re-sync after calls | CarPlay music stays silent after a phone call |
| CarPlay GPS source | Car GPS, Phone GPS only | The position in CarPlay maps jumps |
| Phone connection | Wait for the car (default), Fast start | You want Android Auto sooner and your car is ready quickly |
| Clean start screen | Off (default), On | You use a custom background and do not want the adapter's name, version and icons on the car screen |
| Start screen image | Default, Custom | You want your own picture (e.g. a car logo) on the car screen while the adapter waits for the phone |
| CarPlay diagnostics | Off (default), On | You were asked for the CarPlay screen size of your car |
| Unit Type | Default, Ford SYNC 2.0 | Only for a Ford SYNC 2.0 head unit with CarPlay |
| Restore factory settings | | Pairing problems; after the first install |

## Wi-Fi channel

Channel of the adapter's own Wi-Fi, which the phone uses for Android Auto / CarPlay.

| Value | What it does |
|---|---|
| **36 · 5 GHz** (LeanLink default) | Fast, allowed indoors and in cars all over Europe. Best choice for most people. |
| 6 · 2.4 GHz | Slower but reaches further and works with older phones and PCs without 5 GHz. |
| 149 · 5 GHz | The stock default. Fine in the USA and Asia; outside the common European band. |
| 161 · 5 GHz | Alternative upper 5 GHz channel (USA / Asia). |

**Change it when** the phone keeps dropping off the adapter's Wi-Fi, when there is interference on channel 36,
or temporarily when a device you want to use for installing cannot see 5 GHz.
The adapter restarts when the channel changes. Confidence: **verified**.

Other channels (1, 11, 40, 44, 48, 153, 157) can be set through
`http://192.168.1.101/cgi-bin/index.cgi?id=set&wifi=<channel>`.

## Status LED

| Value | What it does |
|---|---|
| **On** (default) | The LED shows the connection state. |
| Off | The LED stays dark. |

**Change it when** the light is distracting at night. A long press of the button on the adapter (where there is
one) toggles the same setting. Confidence: **verified**.

## Start-up delay

Waits before the adapter starts Bluetooth, Wi-Fi and its USB connection to the car.

| Value | What it does |
|---|---|
| **Off** (default, recommended) | Starts as soon as it has power. |
| 15 s | Starts 15 s after power-on. |
| 30 s | Starts 30 s after power-on. |

**Change it when** the car's head unit boots slowly and does not notice the adapter after you start the engine.

**CarPlay:** the times above apply to Android Auto. In CarPlay mode the delay is different: with *30 s* the adapter's
log shows a wait of 20 s, and Bluetooth and Wi-Fi start right away. How long *15 s* waits in CarPlay is not known yet.

Confidence: **high** for Android Auto (the delay is in the Android Auto service); for CarPlay taken from one log
([issue #7](https://github.com/lachyn/leanlink/issues/7)).

## CarPlay video mode

Only affects CarPlay; Android Auto video is passed through unchanged.

| Value | What it does |
|---|---|
| **Standard** (default) | Normal CarPlay video. |
| Compatibility | The vendor's alternative CarPlay video handling for head units that show a black, frozen or distorted picture. |

**Change it when** the CarPlay picture is broken on your head unit. What exactly changes is inside the vendor's
encrypted CarPlay module. Confidence: **high** that Android Auto ignores it (from the code); **low** for CarPlay (effect
not visible in the code).

## CarPlay audio after calls

Only affects CarPlay; no effect on Android Auto.

| Value | What it does |
|---|---|
| **Standard** (default) | Normal CarPlay audio handling. |
| Re-sync after calls | When a phone call ends, the adapter takes the car's main audio channel back once. |

**Change it when** music or navigation stays silent after a phone call in CarPlay. Confidence: **medium-high**.
(The vendor page also offered two more values that no part of the firmware we could read uses; LeanLink does
not show them.)

## CarPlay GPS source

Only affects CarPlay. Android Auto always uses the car's GPS when the car provides one.

| Value | What it does |
|---|---|
| **Car GPS** (default) | CarPlay may use the car's GPS signal. |
| Phone GPS only | The car's location data is not passed on; the iPhone uses its own GPS. |

**Change it when** your position jumps around in CarPlay maps (a weak or wrong GPS signal from the car).
Confidence: **low-medium**: the switch exists in the CarPlay library, but which value turns it on is inferred
from the code, not tested in a car.

## Phone connection

When the phone connects to the adapter in Android Auto mode.

| Value | What it does |
|---|---|
| **Wait for the car** (default) | Bluetooth starts only after the car asks for Android Auto. |
| Fast start | Bluetooth starts at power-on, so the phone connects while the car is still starting, about 20 s sooner. |

**Change it when** you want Android Auto sooner and your car is ready quickly. Go back to *Wait for the car* when the phone
connects to the adapter while the car is off, or when Android Auto keeps disconnecting after the car starts.

With *Fast start*, a phone that arrives about 25 s after the adapter got power can lose the connection: the vendor's program
sets up USB by itself at that moment. The start screen picture stays on; unplug the adapter and plug it in again.

With *Wait for the car* the very first connection can drop once after a few seconds: the adapter does not know the picture
format yet, stores it, restarts and connects again by itself. The same can happen when you change the phone or the car.

Only affects Android Auto. Versions 26122221 to 26122231 always waited for the car. The page creates or deletes
`/mnt/logo/ll_bt_fast` through `/cgi-bin/ll.cgi?btfast=1` / `btfast=0`. The setting survives updates; *Restore factory
settings: Everything* returns it to *Wait for the car*.

## Clean start screen

Hides the adapter's Bluetooth name, the version string and the Bluetooth and back-arrow icons on the car screen
while the adapter waits for the phone, so the splash looks like part of the car. Useful together with a custom
background image. Works in Android Auto and CarPlay mode.

| Value | What it does |
|---|---|
| **Off** (default) | The vendor's start screen as before. |
| On | The adapter's font and the two icons are replaced by empty copies at the next start. |

It is not a vendor setting: the page writes a marker file `/mnt/logo/ll_clean_splash` through
`/cgi-bin/ll.cgi?clean=1` (on) or `clean=0` (off); `/cgi-bin/ll.cgi` alone only reports the state as
`{"clean":0}` or `{"clean":1}`. The change **does not restart the adapter**; it takes effect the next time the
adapter starts (unplug it and plug it in again). The marker survives updates and is removed by *Restore factory
settings: Everything*.

**Restart banner.** Every change the page writes through `ll.cgi` (phone connection, clean start screen, start screen image, restore default, CarPlay diagnostics)
also creates `/tmp/ll_restart_needed` (tmpfs, gone after a reboot); the status answer then contains `"restart":1`. The page
shows an amber bar below the title: *Changes take effect after the adapter restarts.* with a *Restart now* button. It asks
for confirmation and then calls `/cgi-bin/index.cgi?id=set&conn=aoa` (the vendor restart that flash.sh also uses). The
bar appears again after a page reload as long as the adapter has not restarted.

**Pair your phone first**: with the option on, the adapter's Bluetooth name is no longer shown on the car screen.
Idea and first test on ly5140: [issue #1](https://github.com/lachyn/leanlink/issues/1). Confidence: **verified**
on ly5140 by the reporter (with hand-edited files); other models use the same method.

## Start screen image

Shows your own picture on the car screen while the adapter waits for the phone, in Android Auto and CarPlay
mode. On the settings page open *Start screen image*, pick a picture, choose how it fits, check the preview and press *Upload*.
*Restore default* brings back the LeanLink screens.

| Value | What it does |
|---|---|
| **Default** | The LeanLink start screens. |
| Custom | Your picture is used at the next start. |

| How the picture fits | What it does |
|---|---|
| **Show the whole picture** | The whole picture stays visible and centred; the rest is filled with the average colour of the picture's edge. A picture with another shape than the screen gets bars. |
| Fill the screen (crops the edges) | The picture covers the whole screen without bars; what does not fit is cropped evenly on both sides (or top and bottom). |

The preview shows the 800x480 file. The browser converts the picture for you and saves it as three **JPEG** files for the
three screen sizes (1024x480, 800x480, 768x884). The same picture is used for Android Auto and CarPlay. The
converter needs a current Chrome, Safari or Firefox. **Any photo works**, colourful and detailed ones too; dark
pictures look best at night. The pictures are stored in the adapter's **logo partition** (`/mnt/logo`, about 500 kB
free; the settings partition is far too small), so the page first removes the old pictures, reads the free space and
gives each of the three files a third of it (minus a 64 kB reserve, at most 280 kB). It saves each JPEG at quality
90 % and lowers the quality (85, 80, 70, 60, 50 %) until the file fits; if even 50 % does not fit, nothing is uploaded.
The script itself accepts up to 300 kB per file and keeps at least 64 kB free. The dialog shows the resulting sizes,
qualities and the free space on the adapter.

Uploading a picture also switches *Clean start screen* on (the adapter's name, version and icons would cover it);
*Restore default* switches it off again. You can still change it by hand. **Pair your phone first**. The change **does not restart the adapter**; it takes effect the next time the adapter starts
(unplug it and plug it in again).

### How the car places the picture

The adapter offers the car three picture sizes, but **the car decides** which one it uses and how it puts it on
the screen. LeanLink cannot see that from the adapter, and it differs from car to car. Known cases:

| Car | Mode | Clean start screen | What the car does |
|---|---|---|---|
| Volvo XC60 2023 (Google built-in), CarPlay window about 768×720 | CarPlay | Off | Uses **800x480**, stretched to the whole window (a round logo comes out about 1.5× taller than wide) |
| same | CarPlay | On | Uses **800x480** at 1:1 from the **top-left corner**, cropped on the right at 768 px, black below it; a picture centred in 800x480 ends up 16 px right of and 120 px above the middle of the window |
| Peugeot e-208 2021 (Mini Pico) | CarPlay | On (after upload) | Uses **1024x480** at 1:1 from the **top-left corner** of a larger window, the rest stays empty. The car reports a 1920x720 window (from a problem report), so no placement inside the 1024x480 picture can centre it |
| VW Amarok | Android Auto | On (after upload) | Uses **800x480** on the whole screen, not cropped and not stretched (checked with the calibration chart). A 1024x480 picture had bars above and below, because the settings page added them when fitting it into 800x480: use *Fill the screen* or a picture made in 800x480 |

Thanks to [issue #3](https://github.com/lachyn/leanlink/issues/3) for the Volvo measurements and the Peugeot photos. In the Volvo case the
logo sits in the middle of the window when it is centred at (384, 360) of the 800x480 picture. The settings page
does not do that yet: it always centres the picture in each of the three sizes. *Fill the screen* does not help there either. Other Volvos and Polestars with Google
built-in probably behave the same, but only the XC60 has been checked.

**CarPlay since 26122231-LL (confirmed in the Peugeot e-208).** The table above describes earlier versions. The invisible font of the
clean start screen now keeps the vendor's text widths, because with zero widths the vendor program reported *Text has zero
width* and skipped stretching the picture. About 15 seconds after CarPlay connects, the adapter saves the car's
screen size in `/mnt/logo/ll_cp_size`. At the next start it prepares the picture for that size: cropped around the centre and
squeezed, so that it has the right proportions once it is stretched to the screen. This also applies to *Show the whole
picture* and to the calibration chart. In another car the first start still uses the size of the previous one. *Restore default* forgets the
size. Android Auto does not use it.

**Calibration chart.** To see what your car does, open *Start screen image*, press *Calibration chart*, then *Upload*,
and restart the adapter. The chart replaces your picture (upload your own again afterwards; uploading switches
*Clean start screen* on, like a picture does, so the chart is shown the same way your picture would be). On the car
screen:

- the **large label** (`1024x480`, `800x480` or `768x884`) tells which of the three files the car uses;
- the **coloured edges** with their names (TOP red, RIGHT green, BOTTOM blue, LEFT yellow) show where the car crops: a
  missing edge is cut off;
- the **pixel ruler** (lines every 100 px with numbers along the top and left) shows how much is cut off;
- the **circle** must stay round: an oval means the car stretches the picture;
- the **orange cross** marks the centre of the picture, so you can see how far it is from the centre of the screen.

A photo of the chart on the car screen in an issue helps to make the placement right for that car. The chart is drawn
in the browser; it is uploaded like any other picture. Confidence: **verified on
an ly5140 adapter with the Android Auto head unit emulator** (it used 800x480, stretched to the whole 1280x720 screen).

It is not a vendor setting: the files are stored as `/mnt/logo/ll_splash/<WxH>.jpg` through
`POST /cgi-bin/ll.cgi?img=<WxH>`. The script accepts only a JPEG that the on-adapter decoder `ll_jpg2bmp --check`
decodes completely to exactly that size (a wrong size shows a black screen, see
[issue #1](https://github.com/lachyn/leanlink/issues/1)). The vendor's start screen converter cannot read JPEG, so at
every start the boot script decodes the files into 24-bit BMPs in RAM (`/tmp/ll_splash`, a second or two) and hands
those to the vendor program; a file that does not decode is skipped and the LeanLink picture is shown. Pictures
uploaded by earlier builds (`<WxH>.png`) keep working until you upload a new one.
`/cgi-bin/ll.cgi?img=reset` deletes them (and the remembered CarPlay screen size; the Android Auto certificate `/mnt/logo/raa.crt` is never
touched); `/cgi-bin/ll.cgi` reports `{"clean":0,"splash":["1024x480"],"free_kb":504}`. The pictures survive
updates and are removed by *Restore factory settings: Everything*. Confidence: **verified on
an ly6071 and an ly5140 adapter** (upload, replacing the largest pictures, start screen in the Android Auto emulator).

## CarPlay diagnostics

For testers. The adapter writes the display size and view areas the car sends in CarPlay (at most 100 lines) to the system
log, and so to the problem report. We need them to place the start screen picture by the car's real CarPlay window
([issue #3](https://github.com/lachyn/leanlink/issues/3)).

| Value | What it does |
|---|---|
| **Off** (default) | Nothing is logged. |
| On | The lines are logged from the next start. The filter runs during the whole CarPlay session, so switch it off afterwards. |

1. Switch it on and restart the adapter.
2. Connect CarPlay in the car and leave it on for a minute.
3. *Save problem report* before you unplug the adapter or switch the car off: the log is lost without power.

Only affects CarPlay. The page creates or deletes `/mnt/logo/ll_cp_debug` through `/cgi-bin/ll.cgi?cplog=1` / `cplog=0`. The
setting survives updates; *Restore factory settings: Everything* switches it off. Confidence: **not yet confirmed with
a real CarPlay car**.

## Unit Type

| Value | What it does |
|---|---|
| **Default (For Most CarPlay Units)** | Normal behaviour. |
| Ford SYNC 2.0 Specific | Vendor adjustments for Ford SYNC 2.0 head units. |

**Change it when** you have a Ford with SYNC 2.0 and CarPlay misbehaves. The adjustments live in the vendor's
encrypted CarPlay module; we could not see what they do. Confidence: **low** (effect unknown).

## Restore factory settings

Tapping the row offers two choices; LeanLink stays installed with both, and the next start is in Android Auto
mode (an iPhone switches the adapter to CarPlay by itself). Pair your phone again afterwards.

| Choice | Request | What it clears |
|---|---|---|
| **Forget phones** | `id=set&rst=1` | Paired phones and the stored Android Auto / CarPlay mode; the settings on this page stay |
| **Everything** | `id=set&rst=2` | Everything the adapter stores in `/mnt/UDISK` (`rm -rf`): also the settings on this page. The page first resets what LeanLink stores in `/mnt/logo`: the start screen picture, *Clean start screen*, *CarPlay diagnostics*, *Phone connection* and the copy of the picture format |

*Forget phones* is enough for pairing problems. Confidence: **verified** for *Forget phones*, **medium** for
*Everything* (taken from the firmware code, not tried in a car).

**Use it** after the first installation from stock firmware, when a phone no longer pairs or reconnects, or
before giving the adapter to someone else (then choose *Everything*).

---

## Android Auto or CarPlay?

There is no setting for this: the adapter decides by itself.

- After installation or a factory reset it starts in **Android Auto** mode.
- When an **iPhone** connects, the vendor software switches to CarPlay (the adapter restarts once).
- When an **Android phone** asks for Android Auto while the adapter is in CarPlay mode and no iPhone is
  connected, LeanLink switches back to Android Auto (not within the first 25 s after power-on, so a passenger's
  phone cannot kick out an iPhone that is still reconnecting).
- There is no reliable "force mode" request: `id=set&conn=aoa` / `conn=cp` only store the text and restart the
  adapter, the mode stays as it was. To go back to Android Auto, switch off Bluetooth on the iPhone and connect
  the Android phone.

## Firmware update

Shows the installed version and a link to the newest LeanLink release. Download the image while you have
internet, then pick it here: the page checks that it is complete, has a valid checksum and is for this
model before uploading it. Stock vendor images are accepted too, which is how you go back to stock.

Vendor online updates are disabled because they would replace LeanLink with the stock firmware without asking.

## Problem report

Fill in the car make, model, year and a description, then *Save problem report*. The adapter's status and system
log are saved as a text file on your device, with serial numbers, MAC addresses, paired phone names, phone
numbers and song titles masked (up to 26122229-LL some of these were left in). Have a look at the file before you post it. The page then offers a pre-filled GitHub issue to which you attach the file. Nothing is sent to the
vendor or anywhere else automatically.

The system log can also be downloaded by hand from `http://192.168.1.101/cgi-bin/index.cgi?id=logcat` and
decoded with `python3 tools/decode_logcat.py log.gz log.txt`.
