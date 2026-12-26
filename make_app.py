"""Turns the YOUR VPN text file into Swift Shield VPN inside an ics-openvpn checkout."""
import os, re, subprocess, sys, pathlib

NAME = "Swift Shield VPN"
APP_ID = "com.swiftshield.vpn"
COLOURS = {"FFD45C": "C9A7FF", "FFB21E": "A970FF", "E08A00": "7C3AED", "8A5200": "4C1D95"}

here = pathlib.Path(sys.argv[1]).resolve()
ics = pathlib.Path(sys.argv[2]).resolve()

src = None
for f in here.glob("*.txt"):
    t = f.read_text(encoding="utf-8-sig", errors="replace").replace("\r\n", "\n")
    if re.search(r"^===== FILE: ", t, re.M):
        src = t
if src is None:
    sys.exit("Source text file not found. Upload YOUR_VPN_Source_Code.txt to the repository.")

# repair symbols if the text file was saved with the wrong encoding
src = src.replace("\u00c2\u00b7", "\u00b7").replace("\u00e2\u20ac\u00a6", "\u2026")
src = re.sub('return "\u00f0\u0178[^"\n]*"', 'return "\U0001F310"', src)

body, sep, patch = src.partition("\n===== PATCH:")
if not sep:
    sys.exit("PATCH section is missing. The text file is incomplete.")
patch = patch.split("\n", 1)[1].rstrip("\n") + "\n"

parts = re.split(r"^===== FILE: (.+?) =====\n", body, flags=re.M)
for path, content in zip(parts[1::2], parts[2::2]):
    if path.startswith("main/"):
        out = ics / path
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(content.strip() + "\n", encoding="utf-8")

subprocess.run(["git", "apply", "--recount", "--ignore-whitespace", "-"],
               input=patch.encode(), cwd=ics, check=True)

base = ics / "main/src/yourvpn"
ui = base / "java/com/yourvpn/app/ui"

def edit(path, old, new, regex=False):
    text = path.read_text(encoding="utf-8")
    if regex:
        text, n = re.subn(old, lambda m: new, text, flags=re.M)
    else:
        n = text.count(old)
        text = text.replace(old, new)
    if not n:
        sys.exit(f"Could not change {path.name}: '{old}' not found")
    path.write_text(text, encoding="utf-8")

# package ID
edit(ics / "main/build.gradle.kts", 'applicationId = "com.yourvpn.app"', f'applicationId = "{APP_ID}"')

# app name everywhere
for f in list(base.rglob("*.kt")) + [base / "res/values/yv.xml"]:
    t = f.read_text(encoding="utf-8").replace("YOUR VPN", NAME)
    t = t.replace("0xFF1B1300", "0xFFFFFFFF").replace("0xFF2A1A00", "0xFFFFFFFF")
    f.write_text(t, encoding="utf-8")

# colours
for old, new in COLOURS.items():
    edit(ui / "Theme.kt", "0xFF" + old, "0xFF" + new)
    edit(base / "res/drawable/ic_yv_fg.xml", "#" + old, "#" + new)

# logo letter S
edit(ui / "Parts.kt", r"val y = Path\(\)\.apply \{.*\}$",
     "val y = Path().apply { moveTo(w * .66f, h * .34f); cubicTo(w * .58f, h * .25f, w * .34f, h * .28f, w * .35f, h * .41f); "
     "cubicTo(w * .36f, h * .53f, w * .66f, h * .48f, w * .65f, h * .62f); cubicTo(w * .64f, h * .75f, w * .42f, h * .77f, w * .33f, h * .67f) }",
     regex=True)
icon = base / "res/drawable/ic_yv_fg.xml"
edit(icon, "#2A1A00", "#FFFFFF")
edit(icon, r'M44,42[^"]*', "M63,43 C59,38 45,39 45,47 C46,54 64,51 63,59 C62,67 49,68 44,62", regex=True)

# icon for Android 7 (the PNG files are not in the text)
old_icon = base / "res/mipmap/ic_yv.xml"
old_icon.parent.mkdir(parents=True, exist_ok=True)
old_icon.write_text('''<?xml version="1.0" encoding="utf-8"?>
<layer-list xmlns:android="http://schemas.android.com/apk/res/android">
    <item android:drawable="@drawable/ic_yv_bg" />
    <item android:drawable="@drawable/ic_yv_fg" />
</layer-list>
''')

# remove the channel card and "Made by" badge
for f in (ui / "Home.kt", ui / "About.kt"):
    edit(f, r"^[ \t]*ChannelCard\(open\)\n", "", regex=True)
    edit(f, r"^[ \t]*MadeBy\(open\)\n", "", regex=True)
parts_kt = ui / "Parts.kt"
text = parts_kt.read_text(encoding="utf-8")
cut = text.find("// ---------------- SHAHG channel")
if cut < 0:
    sys.exit("Channel card section not found")
parts_kt.write_text(text[:cut], encoding="utf-8")

# source link and credit
about = ui / "About.kt"
repo = os.environ.get("GITHUB_REPOSITORY", "schwabe/ics-openvpn")
edit(about, "https://alphapost.io/blog", "https://github.com/" + repo)
edit(about, "Get it on the AlphaPost blog.", "Get it on GitHub.")
edit(about, 'Text("Version $version"',
     'Note("Based on YOUR VPN by SHAHG, OpenVPN for Android (GPL v2)")\n        Spacer(Modifier.height(8.dp))\n        Text("Version $version"')
print("Done:", NAME)
