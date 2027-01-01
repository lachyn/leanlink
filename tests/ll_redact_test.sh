#!/bin/bash
# llRedact() of the settings page: nothing private may stay in a problem report. All data below is made up.
. "$(dirname "$0")/need.sh"; need node
exec node - "$(cd "$(dirname "$0")/.." && pwd)/tools/webui/leanlink.js" <<'EOF'
const src = require("fs").readFileSync(process.argv[2], "utf8");
const a = src.indexOf("function llRedact(t) {"), b = src.indexOf("\n}\n", a);
const llRedact = new Function(src.slice(a, b + 2) + "return llRedact;")();
let bad = 0;
const ok = (n, c, o) => { console.log((c ? "ok    " : "FAIL  ") + n + (c ? "" : ": " + o)); if (!c) bad = 1; };
const gone = (n, line, ...secrets) => { const o = llRedact(line); ok(n, secrets.every(s => !o.includes(s)), o); };
const same = (n, line) => { const o = llRedact(line); ok(n, o === line, o); };
const tx = 'I btapp   : src/app/stack_serial.c:52 serial_log_outgoing() serial tx ok /dev/rf_serial nbytes=79: ';
gone("name and address after a literal \\r\\n", tx + '"IB\\r\\nJHA1B2C3D4E5F6\\r\\nSAsomebody\\r\\nUS\\r\\n"', "D4E5F6", "somebody");
gone("name with a quote", tx + '"SAsome"body\\r\\n"', "some", "body");
gone("paired phone", tx + '"MX1A1B2C3D4E5F6somebody\\r\\n"', "D4E5F6", "somebody");
gone("adapter address", tx + '"MZ1A1B2C3D4E5F6\\r\\n"', "D4E5F6");
gone("song on the serial line", tx + '"MISome Song.Some Band.142861.0.0\\r\\n"', "Song", "Band");
gone("same with real line breaks", "IB\nJHA1B2C3D4E5F6\nSAsomebody\n", "D4E5F6", "somebody");
gone("song title", 'goc_ind_emit_mi() GOC IND MI emit scope=full title="A "Song"" artist="Band" len="1"', "Song", "Band");
gone("song attribute", 'AVRCP GET_ELEMENT attr id=0x00000001 (TITLE) total_len=4 emit_len=4 value="Song"', "Song");
gone("caller number", "HFP_HF_RX: '\\r\\n+CLIP: \"+420123456789\",145\\r\\n'", "123456789");
gone("call list", "HFP_HF_RX: '\\r\\n+CLCC: 1,1,4,0,0,\"123456789\",129\\r\\n'", "123456789");
gone("dialled number", "HFP_TX ATD123456789;\\r", "123456789");
gone("dial command", "handle_line() SERIAL CMD[goc]: AT#CW123456789", "123456789");
gone("device name", "GOC MM set device name: somebody", "somebody");
gone("CarPlay serial number", "SetSerialNumber=0123456789abcdef0123456789abcdef01234567", "89abcdef01234567");
gone("MAC with separators", "bt A1:B2:C3:D4:E5:F6 (somebody)", "D4:E5", "somebody");
gone("Wi-Fi address with spaces", "[    1.524835] interface add:a1 b2 c3 d4 e5 f6", "d4 e5", "f6");
gone("phone address with commas", "[   28.547045] deinit:macaddr:a1,b2,c3,d4,e5,f6", "d4,e5", "f6");
gone("chip identifier, both lines", "[    0.185801] unique_id=0123456789abcdef0123456789abcdef\n[    0.185813] unique_id=89abcdef01234567", "0123456789", "89abcdef");
gone("serial number in the status", '"sn": "0123456789abcdef0123456789abcdef"', "89abcdef");
gone("address split over two dump lines", "D [rcpp]  :         +0000: 1a646576 643d4131 |^deviceid=A1:B2:| (141 bytes)\nD [rcpp]  :         +0010: 43333a44 |C3:D4:E5:F6^feat|", "A1:B2", "D4:E5", "43333a44");
gone("dump continued after a break", "D [rcpp]  : Info: 43333a44 |C3:D4:E5:F6^x|\n", "D4:E5", "43333a44");
gone("adapter address in a vendor command", "aic_log_hex() aic: TX[10] 01 70 fc 06 f6 e5 d4 c3 b2 a1", "f6 e5");
gone("address as a decimal number", "AirPlay-Receiver-Device-ID: 177789443016182", "177789443016182");
gone("UUID followed by more text", "_$01234567-89ab-cdef-0123-456789abcdef_Darwin", "abcdef_");
gone("name with brackets after an address", "A1:B2:C3:D4:E5:F6 (iPhone (15) Some Body)", "Some", "Body", "iPhone");
gone("name with a comma", "store name=iPhone, Some Body", "Some", "Body");
gone("name that looks like hex", "IB\nSAADA\n", "ADA");
same("car model stays", 'manufacturer=[PEUGEOT],model=[Peugeot P21 Elec]');
ok("car model after a name stays", llRedact("huInfo name=[x],manufacturer=[PEUGEOT],model=[P21]").endsWith("name=<redacted>,manufacturer=[PEUGEOT],model=[P21]"), "");
same("display size stays", 'D [rcpp]  : adjust before screenWidth = 1920, screenHight = 720, screenFps = 25 ');
same("picture size stays", "ly_startEncode2 huw =1920  huh =720  bgw =1024  bgh =480  ver =26122229.6071.2.LL  color =0");
same("harmless serial command stays", tx + '"PO2\\r\\n"');
same("harmless query stays", "handle_line() SERIAL CMD[rf]: AT#QI\nnext line");
same("HFP state stays", "HFP_HF_RX: '\\r\\n+CIEV: 5,2\\r\\n'");
process.exit(bad);
EOF
