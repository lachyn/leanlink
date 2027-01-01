<p align="center"><img src="docs/assets/logo.svg" width="96" height="96" alt="LeanLink logo"></p>

<h1 align="center">LeanLink</h1>

<p align="center"><b>Wireless Android Auto &amp; CarPlay · debloated</b><br>
A fixed and slimmed-down firmware for cheap wireless Android Auto / CarPlay USB adapters.</p>

---

> **Still on an older version? Update.** The Android Auto certificate in LeanLink up to 26122222-LL and in the stock
> firmware expired on 23 December 2026. On the cars and phones tested so far that makes no difference, but one tester
> reported that the adapter stopped working. Newer versions have a renewed certificate:
> [latest release](https://github.com/lachyn/leanlink/releases/latest).

## Contents

- [What it is](#what-it-is)
- [Why](#why)
- [Who it is for](#who-it-is-for)
- [How to install](#how-to-install)
- [Fast start or wait for the car](#fast-start-or-wait-for-the-car)
- [Česky](#česky)
- [Documentation](#documentation)
- [Changelog](CHANGELOG.md)
- [License and credits](#license-and-credits)

## What it is

LeanLink is a repaired version of the firmware that ships on several low-cost wireless Android Auto and CarPlay
adapters (the small USB dongles that make a wired car system wireless). It keeps the vendor's own Android Auto and
CarPlay programs and only changes how they are started, plus the settings page and the start-up screens. It
installs like an official update, over the adapter's own Wi-Fi, and you can go back to the stock firmware the
same way.

## Why

On the stock firmware these adapters:

- drop the phone every few seconds;
- leave the car's USB port dead until you unplug the adapter;
- let the phone connect before the car is ready, which in some cars ends in a crash and repeated disconnecting (see
  [Fast start or wait for the car](#fast-start-or-wait-for-the-car));
- start in CarPlay after a reset or an update, so Android-only cars never see Android Auto;
- stay in CarPlay once an iPhone has used them and ignore Android phones;
- waste the radio on features nobody needs (a phone app link that scans all the time, Huawei HiCar);
- have a settings page with unexplained "Mode 1 / Mode 2" options and vendor cloud updates that would silently
  put the stock firmware back.

LeanLink fixes all of that. It switches between Android Auto and CarPlay by itself, names the adapter
`LeanLink-xxxx`, explains every setting, checks update files before installing them and saves problem reports
locally instead of sending them anywhere. It also lets you put **your own picture on the start screen** (any photo or
logo, uploaded from the phone on the settings page) and hide the adapter's name and icons there.
Details: [How it works](docs/HOW-IT-WORKS.md), [Settings](docs/SETTINGS.md).

## Who it is for

Owners of these adapters (the **project ID decides, not the name on the box**):

| Retail product | Project ID | Stock firmware tested |
|---|---|---|
| Ottocast Mini Pico (`CA525-T`) | `ly6071` | `26101215.6071.2` |
| Ottocast Mini Cube 3.0 (`CP88-T`) | `ly5140` | `26120715.5140.2` |

Where these are sold (search names, so you can recognise your box):

| Retail product | Model on the box | Alza.cz | Alza order code |
|---|---|---|---|
| Ottocast Mini Pico – CarPlay kit | `CA525-T` | [product page](https://www.alza.cz/ottocast-mini-pico-d13244732.htm) | `MOTO98844` |
| Ottocast Mini Cube 3.0 – CarPlay kit | `CP88-T` | [product page](https://www.alza.cz/ottocast-mini-cube-3-0-d13089339.htm) | `MOTO98755` |

Ottocast Mini Cube 3.0 `CP88-TC` (USB-C, [Alza](https://www.alza.cz/ottocast-mini-cube-3-0-cp88-tc-d13205434.htm),
`MOTO98792`) is `ly5140` too: a user runs LeanLink on it with CarPlay
([issue #3](https://github.com/lachyn/leanlink/issues/3)); we have not tested it ourselves.

XARI CP10 (the box also says Ottocast and "Mini Pebble CP10", sold in Poland) is `ly6071`: a user runs LeanLink on it
with wireless Android Auto ([issue #5](https://github.com/lachyn/leanlink/issues/5)); we have not tested it ourselves.

Related model, **not tested** (same vendor platform, project ID not verified; check *Build Number* as described
below before installing anything): Ottocast Mini Nova `CA530-T`
([Alza](https://www.alza.cz/ottocast-mini-nova-d13681351.htm), `MOTO987933`). If yours reports
`.6071.2` or `.5140.2`, it is supported; if not, open an issue with its Build Number.

Other adapters that report project `ly6071` or `ly5140` should work too. To find yours: power the adapter from
USB, join its Wi-Fi (`CAR2-xxxx`, password `88888888`), open <http://192.168.1.101/> and look at
*Build Number*: it ends with `.6071.2` or `.5140.2`. The two images are not interchangeable.
`flasher.html` does not check the model, so compare it yourself; the scripts and the LeanLink page do.

## How to install

1. While you have internet, download the image for your project ID (`leanlink-6071-…` or `leanlink-5140-…`)
   from the [latest release](https://github.com/lachyn/leanlink/releases/latest), and `flasher.html` if the
   adapter still runs the stock firmware. The adapter's Wi-Fi has no internet.
2. Plug the adapter into a USB port that stays powered.
3. On the phone: switch Bluetooth off (so Android Auto / CarPlay let go of the adapter), join the adapter's
   Wi-Fi (password `88888888`), stay connected although it has no internet, and switch mobile data off.
4. Upload the image: from stock with `flasher.html` (or the scripts), from LeanLink on <http://192.168.1.101/>
   → *Firmware update*. Wait about 2 minutes and do not unplug.
5. After the first install from stock: *Restore factory settings* → *Forget phones*, then pair your phone again
   in the car.

All steps, scripts for Windows, macOS and Linux, and how to go back to stock:
[Installing LeanLink](docs/FLASHING.md).

## Fast start or wait for the car

In Android Auto mode you choose on the settings page (*Phone connection*) when the phone connects:

| | Fast start (default) | Wait for the car |
|---|---|---|
| The phone connects | as soon as the adapter has power | after the car asks for Android Auto |
| The car sees the adapter after | about 10 s | about 30 s |
| Choose it when | everything works | the phone connects to a car that is off, or Android Auto keeps disconnecting after the car starts |

**Why there are two.** Some cars keep the USB port powered when they are off, or are ready later than the phone. The phone
then connects, gets no answer, disconnects after 10 s and the adapter's Android Auto program crashes. *Wait for the car*
prevents that, but every start takes about 20 s longer: without a phone the vendor's program shows the adapter to the car
only after 25 s. Meanwhile the car shows its own screen and then the start screen picture.

**Updating from 26122221 to 26122231?** Those versions always waited. After the update *Fast start* is on. If your car had
the problem above, set *Wait for the car* again and restart the adapter. CarPlay is not affected.

## Česky

**LeanLink** je opravený firmware pro bezdrátové adaptéry Android Auto a CarPlay **Ottocast Mini Pico**
(`CA525-T`, Alza `MOTO98844`) a **Ottocast Mini Cube 3.0** (`CP88-T`, Alza `MOTO98755`). Řeší odpojování
telefonu každých pár sekund, mrtvý USB port auta do vytažení adaptéru, start v CarPlay místo Android Auto a
adaptér, který po iPhonu ignoruje Android. Na úvodní obrazovku v autě si můžete z telefonu nahrát **vlastní
obrázek** (libovolnou fotku nebo logo). Instaluje se jako běžná aktualizace přes Wi-Fi adaptéru a jde se vrátit
k původnímu firmwaru.

**Máte starší verzi? Aktualizujte.** Certifikát Android Auto v LeanLinku do verze 26122222-LL a v původním firmwaru
vypršel 23. 12. 2026. Na dosud vyzkoušených autech a telefonech to nevadí, ale jeden tester hlásil, že mu adaptér přestal
fungovat. Novější verze mají nový certifikát: [poslední vydání](https://github.com/lachyn/leanlink/releases/latest).

### Instalace

Nejdřív zjistěte model: napájejte adaptér z USB, připojte se k jeho Wi-Fi (`CAR2-xxxx` nebo `LeanLink-xxxx`,
heslo `88888888`), otevřete <http://192.168.1.101/> a podívejte se na *Build Number*. Končí na `.6071.2`
(Mini Pico) nebo `.5140.2` (Mini Cube 3.0). Obrazy pro oba modely nejsou zaměnitelné.
`flasher.html` model nekontroluje, porovnejte ho sami; skripty a stránka LeanLinku ho kontrolují.

1. Dokud máte internet, stáhněte z [posledního vydání](https://github.com/lachyn/leanlink/releases/latest)
   obraz pro svůj model (`leanlink-6071-…` nebo `leanlink-5140-…`), a pokud adaptér ještě běží na původním
   firmwaru, také `flasher.html`. Wi-Fi adaptéru internet nemá.
2. Zapojte adaptér do USB, které zůstane napájené.
3. V telefonu vypněte Bluetooth (aby Android Auto / CarPlay adaptér pustily), připojte se k Wi-Fi adaptéru
   (heslo `88888888`), zůstaňte připojení, i když telefon hlásí „bez internetu“, a vypněte mobilní data.
4. Nahrajte obraz: z původního firmwaru přes `flasher.html` (nebo skripty), z LeanLinku na
   <http://192.168.1.101/> → *Aktualizace firmwaru* → *Nahrát a nainstalovat*. Počkejte asi 2 minuty a
   adaptér nevytahujte.
5. Po první instalaci z původního firmwaru: *Obnovit tovární nastavení* → *Zapomenout telefony* a telefon
   znovu spárujte v autě.

### Rychlý start, nebo čekat na auto

V režimu Android Auto si na stránce nastavení (*Připojení telefonu*) vyberete, kdy se telefon připojí:

| | Rychlý start (výchozí) | Čekat na auto |
|---|---|---|
| Telefon se připojí | hned, jak má adaptér napájení | až si auto řekne o Android Auto |
| Auto uvidí adaptér asi za | 10 s | 30 s |
| Kdy zvolit | když vše funguje | když se telefon připojuje k vypnutému autu nebo se Android Auto po nastartování opakovaně odpojuje |

**Proč jsou dvě možnosti.** Některá auta nechávají USB pod napětím i po vypnutí nebo jsou připravená později než telefon.
Telefon se pak připojí, auto neodpoví, po 10 s se telefon odpojí a program Android Auto v adaptéru spadne. *Čekat na auto*
tomu zabrání, ale každý start trvá asi o 20 s déle: bez telefonu ukáže program výrobce adaptér autu až po 25 s. Auto mezitím
ukazuje vlastní obrazovku a potom úvodní obrázek.

**Aktualizujete z verze 26122221 až 26122231?** Ty čekaly na auto vždy. Po aktualizaci je zapnutý *Rychlý start*. Pokud vaše
auto mělo popsaný problém, nastavte znovu *Čekat na auto* a adaptér restartujte. CarPlay se to netýká.

### Další návody

Skripty pro Windows, macOS a Linux, návrat k původnímu firmwaru a řešení problémů:
[Installing LeanLink](docs/FLASHING.md) (anglicky).

## Documentation

- [Installing LeanLink](docs/FLASHING.md): all platforms, going back to stock, recovery
- [Settings](docs/SETTINGS.md): every option on the adapter's page, what it does and when to change it
- [How it works](docs/HOW-IT-WORKS.md): what LeanLink fixes and adds, boot flow, the evidence for each bug
- [Building](docs/BUILDING.md): build the image yourself, verify a release, repository layout, debugging
- [Changelog](CHANGELOG.md): what changed in each release

## License and credits

LeanLink's own code and documentation are released under the [MIT License](LICENSE). The vendor's firmware is
not covered by it, and the stock update images are never published here. The splash screens in
`tools/branding/png/` are re-coloured versions of the vendor's start-up screens. The update format of this platform was
first documented by the **CatPlay** project; `tools/leanlink_ota.py` is an independent implementation.
The start screen JPEG decoder `tools/jpeg2bmp/` contains **stb_image** by Sean Barrett (public domain / MIT, `stb_image.h`).

LeanLink is an independent project, **not affiliated with, endorsed by or supported by** Shenzhen LiaoYuan,
Ottocast, Google or Apple. "Android Auto" is a trademark of Google LLC, "CarPlay" is a trademark of Apple Inc.
LeanLink release images contain the vendor's binaries unmodified, as shipped in the vendor's public update, with
LeanLink's changes applied. One fix to the vendor's Android Auto program (two bytes) is applied only to its copy in
memory at each start, and only when the program is exactly the known version; see [How it works](docs/HOW-IT-WORKS.md). Installing modified firmware is at your own risk.
