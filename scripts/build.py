"""Build static Pages data. No network unless --refresh is explicitly set."""

import argparse, json, os, sys, shutil, re, datetime, concurrent.futures, collections
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
from sourcehub.formats import *
from sourcehub.monitor import read, probe, decide
import qrcode, qrcode.image.svg


def get(p, default=None):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else default


def put(p, d):
    p = Path(p)
    p.parent.mkdir(exist_ok=True, parents=True)
    p.write_text(
        (
            d
            if isinstance(d, str)
            else json.dumps(d, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        ),
        encoding="utf-8",
    )


def require(test, msg):
    if not test:
        raise ValueError(msg)


def line_id(t):
    return (t["kind"], t["region"] if t["kind"] == "local" else "", t["name"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--base")
    ap.add_argument("--rollback", action="store_true")
    a = ap.parse_args()
    p = get("config/policy.json")
    base = (a.base or p["base"]).rstrip("/") + "/"
    require(base.startswith("https://") and public(base), "须提供 Pages HTTPS 根地址")
    out = Path("dist")
    tmp = Path(".build")
    state = Path(".state")
    if a.rollback:
        require((state / "previous/index.html").exists(), "还没有上一版")
        shutil.rmtree(out, ignore_errors=True)
        shutil.copytree(state / "previous", out)
        if (out / "gkd.json5").exists():
            g = get(out / "gkd.json5")
            g2 = get(state / "current/gkd.json5", {})
            if g2.get("id") == g["id"] and g2 != g:
                g["version"] = max(g2["version"], g["version"]) + 1
                put(out / "gkd.json5", g)
        r = get(out / "data/status.json")
        if (out / "gkd.json5").exists():
            r["hashes"]["gkd.json5"] = sha((out / "gkd.json5").read_bytes())
            put(out / "data/status.json", r)
            put(
                out / "data.js",
                "window.HUB="
                + json.dumps(r, ensure_ascii=False).replace("<", "\\u003c")
                + ";",
            )
        put(".runtime.json", get(state / "before.json", {}))
        print("回退已构建。停止定时更新并修复输入后再正常发布。")
        return
    now = (
        datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()
    )
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree("web", tmp)
    seed = get("seed/tv.json")
    prior = get(state / "runtime.json", {})
    db = prior.get("health", get("seed/health.json", {}))
    cache = prior.get("cache", {})
    warnings = []
    listed = {}
    books = {}
    gkd = None
    tv = []
    feeds = prior.get("feeds", seed)
    if a.refresh and p["syncFeeds"]:
        for label, url in p["tvFeeds"].items():
            try:
                data = read(url, 12, 6000000)
                digest = sha(data)
                if digest == prior.get("digests", {}).get(label):
                    continue
                rows, _ = playlist(decode(data), label, True)
                require(
                    len(rows) >= max(1, len(feeds.get(label, [])) * (1 - p["maxDrop"])),
                    "降幅过大",
                )
                feeds[label] = rows
                prior.setdefault("digests", {})[label] = digest
            except Exception:
                warnings.append(label + " 同步异常或大幅减少，沿用缓存")
    for group in feeds.values():
        tv.extend(group)

    def video(name, url, owner):
        require(
            public(url) and isinstance(name, str) and bool(name.strip()), "无效配置入口"
        )
        require(not re.search(r"(?i)\.(?:jar|py|js)($|[?#])", url), "不接收脚本入口")
        listed.setdefault(url, dict(name=name.strip()[:70], url=url, origin=owner))

    for i in get("seed/videos.json")["urls"]:
        video(i["name"], i["url"], "hebijunge / FongMi")

    def ingest(kind, raw, label, src=""):
        nonlocal gkd
        d = decode(raw).strip()
        if kind == "auto":
            if d.startswith(("[", "{")):
                obj = load(d)
                kind = (
                    "books"
                    if isinstance(obj, list) or "bookSourceUrl" in obj
                    else "video" if "urls" in obj or "sites" in obj else "gkd"
                )
            else:
                kind = "tv"
        if kind == "tv":
            if src and ("#EXT-X-TARGETDURATION" in d or "#EXT-X-STREAM-INF" in d):
                d = label + "," + src
            rows, bad = playlist(d, label)
            require(rows, "未识别到频道")
            tv.extend(rows)
            if bad:
                warnings.append(f"{label} 跳过 {bad} 条")
        elif kind == "video":
            x = load(d)
            if "urls" in x:
                require(isinstance(x["urls"], list) and x["urls"], "多仓为空")
                for i, r in enumerate(x["urls"]):
                    try:
                        video(r["name"], r["url"], label)
                    except Exception:
                        warnings.append(f"{label} 第 {i+1} 仓格式错误")
            else:
                check_vod(x)
                if src:
                    video(label, src, label)
                else:
                    path = "video/" + sha(label)[:14] + ".json"
                    put(tmp / path, x)
                    video(label, base + path, label)
        elif kind == "books":
            x = load(d)
            for i, r in enumerate(x if isinstance(x, list) else [x]):
                try:
                    check_book(r)
                    key = r["bookSourceUrl"]
                    if key in books and books[key] != r:
                        raise ValueError()
                    books[key] = r
                except Exception:
                    warnings.append(f"{label} 第 {i+1} 条书源待复核")
        elif kind == "gkd":
            x = load(d)
            check_gkd(x)
            require(gkd is None, "GKD 只接收一个完整订阅")
            gkd = x
        else:
            raise ValueError("未知分类")

    for kind in ["tv", "video", "books", "gkd", "auto"]:
        for f in sorted((Path("incoming") / kind).glob("*")):
            if not f.is_file() or f.name.startswith(".") or f.name == "README.md":
                continue
            require(
                not f.is_symlink() and f.stat().st_size <= 6000000, "请检查输入文件"
            )
            try:
                ingest(kind, f.read_bytes(), f.name)
            except Exception as e:
                raise ValueError(f"{f.name} 无法安全解析，保留上一版") from None
    for i, row in enumerate(get("incoming/urls.json", [])):
        url = row["url"]
        name = row.get("name", "外部资源 " + str(i + 1))
        kind = row.get("category", "auto")
        if not row.get("enabled", True):
            continue
        require(public(url) and not url.startswith(base), "无效地址或循环引用")
        if kind == "video" and not row.get("expand"):
            video(name, url, "用户登记")
            continue
        key = sha(url)
        if a.refresh or key not in cache:
            try:
                if a.refresh:
                    raw = decode(read(url, 12, 5000000))
                    if unsafe(raw) or re.search(
                        r"(?i)(access_token=|[?&]token=|bearer |cookie:|password|[?&]auth=|[?&]signature=)",
                        raw,
                    ):
                        raise ValueError("待复核")
                    cache[key] = raw
            except Exception:
                warnings.append(name + " 同步失败")
        if key in cache:
            ingest(kind, cache[key].encode(), name, url)
        else:
            warnings.append(name + " 尚未抓取，请执行在线刷新")
    initial = get("seed/health.json", {})
    put(tmp / "video/list-tested.json", get("reference/vod-list-tested.json"))
    backup = get(state / "current/videos.json", get("seed/videos.json"))
    for ref in backup["urls"]:
        leaf = ref["url"].rsplit("/", 1)[-1]
        if ref["url"].startswith(base + "video/") and re.fullmatch(
            r"[a-f0-9]{14}\.json", leaf
        ):
            old = state / "current/video" / leaf
            if old.exists():
                dest = "video/prior/" + leaf
                put(tmp / dest, get(old))
                ref["url"] = base + dest
    put(tmp / "video/backup.json", backup)

    def status(u):
        return db.get(sha(u), {})

    def allowed(u):
        return u not in p["disabled"] and (
            u in p["pinned"] or not status(u).get("isolated")
        )

    def rank(t):
        u = t["url"]
        h = status(u)
        return (
            u not in p["pinned"],
            h.get("fail", 0) > 0,
            not bool(initial.get(sha(u), {}).get("codec")),
            h.get("result") != "hls",
            not u.startswith("https:"),
            h.get("ms") or 99999,
        )

    channels = collections.defaultdict(dict)
    for t in tv:
        channels[line_id(t)].setdefault(t["url"], t)

    def select():
        result = []
        seen = set()
        for key, lines in sorted(
            channels.items(),
            key=lambda kv: (
                list(GROUP).index(kv[0][0]),
                re.sub(r"\d+", lambda m: m[0].zfill(4), kv[0][2]),
                kv[0][1],
            ),
        ):
            rated = [
                t
                for t in sorted(lines.values(), key=rank)
                if t["url"] not in seen and allowed(t["url"])
            ]
            for t in rated[: p["limitPerChannel"]]:
                result.append(t)
                seen.add(t["url"])
        return result

    if a.refresh:
        verify = [
            ("video", u)
            for u in listed
            if u not in p["disabled"]
            and not (
                u.startswith(base)
                and re.fullmatch(r"video/[0-9a-f]{14}\.json", u[len(base) :])
                and (tmp / u[len(base) :]).is_file()
            )
        ]
        cand = sorted(
            {r["url"] for r in tv if r["url"] not in p["disabled"]},
            key=lambda u: (status(u).get("at", ""), sha(u)),
        )
        if p["checkTV"]:
            verify.extend(("tv", u) for u in cand[: p["checksPerRun"]])
        with concurrent.futures.ThreadPoolExecutor(5) as pool:
            results = list(pool.map(lambda t: probe(t, p), verify))
        for cat in ("tv", "video"):
            res = [r for r, t in zip(results, verify) if t[0] == cat]
            if decide(res, db, p, now):
                warnings.append(cat + " 批量异常保护已启用，暂停本轮自动隔离")
    tv = select()
    for t in tv:
        h = status(t["url"])
        t.update(
            result=h.get("result", "未检测"),
            codec=initial.get(sha(t["url"]), {}).get("codec", ""),
            at=h.get("at", ""),
        )

    def usable(v):
        u = v["url"]
        return allowed(u) and (
            (
                u.startswith(base)
                and re.fullmatch(r"video/[0-9a-f]{14}\.json", u[len(base) :])
                and (tmp / u[len(base) :]).is_file()
            )
            or status(u).get("result") == "config"
            or (
                u
                in prior.get(
                    "accepted", [v["url"] for v in get("seed/videos.json")["urls"]]
                )
                and status(u).get("result")
                not in ("外部依赖或敏感字段，需复核", "非单仓或空仓", "内容或地址异常")
            )
            or (
                u in p["pinned"]
                and status(u).get("result")
                not in ("外部依赖或敏感字段，需复核", "非单仓或空仓", "内容或地址异常")
            )
        )

    admitted = [v for v in listed.values() if usable(v)]
    urls = [dict(name=t["name"], url=t["url"]) for t in admitted]
    for v in admitted:
        u = v["url"]
        if (
            u.startswith(base + "video/")
            and not (tmp / ("video/" + u.rsplit("/", 1)[-1])).is_file()
        ):
            raise ValueError("本地仓依赖缺失")
    require(urls and tv, "禁止把主订阅清空")
    last = get(state / "current/data/status.json", {})
    if last:
        for v, k in ((tv, "tv"), (admitted, "video"), (books, "books")):
            require(
                len(v) >= last["counts"][k] * (1 - p["maxDrop"]),
                k + " 大幅减少，已停止部署",
            )
    put(tmp / "live.m3u", m3u(tv))
    put(tmp / "tv/all.m3u", m3u(tv))
    for key in GROUP:
        put(tmp / ("tv/" + key + ".m3u"), m3u([t for t in tv if t["kind"] == key]))
    put(tmp / "tv/checked.m3u", m3u([t for t in tv if t["result"] == "hls"]))
    put(tmp / "tv/sampled.m3u", m3u([t for t in tv if t["codec"]]))
    put(tmp / "videos.json", {"urls": urls})
    put(tmp / "bookSource.json", list(books.values()))
    if gkd:
        old = get(state / "current/gkd.json5")
        if old and old != gkd:
            require(
                gkd["id"] == old["id"] and gkd["version"] > old["version"],
                "GKD 版本或 ID 冲突",
            )
        put(tmp / "gkd.json5", gkd)
    elif (state / "current/gkd.json5").exists():
        raise ValueError("GKD 订阅不可意外清空")
    info = []
    for u, v in listed.items():
        h = status(u)
        info.append(
            dict(
                **v,
                result=h.get("result", "本地校验" if u.startswith(base) else "待检测"),
                at=h.get("at", ""),
                fail=h.get("fail", 0),
                included=v in admitted,
                isolated=bool(h.get("isolated")),
                disabled=u in p["disabled"],
            )
        )
    counts = dict(
        tv=len(tv),
        channels=len(set(map(line_id, tv))),
        video=len(admitted),
        books=len(books),
        gkd=int(gkd is not None),
    )
    files = [
        "live.m3u",
        "tv/cctv.m3u",
        "tv/satellite.m3u",
        "tv/local.m3u",
        "tv/checked.m3u",
        "tv/sampled.m3u",
        "videos.json",
        "bookSource.json",
        "gkd.json5",
    ]
    hashes = {k: sha((tmp / k).read_bytes()) for k in files if (tmp / k).exists()}
    changed = [
        k
        for k in set(hashes) | set(last.get("hashes", {}))
        if hashes.get(k) != last.get("hashes", {}).get(k)
    ]
    current = set(t["url"] for t in tv + admitted)
    previous = set(prior.get("active", []))
    report = dict(
        base=base,
        built=now,
        updated=now if changed else last.get("updated", now),
        counts=counts,
        tv=tv,
        video=info,
        warnings=warnings,
        checked=prior.get("checked") if not a.refresh else now,
        added=len(current - previous),
        removed=len(previous - current),
        changed=sorted(changed),
        hashes=hashes,
        isolated=sum(bool(x.get("isolated")) for x in db.values()),
        bookNames=[b["bookSourceName"] for b in books.values()],
        gkd=gkd and gkd["name"],
    )
    report["isolation"] = [
        dict(
            name=t["name"],
            origin=t["origin"],
            at=status(t["url"]).get("at"),
            reason=status(t["url"]).get("result"),
        )
        for t in (itm for grp in channels.values() for itm in grp.values())
        if status(t["url"]).get("isolated")
    ]
    put(tmp / "video/status.json", info)
    put(
        tmp / "data/changes.json",
        {
            "added": sorted(current - previous),
            "removed": sorted(previous - current),
            "changedFiles": report["changed"],
        },
    )
    put(tmp / "data/status.json", report)
    put(
        tmp / "data.js",
        "window.HUB="
        + json.dumps(report, ensure_ascii=False).replace("<", "\\u003c")
        + ";",
    )
    for f in hashes:
        qr = qrcode.make(base + f, image_factory=qrcode.image.svg.SvgPathImage)
        qr.save(str(tmp / ("qr-" + f.replace("/", "-") + ".svg")))
    prior.update(
        health=db,
        cache=cache,
        feeds=feeds,
        accepted=[x["url"] for x in admitted],
        active=sorted(current),
        checked=report["checked"],
    )
    put(".runtime.json", prior)
    shutil.rmtree(out, ignore_errors=True)
    tmp.rename(out)
    print(counts, "警告", warnings)


if __name__ == "__main__":
    main()
