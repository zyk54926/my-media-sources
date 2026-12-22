"""Bounded web reads, public destinations only. Redirects are checked at every hop."""

import http.client, ipaddress, socket, ssl, time
from urllib.parse import urljoin, urlsplit, quote
from .formats import public, sha, load, check_vod


def read(url, timeout=8, limit=3000000, depth=0):
    if not public(url) or depth > 3:
        raise ValueError("地址或重定向不合规")
    p = urlsplit(url)
    host = p.hostname.encode("idna").decode()
    port = p.port or (443 if p.scheme == "https" else 80)
    if port not in {
        80,
        82,
        443,
        808,
        8080,
        8181,
        8443,
        1935,
        6610,
        9901,
        90,
        19433,
        2443,
        8030,
        7001,
        8081,
    }:
        raise ValueError("端口不在检测范围")
    info = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not info or not all(
        ipaddress.ip_address(i[4][0]).is_global
        and not ipaddress.ip_address(i[4][0]).is_multicast
        for i in info
    ):
        raise ValueError("地址非公网")
    ip = next((i[4][0] for i in info if i[0] == socket.AF_INET), info[0][4][0])
    c = (
        http.client.HTTPSConnection
        if p.scheme == "https"
        else http.client.HTTPConnection
    )(host, port, timeout=timeout)
    c._create_connection = lambda addr, *a, **k: socket.create_connection(
        (ip, port), timeout
    )
    try:
        path = quote(
            (p.path or "/") + ("?" + p.query if p.query else ""),
            safe="%/:?=+$&;,@!~()*'-_",
        )
        c.request(
            "GET",
            path,
            headers={"User-Agent": "DailySourceHub/1.1", "Accept-Encoding": "identity"},
        )
        r = c.getresponse()
        if r.status in (301, 302, 303, 307, 308):
            dest = urljoin(url, r.getheader("Location", ""))
            if p.scheme == "https" and not dest.startswith("https:"):
                raise ValueError("拒绝降级")
            return read(dest, timeout, limit, depth + 1)
        if r.status != 200:
            raise ValueError("HTTP " + str(r.status))
        data = r.read(limit + 1)
        if not data or len(data) > limit:
            raise ValueError("空数据或超限")
        return data
    finally:
        c.close()


def probe(pair, policy):
    kind, url = pair
    for attempt in range(policy["retry"] + 1):
        start = time.monotonic()
        try:
            b = read(url, policy["timeoutSeconds"], 900000 if kind == "tv" else 3000000)
            if kind == "tv":
                if b"#EXTM3U" not in b[:120] or b"#EXT-X-" not in b:
                    raise ValueError("非 HLS 清单")
                status = "hls"
            else:
                check_vod(load(b.decode("utf-8-sig")))
                status = "config"
            return url, status, round((time.monotonic() - start) * 1000)
        except (ValueError, UnicodeError) as e:
            msg = (
                str(e)
                if str(e).startswith("HTTP ")
                or str(e)
                in (
                    "非 HLS 清单",
                    "非单仓或空仓",
                    "外部依赖或敏感字段，需复核",
                    "端口不在检测范围",
                )
                else "内容或地址异常"
            )
        except Exception as e:
            msg = type(e).__name__
    return url, msg, None


def decide(results, db, policy, stamp):
    failures = sum(ms is None for _, _, ms in results)
    freeze = bool(results) and failures / len(results) > policy["maxFailureRate"]
    for url, msg, ms in results:
        row = db.setdefault(sha(url), {})
        row.update(at=stamp, result=msg, ms=ms)
        if ms is None:
            row.update(fail=row.get("fail", 0) + 1, ok=0)
            if (
                not freeze
                and row["fail"] >= policy["failureCycles"]
                and url not in policy["pinned"]
            ):
                row["isolated"] = True
        else:
            row.update(ok=row.get("ok", 0) + 1, fail=0)
            if row["ok"] >= policy["recoverCycles"]:
                row["isolated"] = False
    return freeze
