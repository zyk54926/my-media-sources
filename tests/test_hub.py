import unittest, json
from sourcehub.formats import *
from sourcehub.monitor import decide


class Hub(unittest.TestCase):
    def test_format(self):
        self.assertEqual(load("{a: 1, // 注释\n}"), {"a": 1})
        self.assertEqual(decode("电视".encode("gb18030")), "电视")

    def test_tv(self):
        r, b = playlist(
            "河南,#genre#\n地方新闻,https://example.org/a\n江苏卫视,https://example.org/b\nCCTV5+,https://example.org/c\nBad,xxx",
            "test",
        )
        self.assertEqual([i["kind"] for i in r], ["local", "satellite", "cctv"])
        self.assertEqual(r[0]["region"], "河南")
        self.assertEqual(r[2]["name"], "CCTV-5+")
        self.assertEqual(b, 1)
        self.assertEqual(len(playlist(m3u(r), "a")[0]), 3)

    def test_link(self):
        for url in [
            "http://127.0.0.1/foo",
            "http://[::1]/",
            "file:///etc",
            "https://example.org/foo?token=f",
            "https://u:p@foo.test/",
            "http://169.254.169.254/",
            "http://localhost/",
        ]:
            self.assertFalse(public(url))

    def test_vod(self):
        item = dict(key="A", name="A", type=1, api="https://example.org/a")
        self.assertEqual(check_vod(dict(sites=[item])), 1)
        for d in [
            dict(sites=[item, item]),
            dict(sites=[]),
            dict(sites=[item], spider="unknown.jar"),
        ]:
            with self.assertRaises(ValueError):
                check_vod(d)

    def test_book(self):
        with self.assertRaises(ValueError):
            check_book({"bookSourceUrl": "https://example.org"})

    def test_gkd(self):
        check_gkd(dict(id=1, version=1, name="test", apps=[]))
        with self.assertRaises(ValueError):
            check_gkd(dict(id=1, version=0, name="test"))

    def test_health(self):
        db = {}
        p = json.loads(__import__("pathlib").Path("config/policy.json").read_text())
        bad = ("a", "timeout", None)
        good = [(c, "hls", 10) for c in "bcdef"]
        for i in range(3):
            self.assertTrue(decide([bad], db, p, i))
        self.assertFalse(db[sha("a")].get("isolated"))
        decide(good + [bad], db, p, 4)
        self.assertTrue(db[sha("a")]["isolated"])
        for i in range(2):
            decide([("a", "hls", 12)], db, p, i + 5)
        self.assertFalse(db[sha("a")]["isolated"])
