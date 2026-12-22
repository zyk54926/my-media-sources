"use strict";
const D = window.HUB,
  $ = (s) => document.querySelector(s),
  box = $("dialog"),
  dt = $("#detail");
function el(tag, text, cl) {
  const n = document.createElement(tag);
  n.textContent = text || "";
  if (cl) n.className = cl;
  return n;
}
function btn(name, fn) {
  const n = el("button", name);
  n.onclick = fn;
  return n;
}
function show(title, ...nodes) {
  dt.replaceChildren(el("h2", title), ...nodes);
  if (!box.open) box.showModal();
  box.scrollTop = 0;
}
$("#close").onclick = () => box.close();
let timer;
async function copy(url) {
  try {
    await navigator.clipboard.writeText(url);
    $("#toast").textContent = "已复制地址";
    $("#toast").style.display = "block";
    clearTimeout(timer);
    timer = setTimeout(() => ($("#toast").style.display = "none"), 1600);
  } catch {
    show("请长按或选中地址复制", el("code", url));
  }
}
const date = (t) =>
  t ? new Date(t).toLocaleString("zh-CN", { hour12: false }) : "暂无";
const modules = [
  [
    "电视直播源",
    "M3U",
    D.counts.channels + " 个频道 · " + D.counts.tv + " 条线路",
    "live.m3u",
    "在 IPTV 播放器中添加 M3U 播放列表，粘贴订阅地址后刷新。VLC 可打开网络串流或直接打开下载的文件。",
  ],
  [
    "影视订阅",
    "JSON",
    D.counts.video + " 个影视仓",
    "videos.json",
    "打开 FongMi 或影视仓，在设置中找到配置地址，粘贴多仓 URL 并保存。切换仓库后分别测试搜索与播放。",
  ],
  [
    "小说阅读",
    "JSON",
    D.counts.books ? D.counts.books + " 条书源" : "待添加书源",
    "bookSource.json",
    "阅读 App → 书源管理 → 网络导入。导入后测试搜索、目录和正文。",
  ],
  [
    "GKD",
    "JSON5",
    D.gkd || "待添加规则",
    "gkd.json5",
    "GKD → 订阅 → 添加远程订阅。检查规则范围后按需启用。更新时保留 id 并递增 version。",
  ],
];
const labels = {
  all: "全部频道",
  sampled: "解码抽检",
  checked: "HLS 清单通过",
  cctv: "央视频道",
  satellite: "省级卫视",
  local: "地方频道",
};
const mode = location.protocol === "file:",
  base = mode ? D.base : new URL(".", document.baseURI).href;
$("#time").textContent = "构建于 " + date(D.built);
$("#preview").hidden = !mode;
function act(path, name, target) {
  const url = base + path;
  const da = el("a", "下载");
  da.href = path;
  da.download = path.split("/").pop();
  target.append(
    btn("复制订阅", () => copy(url)),
    btn("二维码", () => {
      if (base !== D.base)
        return show(
          "二维码地址不匹配",
          el("p", "当前域名与构建地址不同，请重新构建。"),
          el("code", url),
        );
      const image = el("img");
      image.src = "qr-" + path.replaceAll("/", "-") + ".svg";
      image.alt = "订阅二维码";
      show(
        name,
        image,
        el("code", url),
        el("p", mode ? "这是预计上线地址，部署后生效。" : "扫码获取订阅地址。"),
      );
    }),
    da,
  );
}
let m = 0,
  page = 0;
const positions = new Map();
for (const t of D.tv) {
  const key = [t.name, t.region].join("/");
  t.priority = (positions.get(key) || 0) + 1;
  positions.set(key, t.priority);
}
function opt(selector, dict) {
  $(selector).replaceChildren(
    ...Object.entries(dict).map(([k, v]) => new Option(v, k)),
  );
}
function nav() {
  $("#nav").replaceChildren(
    ...modules.map(([n, f, count], i) => {
      const b = btn("", () => {
        location.hash = ["tv", "video", "books", "gkd"][i];
      });
      b.append(el("b", n), el("i", f), el("span", count));
      if (i === m) b.className = "active";
      return b;
    }),
  );
  $("#q").value = "";
  $("#q").placeholder = m === 0 ? "搜索频道、地区或来源" : "搜索名称或来源";
  opt("#type", m === 0 ? labels : { all: modules[m][1] });
  opt(
    "#health",
    m === 0
      ? {
          all: "全部检测结果",
          hls: "清单通过",
          media: "解码抽检",
          unknown: "未确认",
        }
      : { all: "全部状态", yes: "已收录", no: "待复核 / 隔离" },
  );
  $("#health").hidden = m > 1;
  $("#type").hidden = m !== 0;
  page = 0;
  render();
}
function render() {
  const [n, fmt, count, entry, guide] = modules[m],
    k = $("#type").value,
    h = $("#health").value,
    q = $("#q").value.trim().toLowerCase();
  let path = m === 0 && k !== "all" ? "tv/" + k + ".m3u" : entry;
  let data =
    m === 0
      ? D.tv.filter(
          (t) =>
            k === "all" ||
            k === t.kind ||
            (k === "checked" && t.result === "hls") ||
            (k === "sampled" && t.codec),
        )
      : m === 1
        ? D.video
        : m === 2
          ? D.bookNames.map((name) => ({ name }))
          : D.gkd
            ? [{ name: D.gkd }]
            : [];
  let title =
    m === 0 ? labels[k] + " · " + data.length + " 条线路" : n + " · " + count;
  const active = m === 1 ? D.counts.video > 0 : data.length > 0;
  $("#summary").replaceChildren(
    el("h2", title),
    el(
      "p",
      active
        ? base + path
        : "将文件添加到 incoming/" +
            ["tv", "video", "books", "gkd"][m] +
            "/ 后重新构建。",
    ),
  );
  const controls = $("#controls");
  controls.replaceChildren();
  if (active) act(path, title, controls);
  if (m === 1) {
    const a = el("a", "单仓备选");
    a.href = "video/list-tested.json";
    a.download = "list-tested.json";
    controls.append(a);
  }
  controls.append(
    btn("导入说明", () =>
      show(
        n,
        el("p", guide),
        el(
          "p",
          active
            ? "当前订阅采用 " + fmt + " 格式。"
            : "暂未添加内容，不能直接订阅。",
        ),
        el("p", "远程配置由第三方维护。导入前请检查内容与依赖。"),
      ),
    ),
  );
  $("#subtitle").textContent = [
    "频道与线路",
    "影视仓列表",
    "书源列表",
    "规则订阅",
  ][m];
  $("#notice").textContent = [
    "下拉菜单切换分类订阅。搜索及状态仅筛选下方列表。解码结果为打包时抽样，清单通过不保证实时播放。",
    "多仓入口保留 name 和 url。配置通过只代表结构可读，片源及客户端播放须另测。",
    "仅识别基础书源结构，复杂脚本需复核。",
    "只接受经本人确认的完整规则文件。",
  ][m];
  data = data.filter(
    (t) =>
      [t.name, t.region, t.origin, t.url].join(" ").toLowerCase().includes(q) &&
      (h === "all" ||
        (h === "hls" && t.result === "hls") ||
        (h === "media" && t.codec) ||
        (h === "unknown" && t.result !== "hls") ||
        (h === "yes" && t.included) ||
        (h === "no" && !t.included)),
  );
  const root = $("#rows");
  root.replaceChildren();
  if (!data.length)
    root.append(
      el("div", active ? "没有匹配项，请调整筛选。" : "暂无可用条目。", "line"),
    );
  data.slice(page * 12, page * 12 + 12).forEach((t, i) => {
    const row = el("div", "", "line"),
      info = el("div", "", "main");
    const desc =
      m === 0
        ? [
            labels[t.kind],
            t.region,
            t.origin,
            t.priority === 1 ? "首选" : "备用 " + (t.priority - 1),
          ].join(" · ")
        : m === 1
          ? t.origin
          : fmt;
    info.append(el("b", t.name), el("div", desc, "meta"));
    const flag =
      m === 0
        ? t.result === "hls"
          ? t.codec
            ? "片段已解码"
            : "清单通过"
          : "未确认"
        : m === 1
          ? t.disabled
            ? "禁用"
            : t.isolated
              ? "已隔离"
              : !t.included
                ? "待复核"
                : t.result === "config"
                  ? "配置通过"
                  : "已收录"
          : "已添加";
    row.append(
      el("span", String(page * 12 + i + 1).padStart(2, "0"), "num"),
      info,
      el(
        "span",
        flag,
        "pill " +
          (flag === "片段已解码" || flag === "配置通过"
            ? "ok"
            : flag === "清单通过"
              ? "maybe"
              : ""),
      ),
      btn("详情", () => {
        const items = [el("p", desc), el("p", guide)];
        if (t.url) {
          items.push(
            el("code", t.url),
            btn(m === 0 ? "复制单条线路" : "复制单仓地址", () => copy(t.url)),
            el(
              "p",
              "检测时间 " +
                date(t.at) +
                "\n结果 " +
                ({ hls: "HLS 清单通过", config: "配置结构通过" }[t.result] ||
                  t.result) +
                (t.codec ? "\n打包抽检 " + t.codec : "") +
                (m === 1 ? "\n连续失败 " + t.fail + " 个周期" : ""),
            ),
          );
        }
        show(t.name, ...items);
      }),
    );
    root.append(row);
  });
  $("#count").textContent =
    data.length +
    " 条 · " +
    (page + 1) +
    " / " +
    Math.max(1, Math.ceil(data.length / 12)) +
    " 页";
  $("#back").disabled = page === 0;
  $("#next").disabled = (page + 1) * 12 >= data.length;
}
$("#report").onclick = () =>
  show(
    "更新与检测",
    el(
      "p",
      "最近构建 " +
        date(D.built) +
        "\n订阅变更 " +
        date(D.updated) +
        "\n最近在线刷新 " +
        date(D.checked),
    ),
    el(
      "p",
      "本次新增 " +
        D.added +
        " 条，移出 " +
        D.removed +
        " 条，隔离 " +
        D.isolated +
        " 条。首次构建将全部计为新增。",
    ),
    el("p", "变更文件\n" + (D.changed.join("\n") || "无")),
    el(
      "p",
      D.warnings
        .concat(D.isolation.map((t) => t.name + " · " + t.reason))
        .join("\n") || "没有额外警告。",
    ),
  );
for (const n of ["q", "type", "health"])
  $("#" + n).oninput = () => {
    page = 0;
    render();
  };
for (const [id, step] of [
  ["back", -1],
  ["next", 1],
])
  $("#" + id).onclick = () => {
    page += step;
    render();
    $("#list").scrollIntoView();
  };
function route() {
  m = Math.max(
    0,
    ["tv", "video", "books", "gkd"].indexOf(location.hash.slice(1)),
  );
  nav();
}
window.onhashchange = route;
route();
