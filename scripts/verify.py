"""Release assertions for the generated static site."""

import sys, json
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sourcehub.formats import *

d = Path("dist")


def obj(k):
    return json.loads((d / k).read_text(encoding="utf8"))


def ensure(good, msg):
    if not good:
        raise ValueError(msg)


z = obj("data/status.json")
for f in (
    "assets/hub.js",
    "assets/hub.css",
    "index.html",
    "data.js",
    "data/status.json",
    "video/status.json",
):
    ensure((d / f).is_file(), f)
for path, h in z["hashes"].items():
    ensure(sha((d / path).read_bytes()) == h, path + " 内容与报告不符")
    ET.parse(d / ("qr-" + path.replace("/", "-") + ".svg"))
for p in d.rglob("*.m3u"):
    raw = p.read_text(encoding="utf8")
    rows, bad = playlist(raw, "local")
    ensure(
        raw.startswith("#EXTM3U\n")
        and not bad
        and len(rows) == raw.count("#EXTINF:")
        and len(set(t["url"] for t in rows)) == len(rows),
        p,
    )
ensure((d / "live.m3u").read_text(encoding="utf8") == m3u(z["tv"]), "TV 主表不一致")
for k in GROUP:
    ensure(
        (d / ("tv/" + k + ".m3u")).read_text(encoding="utf8")
        == m3u([t for t in z["tv"] if t["kind"] == k]),
        k,
    )
for p in ["videos.json", "video/backup.json"]:
    urls = obj(p)["urls"]
    ensure(
        urls
        and all(t["name"] and public(t["url"]) for t in urls)
        and len({t["url"] for t in urls}) == len(urls),
        p,
    )
check_vod(obj("video/list-tested.json"))
for b in obj("bookSource.json"):
    check_book(b)
if (d / "gkd.json5").exists():
    check_gkd(obj("gkd.json5"))
ensure(
    not any(
        f.is_symlink() or f.suffix in (".py", ".yml", ".jar") for f in d.rglob("*")
    ),
    "范围错误",
)
print("通过发布检查", z["counts"])
