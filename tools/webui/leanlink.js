/* LeanLink web UI additions: local firmware upload with in-browser verification.
   Online updates from the vendor bucket are disabled because they would replace the patched firmware. */
var LL_KEY_HEX = "@@KEY@@";
var LL_LATEST = "@@LATEST@@";  /* GitHub page of the newest release */
var LL_ISSUES = "@@ISSUES@@";
var llAppver = "";

/* ---- Language: picked automatically from the browser, like the vendor page does with its language files.
   Dictionaries come from tools/webui/i18n/*.json and are inserted by the builder. ---- */
var LL_TR = @@I18N@@;
var LL_LANG = (function () {
	var l = String((navigator.languages && navigator.languages[0]) || navigator.language || "en").toLowerCase();
	if (/^sk/.test(l)) return LL_TR.sk ? "sk" : "cs";
	var two = l.slice(0, 2);
	return LL_TR[two] ? two : "en";
})();
/* Czech / Slovak / Polish typography: no line break after a one-letter preposition or conjunction, nor between
   a number and its unit (non-breaking space, like the "vlna" filter). */
function llVlna(r) {
	if (!/^(cs|sk|pl)$/.test(LL_LANG)) return r;
	return r.replace(/(^|[\s(„>])([ksvzouaiwKSVZOUAIW]) /g, "$1$2\u00a0")
		.replace(/(\d) (?=(s|ms|min|h|GHz|MHz|MB|kB|Kč|%)(?![\w\u00c0-\u024f]))/g, "$1\u00a0");
}
function T(s, args) {
	var d = LL_TR[LL_LANG] || {}, e = LL_TR.en || {};
	var r = d[s] != null ? d[s] : (e[s] != null ? e[s] : s);
	if (args) for (var i = 0; i < args.length; i++) r = r.split("{" + i + "}").join(args[i]);
	return llVlna(r);
}
function llI18nPage() {
	document.documentElement.lang = LL_LANG;
	var ids = { ll_sub: "Wireless Android Auto & CarPlay · debloated", ll_fwtitle: "Firmware update",
		ll_go: "Upload and install", ll_foot: "not affiliated with the vendor", txt9_ll: "Save problem report" };
	Object.keys(ids).forEach(function (id) { var e = document.getElementById(id); if (e) e.textContent = T(ids[id]); });
	/* Vendor section titles come from the box's own language file (no Czech there): translate the English ones. */
	var d = LL_TR[LL_LANG] || {};
	for (var i = 0; i < 22; i++) {
		var e = document.getElementById("txt" + i), k = e ? e.textContent.replace(/:$/, "").trim() : "";
		if (e && d[k]) e.textContent = llVlna(d[k]);
	}
	var t = document.getElementById("txt_desc"); if (t) t.placeholder = T("Please enter text here");
}
var llFile = null, llDevProject = null;

function llKey() {
	var k = new Uint8Array(256);
	for (var i = 0; i < 256; i++) k[i] = parseInt(LL_KEY_HEX.substr(i * 2, 2), 16);
	return k;
}

function llMd5(b) {
	var K = [], S = [7, 12, 17, 22, 5, 9, 14, 20, 4, 11, 16, 23, 6, 10, 15, 21], i;
	for (i = 0; i < 64; i++) K[i] = Math.floor(Math.abs(Math.sin(i + 1)) * 4294967296) | 0;
	var n = b.length, nb = ((n + 8) >>> 6) + 1, w = new Int32Array(nb * 16);
	for (i = 0; i < n; i++) w[i >> 2] |= b[i] << ((i % 4) * 8);
	w[n >> 2] |= 0x80 << ((n % 4) * 8);
	w[nb * 16 - 2] = (n * 8) | 0;
	w[nb * 16 - 1] = Math.floor(n / 536870912) | 0;
	var a0 = 0x67452301, b0 = 0xefcdab89 | 0, c0 = 0x98badcfe | 0, d0 = 0x10325476;
	for (var j = 0; j < w.length; j += 16) {
		var A = a0, B = b0, C = c0, D = d0, F, g;
		for (i = 0; i < 64; i++) {
			var r = i >> 4;
			if (r == 0) { F = (B & C) | (~B & D); g = i; }
			else if (r == 1) { F = (D & B) | (~D & C); g = (5 * i + 1) % 16; }
			else if (r == 2) { F = B ^ C ^ D; g = (3 * i + 5) % 16; }
			else { F = C ^ (B | ~D); g = (7 * i) % 16; }
			var s = S[r * 4 + (i % 4)], t = D;
			D = C; C = B;
			var x = (A + F + K[i] + w[j + g]) | 0;
			B = (B + ((x << s) | (x >>> (32 - s)))) | 0;
			A = t;
		}
		a0 = (a0 + A) | 0; b0 = (b0 + B) | 0; c0 = (c0 + C) | 0; d0 = (d0 + D) | 0;
	}
	var h = "";
	[a0, b0, c0, d0].forEach(function (v) {
		for (var k = 0; k < 4; k++) h += ("0" + ((v >>> (k * 8)) & 255).toString(16)).slice(-2);
	});
	return h;
}

/* Returns {ok, project, error, size} for an encrypted update.img (Uint8Array). */
function llVerify(enc) {
	var key = llKey(), d = new Uint8Array(enc.length);
	for (var i = 0; i < enc.length; i++) d[i] = enc[i] ^ key[i & 255];
	var head = String.fromCharCode.apply(null, d.subarray(0, 45));
	var m = /^([0-9a-f]{32})  update\.swu\n$/i.exec(head);
	if (!m) return { ok: false, error: T("not a firmware image for this platform (bad header)") };
	var body = d.subarray(45);
	var tail = String.fromCharCode.apply(null, body.subarray(Math.max(0, body.length - 2048)));
	if (tail.indexOf("TRAILER!!!") < 0) return { ok: false, error: T("image is truncated (no archive trailer)") };
	if (llMd5(body) != m[1].toLowerCase()) return { ok: false, error: T("checksum mismatch (corrupted download?)") };
	var meta = String.fromCharCode.apply(null, body.subarray(0, Math.min(body.length, 16384)));
	var p = /ly_project_name\s*=\s*"(ly\d+)"/.exec(meta);
	if (!p) return { ok: false, error: T("image does not declare a project") };
	return { ok: true, project: p[1], size: enc.length };
}

function llSet(id, html) { var e = document.getElementById(id); if (e) e.innerHTML = html; }
function llProg(v) { var e = document.getElementById("ll_prog"); if (e) e.style.width = (0 | v) + "%"; }
function llBtn(on) {
	var b = document.getElementById("ll_go");
	if (b) b.className = "weui-btn weui-btn_primary" + (on ? "" : " weui-btn_disabled");
}

function llInit(j) {
	var v = (j.sys && j.sys.appver) ? j.sys.appver : "";
	llAppver = v;
	llDevProject = "ly" + (v.split(".")[1] || "");
	llSet("ll_ver", v);
	llI18nPage();
llSet("ll_note", T("NOTE", [llDevProject]));
	llSettings(j);
	llOnline();
}

/* Settings with real meanings (decoded from raaservice / lylinkapp, see docs/SETTINGS.md).
   Most changes restart the box. */
var LL_SET = {
	led:   { row: "div_led", title: "Status LED", opts: ["On", "Off"],
		notes: ["The LED shows the connection state.", "The LED stays dark."],
		help: "Switches the light on the box off, e.g. if it is distracting at night." },
	delay: { row: "div_delay", title: "Start-up delay", opts: ["Off", "15 s", "30 s"],
		notes: ["The box starts right away (recommended).", "Bluetooth, Wi-Fi and USB start 15 s after power-on.", "Bluetooth, Wi-Fi and USB start 30 s after power-on."],
		help: "Wait before the box appears to the car. Use only if the car misses the adapter after starting the engine." },
	vid:   { row: "div_vid", title: "CarPlay video mode", opts: ["Standard", "Compatibility"],
		notes: ["Default CarPlay video.", "Vendor compatibility mode for CarPlay video; its exact behaviour is not documented."],
		help: "CarPlay only, no effect on Android Auto. Try Compatibility only if the CarPlay picture is broken on your head unit." },
	aud:   { row: "div_aud", title: "CarPlay audio after calls", opts: ["Standard", "Re-sync after calls"],
		notes: ["Default.", "After a call the box takes the car audio back, for cars where music stays silent after a call."],
		help: "CarPlay only. Re-sync takes the car audio back after a phone call if music stays silent." },
	gps:   { row: "div_gps", title: "CarPlay GPS source", opts: ["Car GPS", "Phone GPS only"],
		notes: ["CarPlay may use the car's GPS signal.", "CarPlay uses only the iPhone's own GPS (based on the firmware code, not verified in a car)."],
		help: "CarPlay only (Android Auto always uses the car GPS when the car has one). Choose phone GPS if the position in maps jumps." }
};
var LL_WIFI = [
	{ label: "36 \u00b7 5 GHz \u00b7 recommended (Europe)", value: 36 },
	{ label: "6 \u00b7 2.4 GHz \u00b7 older phones, longer range", value: 6 },
	{ label: "149 \u00b7 5 GHz \u00b7 USA / Asia", value: 149 },
	{ label: "161 \u00b7 5 GHz \u00b7 USA / Asia", value: 161 }
];

function llHelp(row, title, help) {
	var r = document.getElementById(row);
	if (!r) return;
	var bd = r.querySelector(".weui-cell__bd");
	if (!bd) return;
	var p = bd.querySelector("p");
	if (p) { p.removeAttribute("id"); p.textContent = T(title); }
	if (!bd.querySelector(".ll-help")) {
		var h = document.createElement("div");
		h.className = "ll-help";
		h.textContent = T(help);
		bd.appendChild(h);
	}
}

function llAsk(title, text, yes, label) {
	if (typeof weui != "undefined" && weui.confirm) {
		weui.confirm(text, { title: title, buttons: [
			{ label: T("Cancel"), type: "default", onClick: function () {} },
			{ label: T(label || "Apply"), type: "primary", onClick: yes }] });
	} else { yes(); }
}

/* Option list: one tap or click picks an option (the vendor's picker is a scroll wheel that ignores taps).
   items: [{label, value}]; the option whose label matches the value shown in the row (#key) gets a check mark. */
function llMenu(key, items, onPick) {
	var e = document.getElementById(key), cur = e ? e.textContent.trim() : "";
	weui.actionSheet(items.map(function (it) {
		var on = cur && (it.label == cur || it.label.indexOf(cur + " ") == 0);
		return { label: (on ? "\u2713 " : "") + it.label, onClick: function () { onPick(it.value); } };
	}), [{ label: T("Cancel"), onClick: function () {} }]);
}

/* opts: labels; vals (optional): values sent to the box; notes (optional): what each option does */
function llPick(key, opts, vals, notes, title, restart, before) {
	llMenu(key, opts.map(function (l, i) { return { label: T(l), value: i }; }), function (i) {
		var v = vals ? vals[i] : i;
		var text = (notes && notes[i] ? T(notes[i]) + " " : "") + (restart === false ? "" : T("RESTART"));
		llAsk(T(title || "Change setting") + ": " + T(opts[i]), text, function () {
			llSet(key, restart === false ? T(opts[i]) : T("{0} · restarting…", [T(opts[i])]));
			/* before(v): optional promise run first; if it fails the setting is NOT sent */
			var pre = before ? before(v) : null;
			Promise.resolve(pre).then(function () {
				return fetch("/cgi-bin/index.cgi?id=set&" + key + "=" + v);
			}, function (e) {
				var m = T("failed ({0})", [e && e.message ? e.message : e]);
				llSet(key, m);
				if (typeof weui != "undefined" && weui.alert) weui.alert(m); else alert(m);
				return Promise.reject(null);
			}).then(function (r) { return r.json(); }).then(function (j) {
				llSet(key, j.code == 0 ? T(opts[i]) : T("failed ({0})", [j.code]));
			}).catch(function (e) { if (e !== null) llSet(key, T(opts[i])); });
		});
	});
}

function llSettings(j) {
	Object.keys(LL_SET).forEach(function (key) {
		var c = LL_SET[key], r = document.getElementById(c.row);
		if (!r || r.style.display == "none" || (r.parentElement && r.parentElement.className == "hide")) return;
		llHelp(c.row, c.title, c.help);
		var v = parseInt(j[key], 10);
		llSet(key, T(c.opts[v >= 0 && v < c.opts.length ? v : 0]));
		r.removeAttribute("onclick");
		r.setAttribute("href", "javascript:;");
		r.onclick = function (e) { e.preventDefault(); llPick(key, c.opts, null, c.notes, c.title); };
	});
	llHelp("div_wif", "Wi-Fi channel", "Channel of the box's own Wi-Fi. Change it only if the phone connection drops; 5 GHz is faster, 2.4 GHz reaches further.");
	var w = document.getElementById("div_wif");
	if (w) {
		w.setAttribute("href", "javascript:;");
		w.onclick = function (e) {
			e.preventDefault();
			llMenu("wifi", LL_WIFI.map(function (o) { return { label: T(o.label), value: o.value }; }), function (ch) {
				llAsk(T("Wi-Fi channel {0}", [ch]), T("WIFI_CONFIRM", [ch]), function () {
					llSet("wifi", T("{0} · restarting Wi-Fi…", [ch]));
					fetch("/cgi-bin/index.cgi?id=set&wifi=" + ch).then(function (r) { return r.json(); })
						.then(function (k) { llSet("wifi", k.code == 0 ? String(ch) : T("failed ({0})", [k.code])); })
						.catch(function () { llSet("wifi", String(ch)); });
				});
			});
		};
	}
	llClean();
	llSplash();
	llCplog();
	llBtWait();
	/* Vendor reset (index.cgi): rst=1 forgets pairings and the start mode, rst=2 wipes /mnt/UDISK (also the
	   settings). The vendor picker offered only rst=1 and read its label from txt19, which llHelp removes. */
	llHelp("div_rst", "Restore factory settings", "Forget the paired phones only, or reset everything including the settings above. LeanLink stays installed.");
	var rs = document.getElementById("div_rst");
	if (rs) {
		rs.setAttribute("href", "javascript:;");
		rs.onclick = function (e) {
			e.preventDefault();
			llPick("rst", ["Forget phones", "Everything"], [1, 2], [
				"Forgets paired phones and the Android Auto / CarPlay start mode; the settings on this page stay. The box restarts; pair your phone again afterwards.",
				"Also resets the settings on this page to their defaults and removes the custom start screen picture. LeanLink stays installed. The box restarts; pair your phone again afterwards."],
				"Restore factory settings", false,
				/* Both delete the copy of videoInfo (it holds the last phone's Bluetooth address); Everything also removes
				   the custom start screen picture (before the vendor wipe) */
				function (v) { return v == 2 ? llCgiRetry("img=reset").then(function () { return llCgiRetry("clean=0"); }).then(function () { return llCgiRetry("cplog=0"); }).then(function () { return llCgiRetry("btwait=0"); }).then(function () { return llCgiRetry("vinfo=reset"); }) : llCgiRetry("vinfo=reset").catch(function () { return null; }); });
		};
	}

	var ph = { txt_brand: "E.g. Volkswagen", txt_model: "E.g. Tiguan", txt_year: "E.g. 2018" };
	Object.keys(ph).forEach(function (id) { var e = document.getElementById(id); if (e) e.placeholder = T(ph[id]); });
}

/* Restart-needed bar below the hero: ll.cgi reports "restart":1 after any change of ours (flag in tmpfs, gone after a reboot).
   j = any ll.cgi status answer; "Restart now" uses the vendor restart (id=set&conn=aoa, the same call flash.sh makes). */
function llRestartBar(j) {
	var b = document.getElementById("ll_restart");
	if (!j || j.restart == null) return;
	if (j.restart != 1) { if (b && !b.getAttribute("data-busy") && b.parentNode) b.parentNode.removeChild(b); return; }
	if (b) return;
	var hero = document.querySelector(".ll-hero");
	if (!hero || !hero.parentNode) return;
	b = document.createElement("div");
	b.id = "ll_restart";
	b.style.cssText = "display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin:12px 16px 0;padding:12px 14px;border-radius:10px;background:#fffbeb;border:1px solid #f59e0b;color:#78350f;font-size:.9rem;line-height:1.4;font-weight:600";
	var t = document.createElement("span");
	t.textContent = T("RESTART_BANNER");
	var a = document.createElement("a");
	a.href = "javascript:;"; a.className = "weui-btn weui-btn_mini weui-btn_primary";
	a.style.cssText = "margin:0";
	a.textContent = T("Restart now");
	a.onclick = function (e) {
		e.preventDefault();
		llAsk(T("Restart now"), T("RESTART_CONFIRM"), function () {
			b.setAttribute("data-busy", "1");
			t.textContent = T("RESTARTING");
			if (a.parentNode) a.parentNode.removeChild(a);
			fetch("/cgi-bin/index.cgi?id=set&conn=aoa").catch(function () {});
		}, "Restart now");
	};
	b.appendChild(t); b.appendChild(a);
	hero.parentNode.insertBefore(b, hero.nextSibling);
}

/* Clean start screen: flag file on the box, read and set through /cgi-bin/ll.cgi (not the vendor index.cgi).
   Takes effect at the next start of the box; no restart is triggered here. */
function llClean() {
	llHelp("div_clean", "Clean start screen", "Hides the adapter's Bluetooth name, version and icons on the car screen while it waits for the phone. Useful with a custom background. Pair your phone first: the name is no longer shown.");
	var r = document.getElementById("div_clean");
	if (!r) return;
	var show = function (on) { llSet("ll_clean", T(on ? "On" : "Off")); };
	fetch("/cgi-bin/ll.cgi", { cache: "no-store" }).then(function (x) { return x.json(); })
		.then(function (j) { show(j.clean == 1); llRestartBar(j); }).catch(function () { llSet("ll_clean", "?"); });
	r.setAttribute("href", "javascript:;");
	r.onclick = function (e) {
		e.preventDefault();
		llMenu("ll_clean", [{ label: T("On"), value: 1 }, { label: T("Off"), value: 0 }], function (v) {
			llAsk(T("Clean start screen") + ": " + T(v ? "On" : "Off"), T(v ? "CLEAN_ON" : "CLEAN_OFF"), function () {
				llCgiRetry("clean=" + v)
					.then(function (j) { llSet("ll_clean", T(j.clean == 1 ? "On" : "Off") + " \u00b7 " + T("after restart")); llRestartBar(j); })
					.catch(function () { llSet("ll_clean", T("failed ({0})", ["?"])); });
			});
		});
	};
}

/* Start screen image: the browser draws the picked picture on canvases of the three car screen sizes, saves them as
   JPEG (canvas.toBlob) and uploads them through /cgi-bin/ll.cgi?img=<WxH>. The adapter decodes the JPEG into RAM at every
   start (the vendor converter has no JPEG decoder). The same picture serves Android Auto and CarPlay. Takes effect at the
   next start. */
var LL_SPLASH_SIZES = [[1024, 480], [800, 480], [768, 884]];
var LL_SPLASH_MAX = 300000;     /* same limit as in ll.cgi */
var LL_SPLASH_BUDGET = 280000;  /* per file, below that limit */
var LL_SPLASH_QUALITY = [0.9, 0.85, 0.8, 0.7, 0.6, 0.5];
/* Per-file size budget in bytes: three files share the free space minus a 64 kB reserve, at most 280000 each */
function llBudget(freeKb) { return Math.max(0, Math.min(LL_SPLASH_BUDGET, Math.floor(((freeKb - 64) * 1024) / 3))); }
/* Highest JPEG quality (0.9 down to 0.5) whose file fits the budget. Promise of { blob, q, fit }
   (the 0.5 attempt with fit=false if nothing fits) */
function llEncodeJpeg(canvas, budget) {
	var i = 0;
	function next() {
		return new Promise(function (ok, bad) {
			canvas.toBlob(function (b) { if (b && b.type == "image/jpeg") ok(b); else bad(new Error("This browser cannot convert images; use a current Chrome, Safari or Firefox.")); }, "image/jpeg", LL_SPLASH_QUALITY[i]);
		}).then(function (b) {
			if (b.size > budget && i < LL_SPLASH_QUALITY.length - 1) { i++; return next(); }
			return { blob: b, q: LL_SPLASH_QUALITY[i], fit: b.size <= budget };
		});
	}
	return next();
}

function llLoadImage(file) {
	return new Promise(function (ok, bad) {
		var u = URL.createObjectURL(file), im = new Image();
		im.onload = function () { URL.revokeObjectURL(u); if (im.naturalWidth > 0 && im.naturalHeight > 0) ok(im); else bad(new Error("empty")); };
		im.onerror = function () { URL.revokeObjectURL(u); bad(new Error("decode")); };
		im.src = u;
	});
}
/* Average colour of the picture's outer 1-pixel border (from a copy of at most 64 px; transparency counts as black) */
function llBorderColor(im) {
	var k = Math.min(1, 64 / Math.max(im.naturalWidth, im.naturalHeight));
	var w = Math.max(2, Math.round(im.naturalWidth * k)), h = Math.max(2, Math.round(im.naturalHeight * k));
	var c = document.createElement("canvas"); c.width = w; c.height = h;
	var x = c.getContext("2d", { willReadFrequently: true });
	x.fillStyle = "#000"; x.fillRect(0, 0, w, h);
	x.imageSmoothingQuality = "high";
	x.drawImage(im, 0, 0, w, h);
	var d = x.getImageData(0, 0, w, h).data, r = 0, g = 0, b = 0, n = 0;
	for (var yy = 0; yy < h; yy++) for (var xx = 0; xx < w; xx++) {
		if (yy != 0 && yy != h - 1 && xx != 0 && xx != w - 1) continue;
		var i = (yy * w + xx) * 4;
		r += d[i]; g += d[i + 1]; b += d[i + 2]; n++;
	}
	return [Math.round(r / n), Math.round(g / n), Math.round(b / n)];
}
/* fill = false ("contain"): the whole picture visible and centred, the rest filled with the border colour.
   fill = true ("cover"): the picture covers the whole screen size and its overhanging edges are cropped. */
function llFitCanvas(im, w, h, col, fill) {
	var c = document.createElement("canvas"); c.width = w; c.height = h;
	var x = c.getContext("2d", { willReadFrequently: true });
	x.fillStyle = "rgb(" + col.join(",") + ")"; x.fillRect(0, 0, w, h);
	var s = (fill ? Math.max : Math.min)(w / im.naturalWidth, h / im.naturalHeight);
	var dw = Math.max(1, Math.round(im.naturalWidth * s)), dh = Math.max(1, Math.round(im.naturalHeight * s));
	x.imageSmoothingEnabled = true;
	x.imageSmoothingQuality = "high";
	x.drawImage(im, Math.round((w - dw) / 2), Math.round((h - dh) / 2), dw, dh);
	return c;
}

/* Calibration chart for one picture size (issue #3): shows on the car which of the three files the car uses (the
   large size label), where it crops (coloured edges with their names), whether it stretches (the circle must stay
   round) and where the window centre is (pixel ruler every 100 px, crosshair in the picture centre). */
function llChartCanvas(w, h) {
	var c = document.createElement("canvas"); c.width = w; c.height = h;
	var x = c.getContext("2d");
	var lab = function (t, px, py, size, col, al, bl) {
		x.font = "600 " + size + "px sans-serif"; x.fillStyle = col;
		x.textAlign = al || "center"; x.textBaseline = bl || "middle"; x.fillText(t, px, py);
	};
	x.fillStyle = "#101418"; x.fillRect(0, 0, w, h);
	x.lineWidth = 1;
	for (var gx = 20; gx < w; gx += 20) {
		x.strokeStyle = gx % 100 ? "#262c34" : "#5a6470";
		x.beginPath(); x.moveTo(gx + 0.5, 0); x.lineTo(gx + 0.5, h); x.stroke();
	}
	for (var gy = 20; gy < h; gy += 20) {
		x.strokeStyle = gy % 100 ? "#262c34" : "#5a6470";
		x.beginPath(); x.moveTo(0, gy + 0.5); x.lineTo(w, gy + 0.5); x.stroke();
	}
	for (gx = 100; gx < w - 40; gx += 100) lab(String(gx), gx + 3, 12, 13, "#aab4c0", "left", "top");
	for (gy = 100; gy < h - 30; gy += 100) lab(String(gy), 12, gy + 3, 13, "#aab4c0", "left", "top");
	var e = 8;
	x.fillStyle = "#e5484d"; x.fillRect(0, 0, w, e);
	x.fillStyle = "#30a46c"; x.fillRect(w - e, 0, e, h);
	x.fillStyle = "#3e83f8"; x.fillRect(0, h - e, w, e);
	x.fillStyle = "#f5c518"; x.fillRect(0, 0, e, h);
	lab("TOP", w / 2, e + 28, 16, "#e5484d");
	lab("BOTTOM", w / 2, h - e - 14, 16, "#3e83f8");
	lab("RIGHT", w - e - 6, h / 2 + 40, 16, "#30a46c", "right");
	lab("LEFT", e + 6, h / 2 + 40, 16, "#f5c518", "left");
	var r = Math.round(Math.min(w, h) * 0.4);
	x.strokeStyle = "#ffffff"; x.lineWidth = 3;
	x.beginPath(); x.arc(w / 2, h / 2, r, 0, 2 * Math.PI); x.stroke();
	x.strokeStyle = "#ff8a00"; x.lineWidth = 2;
	x.beginPath(); x.moveTo(w / 2 - 30, h / 2); x.lineTo(w / 2 + 30, h / 2);
	x.moveTo(w / 2, h / 2 - 30); x.lineTo(w / 2, h / 2 + 30); x.stroke();
	lab(w + "x" + h, w / 2, h / 2 - r / 2, Math.round(r / 3), "#ffffff");
	lab("centre " + Math.round(w / 2) + ", " + Math.round(h / 2), w / 2, h / 2 + 50, 15, "#ff8a00");
	return c;
}

/* ll.cgi mutating request with retries: the CGI answers {"ok":0,"err":"busy"} while another request holds its lock.
   Resolves with the JSON answer, rejects (Error with the CGI's message) if it still fails after 3 tries. */
function llCgiRetry(query) {
	var n = 0;
	function go() {
		n++;
		return fetch("/cgi-bin/ll.cgi?" + query, { cache: "no-store" }).then(function (x) {
			if (!x.ok) throw new Error("HTTP " + x.status);
			return x.json();
		}).then(function (j) {
			if (j && j.ok === 0) throw new Error(j.err || "?");
			return j;
		}).catch(function (e) {
			if (n >= 3) throw e;
			return new Promise(function (r) { setTimeout(r, 1500); }).then(go);
		});
	}
	return go();
}

/* CarPlay diagnostics (issue #3): flag file read by the start script, which then logs the display size the car sends. */
function llCplog() {
	llHelp("div_cplog", "CarPlay diagnostics", "For testers: writes the screen size the car sends in CarPlay to the system log, so that it is part of the problem report. Leave it off in normal use.");
	var r = document.getElementById("div_cplog");
	if (!r) return;
	fetch("/cgi-bin/ll.cgi", { cache: "no-store" }).then(function (x) { return x.json(); })
		.then(function (j) { llSet("ll_cplog", T(j.cplog == 1 ? "On" : "Off")); }).catch(function () { llSet("ll_cplog", "?"); });
	r.setAttribute("href", "javascript:;");
	r.onclick = function (e) {
		e.preventDefault();
		llMenu("ll_cplog", [{ label: T("On"), value: 1 }, { label: T("Off"), value: 0 }], function (v) {
			llAsk(T("CarPlay diagnostics") + ": " + T(v ? "On" : "Off"), T(v ? "CPLOG_ON" : "CPLOG_OFF"), function () {
				llCgiRetry("cplog=" + v)
					.then(function (j) { llSet("ll_cplog", T(j.cplog == 1 ? "On" : "Off") + " \u00b7 " + T("after restart")); llRestartBar(j); })
					.catch(function () { llSet("ll_cplog", T("failed ({0})", ["?"])); });
			});
		});
	};
}

/* When the phone connects in Android Auto mode: flag file read by the start script (Bluetooth at power-on or after the car's request). */
function llBtWait() {
	llHelp("div_btwait", "Phone connection", "Android Auto only. Fast start: the phone connects as soon as the adapter has power. Wait for the car: the phone connects only after the car starts Android Auto, about 30 s later.");
	var r = document.getElementById("div_btwait");
	if (!r) return;
	var name = function (v) { return T(v == 1 ? "Wait for the car" : "Fast start"); };
	fetch("/cgi-bin/ll.cgi", { cache: "no-store" }).then(function (x) { return x.json(); })
		.then(function (j) { llSet("ll_btwait", name(j.btwait)); }).catch(function () { llSet("ll_btwait", "?"); });
	r.setAttribute("href", "javascript:;");
	r.onclick = function (e) {
		e.preventDefault();
		llMenu("ll_btwait", [{ label: T("Fast start"), value: 0 }, { label: T("Wait for the car"), value: 1 }], function (v) {
			llAsk(T("Phone connection") + ": " + name(v), T(v ? "BTWAIT_ON" : "BTWAIT_OFF"), function () {
				llCgiRetry("btwait=" + v)
					.then(function (j) { llSet("ll_btwait", name(j.btwait) + " \u00b7 " + T("after restart")); llRestartBar(j); })
					.catch(function () { llSet("ll_btwait", T("failed ({0})", ["?"])); });
			});
		});
	};
}

var llFreeKb = null, llSplashKb = 0, llSplashHave = [];
function llSplashState() {
	return fetch("/cgi-bin/ll.cgi", { cache: "no-store" }).then(function (x) { return x.json(); }).then(function (j) {
		var on = j.splash && j.splash.length > 0;
		llSet("ll_splash", T(on ? "Custom" : "Default"));
		if (typeof j.free_kb == "number") llFreeKb = j.free_kb;
		llSplashKb = typeof j.splash_kb == "number" ? j.splash_kb : 0;
		llSplashHave = j.splash || [];
		return on;
	}).catch(function () { llSet("ll_splash", "?"); return false; });
}

function llSplash() {
	llHelp("div_splash", "Start screen image", "SPLASH_HELP");
	var r = document.getElementById("div_splash");
	if (!r) return;
	llSplashState();
	r.setAttribute("href", "javascript:;");
	r.onclick = function (e) { e.preventDefault(); llSplashDialog(); };
}

function llSplashDialog() {
	var ov = document.createElement("div");
	ov.style.cssText = "position:fixed;left:0;top:0;right:0;bottom:0;z-index:5000;background:rgba(0,0,0,.5);overflow:auto;padding:16px;box-sizing:border-box";
	var box = document.createElement("div");
	box.style.cssText = "background:#fff;border-radius:14px;max-width:440px;margin:0 auto;padding:16px;box-sizing:border-box;color:var(--ll-text)";
	ov.appendChild(box);
	var h = document.createElement("div");
	h.style.cssText = "font-weight:650;font-size:1.05rem;margin-bottom:6px";
	h.textContent = T("Start screen image");
	var note = document.createElement("div");
	note.className = "ll-note";
	note.textContent = T("SPLASH_HELP");
	var fr = document.createElement("div");
	fr.className = "ll-note";
	llSplashState().then(function () {
		if (llFreeKb !== null) fr.textContent = T("Free space on the adapter: {0} kB", [llFreeKb]);
	});
	var inp = document.createElement("input");
	inp.type = "file"; inp.accept = "image/*";
	inp.style.cssText = "width:100%;margin:6px 0";
	var prev = document.createElement("div");
	prev.style.cssText = "margin:6px 0;min-height:8px";
	var sta = document.createElement("p");
	sta.className = "ll-sta";
	sta.style.cssText = "margin:8px 0;word-break:break-word";
	var mk = function (label, cls, fn) {
		var b = document.createElement("a");
		b.href = "javascript:;"; b.className = "weui-btn " + cls; b.textContent = T(label);
		b.onclick = function (e) { e.preventDefault(); if (!busy) fn(); };
		return b;
	};
	var busy = false, canv = null, pic = null, picCol = null;
	var say = function (t, cls) { sta.innerHTML = ""; var s = document.createElement("span"); if (cls) s.className = cls; s.textContent = t; sta.appendChild(s); };
	var fail = function (m) { busy = false; say("✕ " + m, "ll-bad"); };
	var show = function (c) {
		prev.innerHTML = "";
		c.style.cssText = "width:100%;height:auto;border-radius:8px;border:1px solid var(--ll-line);display:block";
		prev.appendChild(c);
	};
	/* How the picture is placed: whole picture (bars where the shape differs) or fill the screen (cropped edges) */
	var fit = document.createElement("select");
	fit.style.cssText = "width:100%;margin:6px 0;padding:8px;font-size:.95rem;border:1px solid var(--ll-line);border-radius:8px;background:#fff;color:inherit";
	["Show the whole picture", "Fill the screen (crops the edges)"].forEach(function (t, i) {
		var o = document.createElement("option"); o.value = String(i); o.textContent = T(t); fit.appendChild(o);
	});
	/* The preview is the 800x480 file: a 1024x480 one would hide the bars of a wide picture. */
	var draw = function () {
		if (!pic) return;
		canv = LL_SPLASH_SIZES.map(function (s) { return llFitCanvas(pic, s[0], s[1], picCol, fit.value == "1"); });
		show(canv[1]);
	};
	fit.onchange = function () { if (!busy && pic) { say(""); draw(); } };
	inp.onchange = function () {
		canv = null; pic = null; prev.innerHTML = ""; say("");
		var f = inp.files && inp.files[0];
		if (!f) return;
		llLoadImage(f).then(function (im) {
			if (inp.files[0] !== f) return;
			picCol = llBorderColor(im); pic = im;
			draw();
		}).catch(function () { fail(T("This file cannot be read as a picture.")); });
	};
	/* The chart goes through the same upload as a picture (and switches the clean start screen on like a picture
	   does), so the car shows it exactly where it would show the user's own picture. */
	var ch = mk("Calibration chart", "weui-btn_default", function () {
		inp.value = ""; pic = null;
		canv = LL_SPLASH_SIZES.map(function (s) { return llChartCanvas(s[0], s[1]); });
		show(canv[0]);
		say(T("CHART_NOTE"));
	});
	var up = mk("Upload", "weui-btn_primary", function () {
		if (!canv) { say(T("Choose a picture first."), "ll-bad"); return; }
		busy = true;
		var sizes = [], blobs = [], free = 0;
		say(T("Please wait …"));
		/* The old pictures stay until all three new ones are encoded and known to fit: the space they occupy
		   counts as free (each upload replaces its own file), and a failure leaves the previous pictures. */
		fetch("/cgi-bin/ll.cgi", { cache: "no-store" }).then(function (x) { return x.json(); }).then(function (j) {
			free = (j.free_kb | 0) + (typeof j.splash_kb == "number" ? j.splash_kb : 0);
			var budget = llBudget(free), chain = Promise.resolve();
			LL_SPLASH_SIZES.forEach(function (s, i) {
				var name = s[0] + "x" + s[1];
				chain = chain.then(function () {
					say(T("Converting {0} ({1}/{2}) …", [name, i + 1, LL_SPLASH_SIZES.length]));
					return llEncodeJpeg(canv[i], budget);
				}).then(function (r) {
					sizes.push(name + " " + Math.round(r.blob.size / 1000) + " kB (" + T("quality {0} %", [Math.round(r.q * 100)]) + ")");
					if (!r.fit) throw new Error(T("The picture is too detailed for the free space on the adapter ({0} kB). Use a simpler or darker picture.", [free]));
					blobs.push(r.blob);
				});
			});
			return chain;
		}).then(function () {
			var chain = Promise.resolve();
			LL_SPLASH_SIZES.forEach(function (s, i) {
				var name = s[0] + "x" + s[1];
				chain = chain.then(function () {
					say(T("Uploading {0} ({1}/{2}) …", [name, i + 1, LL_SPLASH_SIZES.length]));
					return fetch("/cgi-bin/ll.cgi?img=" + name, { method: "POST", headers: { "Content-Type": "image/jpeg" }, body: blobs[i] });
				}).then(function (x) { return x.json(); }).then(function (j) {
					if (j.ok != 1) throw new Error(j.err || "?");
				});
			});
			return chain;
		// A custom picture comes with the clean start screen: the Bluetooth name, version and icons would cover it.
		}).then(function () { return llCgiRetry("clean=1"); })
		.then(function (j) {
			busy = false;
			if (j.clean == 1) llSet("ll_clean", T("On") + " · " + T("after restart"));
			llRestartBar(j);
			say("✓ " + T("Active after the adapter restarts") + " · " + sizes.join(", ") + (typeof j.free_kb == "number" ? " · " + T("Free space on the adapter: {0} kB", [j.free_kb]) : ""), "ll-ok");
			llSet("ll_splash", T("Custom") + " · " + T("after restart"));
		}).catch(function (e) { fail(T("Upload failed: {0}", [e && e.message ? e.message : e])); });
	});
	var rs = mk("Restore default", "weui-btn_default", function () {
		busy = true; say(T("Please wait …"));
		// Back to the stock picture: show the Bluetooth name again (it is the pairing hint on the stock screen).
		llCgiRetry("img=reset").then(function () { return llCgiRetry("clean=0"); }).then(function (j) {
			busy = false; say("✓ " + T("Default restored. Active after the adapter restarts"), "ll-ok");
			if (j.clean == 0) llSet("ll_clean", T("Off") + " · " + T("after restart"));
			llRestartBar(j);
			llSet("ll_splash", T("Default") + " · " + T("after restart"));
		}).catch(function (e) { fail(T("Upload failed: {0}", [e && e.message ? e.message : e])); });
	});
	var cl = mk("Close", "weui-btn_default", function () { document.body.removeChild(ov); });
	[h, note, fr, inp, fit, prev, sta, up, ch, rs, cl].forEach(function (n) { box.appendChild(n); });
	document.body.appendChild(ov);
}

/* No online check: a phone on the box Wi-Fi has no internet, so the page only links to the newest release. */
function llOnline() {
	llSet("ll_online", LL_LATEST.indexOf("http") == 0 ? T("LATEST", [LL_LATEST, llDevProject]) : "");
}

function llCheck(f) {
	llFile = null; llBtn(false); llProg(0);
	if (!f) return;
	llSet("ll_info", T("Checking {0} …", [f.name]));
	f.arrayBuffer().then(function (buf) { llCheckBuffer(buf, f.name); })
		.catch(function (e) { llSet("ll_info", '<span class="ll-bad">✕ ' + T("cannot read file: {0}", [e]) + "</span>"); });
}

function llCheckBuffer(buf, label) {
	llFile = null; llBtn(false); llProg(0);
	{
		var r = llVerify(new Uint8Array(buf));
		if (!r.ok) { llSet("ll_info", '<span class="ll-bad">✕ ' + r.error + "</span>"); return; }
		if (r.project != llDevProject) {
			llSet("ll_info", '<span class="ll-bad">✕ ' + T("image is for {0}, this box is {1}. Images are not interchangeable.", [r.project, llDevProject]) + "</span>");
			return;
		}
		llFile = buf;
		llSet("ll_info", '<span class="ll-ok">✓ ' + T("{0}: valid image for {1}, checksum OK, {2} MB",
			[label, r.project, (r.size / 1048576).toFixed(1)]) + "</span>");
		llBtn(true);
	}
}

function llPoll(t0) {
	fetch("/cgi-bin/index.cgi?id=host", { cache: "no-store" }).then(function (r) { return r.json(); }).then(function (j) {
		var el = (Date.now() - t0) / 1000;
		if (j.update == 3) {
			llProg(95); llSet("ll_sta", T("Written. Rebooting into the new firmware …"));
			fetch("/cgi-bin/index.cgi?id=set&conn=aoa").catch(function () {});
			setTimeout(function () { llProg(100); llSet("ll_sta", T("Done. The box restarts; rejoin its Wi-Fi in about 30 s.")); }, 3000);
			return;
		}
		if (j.update > 3) { llSet("ll_sta", '<span class="ll-bad">' + T("Update failed (state {0})", [j.update]) + "</span>"); llBtn(true); return; }
		llProg(30 + Math.min(60, el * 60 / 90));
		llSet("ll_sta", T("Writing to flash, do not unplug … {0} s", [0 | el]));
		setTimeout(function () { llPoll(t0); }, 2000);
	}).catch(function () { setTimeout(function () { llPoll(t0); }, 2000); });
}

function llFlash() {
	if (!llFile) return;
	llBtn(false);
	var xhr = new XMLHttpRequest(), fd = new FormData();
	fd.append("file", new Blob([llFile], { type: "application/octet-stream" }), "blob");
	xhr.upload.onprogress = function (e) { if (e.total) llProg(e.loaded * 30 / e.total); };
	xhr.onreadystatechange = function () {
		if (xhr.readyState != 4) return;
		if (xhr.status == 200 && /"code":\s*0/.test(xhr.responseText)) {
			llSet("ll_sta", T("Uploaded. Writing to flash …")); llPoll(Date.now());
		} else {
			llSet("ll_sta", '<span class="ll-bad">' + T("Upload rejected: {0}", [xhr.responseText || xhr.status]) + "</span>"); llBtn(true);
		}
	};
	llSet("ll_sta", T("Uploading …"));
	xhr.open("POST", "/cgi-bin/index.cgi?id=upload");
	xhr.send(fd);
}

/* Problem report: stays on this device / goes to the LeanLink issue tracker, never to the vendor cloud. */
function llRedact(t) {
	// btapp's serial messages carry phone names, addresses, songs and numbers: keep only the command codes. In these
	// lines the log has the characters \r\n, not a line break, so \b does not match before the next command.
	return t.replace(/(serial tx \w+ [^\n"]*")([^\n]*)/g, function (m, head, data) {
			return head + data.replace(/"[^"]*$/, "").split("\\r\\n").map(function (c) { return /^([A-Z]{2}\d{0,2})?$/.test(c) ? c : c.slice(0, 2) + "<redacted>"; }).join("\\r\\n") + '"';
		})
		.replace(/(SERIAL CMD\[\w*\]: )((?:AT)?#?[A-Z]{2})([^\n]*)/g, function (m, head, cmd, arg) { return head + cmd + (/^\d{0,2}\s*$/.test(arg) ? arg : "<redacted>"); })
		.replace(/(\+(?:CLIP|CLCC|CCWA|CNUM|COPS|CPBR|BINP)[:=]|\bATD)[^\\\n]*/g, "$1<redacted>")  /* phone numbers, operator */
		.replace(/(, number )[^\n]*/g, "$1<redacted>")
		/* memory dumps: an address split over two lines is still an address */
		.replace(/( \+[0-9a-f]{4}: |aic: TX\[\d+\] )[^\n]*/g, "$1<redacted>")
		.replace(/(\[rcpp\] *: Info: )[^\n]*\|(?=\s*(?:\n|$))/g, "$1<redacted>")
		.replace(/(GOC IND MI emit scope=\w+ |AVRCP GET_ELEMENT attr [^\n]*?value=)[^\n]*/g, "$1<redacted>")  /* songs */
		.replace(/((?:device|local) name: |pairing name stored [^\n]*?-> )[^\n]*/g, "$1<redacted>")
		.replace(/\b([0-9a-f]{2}[:-]){5}[0-9a-f]{2}\b/gi, function (m) { return m.slice(0, 9) + "xx:xx:xx"; })
		.replace(/(interface add:(?:[0-9a-f]{2} ){3})[0-9a-f]{2} [0-9a-f]{2} [0-9a-f]{2}/gi, "$1xx xx xx")       /* kernel: Wi-Fi address with spaces */
		.replace(/\b((?:[0-9a-f]{2},){3})[0-9a-f]{2},[0-9a-f]{2},[0-9a-f]{2}\b/gi, "$1xx,xx,xx")                    /* kernel: phone address with commas */
		.replace(/(unique_id=)[0-9a-f]+/gi, "$1<redacted>")
		.replace(/("sn":\s*")([0-9a-f]{8})[0-9a-f]+/gi, "$1$2xxxxxxxxxxxxxxxxxxxxxxxx")
		.replace(/(\\[rn]|\b)(MX\d|MZ\d|SS|SV|JH|DB|mac=)([0-9A-F]{6})[0-9A-F]{6}/gi, "$1$2$3XXXXXX")   /* MACs without separators */
		.replace(/(Device-?ID\W{1,6})(?:0x)?[0-9a-f]{10,}/gi, "$1<redacted>")               /* also a MAC as a decimal number */
		.replace(/([0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{6})[0-9a-f]{6}/gi, "$1XXXXXX")
		.replace(/\b([0-9A-F]{6})[0-9A-F]{6}\b/gi, "$1XXXXXX")
		.replace(/\b([0-9a-f]{8})[0-9a-f]{24,}\b/gi, "$1xxxxxxxxxxxxxxxxxxxxxxxx")       /* chip and CarPlay serial */
		.replace(/(adapter_event\(\) )[^(\n]*/g, "$1<redacted> ")
		.replace(/(xx:xx:xx\)?[ \t]*)\([^\n]*\)/gi, "$1(<redacted>)")
		.replace(/(name=)[^\n]*?(?=,\s*\w+=|\n|$)/g, "$1<redacted>")                                       /* paired phone names */
		.replace(/((?:\\[rn]|\b)MX\d[0-9A-FX]{0,12})[^\n"\\]*/g, "$1<redacted>")
		.replace(/((?:\\[rn]|\b)SA)[^\n"\\]*/g, "$1<redacted>");
}

function llDecodeLog(buf) {
	var k = [108, 105, 97, 111, 121, 117, 97, 110, 46, 116, 101, 99, 104, 0]; /* "liaoyuan.tech\0" */
	var d = new Uint8Array(buf.byteLength), s = new Uint8Array(buf);
	for (var o = 0; o < s.length; o += 1024)
		for (var i = 0; i < 1024 && o + i < s.length; i++) d[o + i] = s[o + i] ^ k[i % 14];
	if (d.length >= 823) {
		var n = d[819] | (d[820] << 8) | (d[821] << 16) | (d[822] << 24);
		if (n == d.length - 4) { var t = new Uint8Array(d.length - 4); t.set(d.subarray(0, 819)); t.set(d.subarray(823), 819); d = t; }
	}
	if (typeof DecompressionStream == "undefined") return Promise.resolve(null);
	return new Response(new Blob([d]).stream().pipeThrough(new DecompressionStream("gzip"))).text().catch(function () { return null; });
}

function llVal(id) { var e = document.getElementById(id); return e ? e.value.trim() : ""; }

function llReport() {
	var car = [llVal("txt_brand"), llVal("txt_model"), llVal("txt_year")].filter(Boolean).join(" ");
	var desc = llVal("txt_desc");
	// local time of the phone / PC, as the user sees it (toISOString would be UTC)
	var d = new Date(), z = function (n) { return (n < 10 ? "0" : "") + n; };
	var stamp = d.getFullYear() + "-" + z(d.getMonth() + 1) + "-" + z(d.getDate()) + "T" +
		z(d.getHours()) + "-" + z(d.getMinutes()) + "-" + z(d.getSeconds());
	llSet("txt9_ll", T("Collecting logs …"));
	Promise.all([
		fetch("/cgi-bin/index.cgi?id=host", { cache: "no-store" }).then(function (r) { return r.text(); }).catch(function () { return "(status unavailable)"; }),
		fetch("/cgi-bin/index.cgi?id=logcat", { cache: "no-store" }).then(function (r) { return r.arrayBuffer(); }).then(llDecodeLog).catch(function () { return null; })
	]).then(function (res) {
		var host = res[0], log = res[1];
		var txt = "LeanLink problem report " + stamp + "\nFirmware: " + llAppver + " (" + llDevProject + ")\nCar / head unit: " +
			(car || "-") + "\n\nDescription:\n" + (desc || "-") + "\n\n=== Box status ===\n" + host + "\n\n=== System log ===\n" +
			(log || "(log could not be decoded in this browser; download /cgi-bin/index.cgi?id=logcat and decode with tools/decode_logcat.py)");
		txt = llRedact(txt);
		var a = document.createElement("a");
		a.href = URL.createObjectURL(new Blob([txt], { type: "text/plain" }));
		a.download = "leanlink-report-" + stamp + ".txt";
		document.body.appendChild(a); a.click(); a.remove();
		llSet("txt9_ll", T("Save report again"));
		var msg = '<span class="ll-ok">' + T("REPORT_SAVED", [stamp]) + "</span>";
		if (LL_ISSUES.indexOf("http") == 0) {
			var body = "**Firmware:** " + llAppver + " (" + llDevProject + ")\n**Car / head unit:** " + (car || "-") +
				"\n\n**What happens:**\n" + (desc || "") + "\n\n_Please attach the file leanlink-report-" + stamp + ".txt._";
			var url = LL_ISSUES + "?title=" + encodeURIComponent("Problem: " + (car || llDevProject)) + "&body=" + encodeURIComponent(body);
			msg += "<br>" + T("REPORT_NEXT", [url]);
		}
		llSet("ll_rep_sta", msg);
	});
}

if (typeof module !== "undefined") module.exports = { llVerify: llVerify, llMd5: llMd5, llDecodeLog: llDecodeLog, llRedact: llRedact };
