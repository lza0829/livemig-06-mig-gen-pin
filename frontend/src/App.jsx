import React, { useCallback, useEffect, useMemo, useState } from "react";

const STAGES = [
  { id: "迁程眉", hint: "开程与客机入档" },
  { id: "客机档", hint: "源侧客机名册" },
  { id: "预拷流水", hint: "首轮页流入轨" },
  { id: "脏页环", hint: "迭代追赶到收敛" },
  { id: "切轨窗", hint: "短窗停机切轨" },
  { id: "认领席", hint: "对端起卷认领" },
  { id: "页差帘", hint: "源对端页账" },
  { id: "加代证", hint: "程号旧代新代证号同屏" },
  { id: "迁成核", hint: "五站同票加代门闸" },
];

async function api(path, opts) {
  const r = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  return r.json();
}

function say(path, r) {
  if (!r) return { text: "无应答", bad: true };
  if (r.ok === false && r.err) return { text: r.err, bad: true };
  if (path === "/迁面卸净") return { text: `迁面已卸净 · 世代 ${r.迁面世代 ?? "—"}` };
  if (path === "/纳入客机") return { text: r.msg || `已纳入客机 ${r.纳入 ?? ""}`.trim() };
  if (path === "/开迁程") return { text: `迁程 ${r.程号} 已开 · 预拷 ${r.流水号} · 代 ${r.世代}` };
  if (path === "/追赶一轮") {
    return {
      text: `第 ${r.迭代} 轮 · 脏页 ${r.脏页数} · ${r.收敛 === "是" ? "已收敛" : "未收敛"}`,
    };
  }
  if (path === "/开窗切轨") return { text: `切轨窗 ${r.窗号} 已合 · 停机 ${r.停机毫秒} ms` };
  if (path === "/对端认领起卷") {
    const pass = r.迁成核?.通过;
    return {
      text: `认领 ${r.席号} · 卷 ${r.对端卷号} · ${pass ? "迁成核通过" : "迁成核未齐"}`,
      bad: !pass,
    };
  }
  if (path === "/零一主链") {
    const pass = r.迁成核?.通过;
    return {
      text: pass ? `主链跑通 · 程 ${r.迁成核?.程号 || r.开迁?.程号 || ""}` : (r.err || "主链未齐"),
      bad: !pass,
    };
  }
  if (path === "/同票加代") {
    return {
      text: `同票加代 ${r.旧代}→${r.新代} · 证 ${r.证号} · 代徽${r.闸?.亮 ? "亮" : "禁亮"}`,
      bad: !r.闸?.亮,
    };
  }
  if (path === "/清残") return { text: `清残退回代 ${r.退回代} · 代徽${r.闸?.亮 ? "亮" : "禁亮"}`, bad: !r.闸?.亮 };
  if (path === "/补代再扫") {
    return {
      text: `补到代 ${r.补到代} · 余缺口 [${(r.余缺口 || []).join(",")}] · ${r.闸?.亮 ? "转绿" : "仍红"}`,
      bad: !r.闸?.亮,
    };
  }
  if (path === "/扫缺口") return { text: `缺口 [${(r.缺口 || []).join(",")}] 已落账` };
  if (path === "/抽证") return { text: `抽证 ${r.抽证号} · 代徽${r.闸?.亮 ? "亮" : "禁亮"}`, bad: r.闸?.亮 };
  if (path === "/半写种子") return { text: `半写 ${r.半写}→代${r.目标代} · 代徽${r.闸?.亮 ? "亮" : "禁亮"}`, bad: r.闸?.亮 };
  if (path === "/置加代钉") return { text: `钉 ${r.旧代}→${r.新代} 已置` };
  return { text: "已完成", bad: false };
}

function Sheet({ rows, cols }) {
  if (!rows?.length) return <p className="empty">这一站还没有行</p>;
  return (
    <div className="sheet">
      <table>
        <thead>
          <tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>{cols.map((c) => <td key={c}>{String(row[c] ?? "")}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function 代徽({ 闸 }) {
  if (!闸) return <span className="badge none">无程</span>;
  const 亮 = 闸.态 === "绿";
  return (
    <span className={`badge ${亮 ? "pass" : "fail"}`} title={(闸.原因 || []).join("；")}>
      代{闸.世代} · {亮 ? "亮" : "禁亮"}
    </span>
  );
}

export default function App() {
  const [stage, setStage] = useState("迁程眉");
  const [data, setData] = useState(null);
  const [flash, setFlash] = useState({ text: "", bad: false });

  const load = useCallback(async () => {
    const d = await api("/总览");
    setData(d);
  }, []);

  useEffect(() => { load(); }, [load]);

  const act = async (path, body) => {
    const r = await api(path, {
      method: "POST",
      body: body ? JSON.stringify(body) : undefined,
    });
    setFlash(say(path, r));
    await load();
  };

  const 核 = data?.迁成核;
  const 最新程 = data?.迁程?.[data.迁程.length - 1]?.程号;
  const 闸map = useMemo(() => {
    const m = {};
    for (const g of data?.门闸 || []) m[g.程号] = g;
    return m;
  }, [data]);

  const panel = useMemo(() => {
    if (!data) return <p className="empty">加载中…</p>;
    if (stage === "迁程眉") {
      return (
        <>
          <div className="ops">
            <button className="primary" onClick={() => act("/迁面卸净")}>迁面卸净</button>
            <button onClick={() => act("/纳入客机")}>纳入客机</button>
            <button onClick={() => act("/开迁程", { 机号: "机甲", 源宿: "宿甲", 对端宿: "宿乙" })}>开迁程</button>
            <button onClick={() => act("/零一主链")}>一键主链</button>
          </div>
          <div className="ops">
            <button onClick={() => act("/同票加代", { 程号: 最新程 })}>同票加代</button>
            <button onClick={() => act("/置加代钉", { 程号: 最新程, 新代: (核?.世代 || 1) + 1 })}>置加代钉</button>
            <button onClick={() => act("/扫缺口", { 程号: 最新程 })}>扫缺口</button>
            <button onClick={() => act("/补代再扫", { 程号: 最新程 })}>补代再扫</button>
            <button onClick={() => act("/清残", { 程号: 最新程 })}>清残</button>
            <button onClick={() => act("/抽证", { 程号: 最新程 })}>抽证</button>
            <button onClick={() => act("/半写种子", { 程号: 最新程, 目标代: (核?.世代 || 1) + 1, 只改: "客机档" })}>半写种子</button>
          </div>
          <Sheet
            rows={data.迁程.map((r) => ({ ...r, 代徽: "" }))}
            cols={["程号", "机号", "源宿", "对端宿", "世代", "态"]}
          />
          <div className="badges">
            {data.门闸.map((g) => (
              <div className="badge-row" key={g.程号}>
                <strong>{g.程号}</strong>
                <代徽 闸={g} />
                <span className="stations">{Object.entries(g.站).map(([k, v]) => `${k}:${v ?? "缺"}`).join(" · ")}</span>
              </div>
            ))}
          </div>
        </>
      );
    }
    if (stage === "客机档") {
      return <Sheet rows={data.客机} cols={["机号", "名文", "内存页估", "态", "世代"]} />;
    }
    if (stage === "预拷流水") {
      return <Sheet rows={data.预拷} cols={["流水号", "程号", "轮次", "页数", "字节估", "世代"]} />;
    }
    if (stage === "脏页环") {
      return (
        <>
          <div className="ops">
            <button className="primary" onClick={() => act("/追赶一轮", {})}>追赶一轮</button>
          </div>
          <Sheet rows={data.脏页} cols={["环号", "程号", "迭代", "脏页数", "收敛"]} />
        </>
      );
    }
    if (stage === "切轨窗") {
      return (
        <>
          <div className="ops">
            <button className="primary" onClick={() => act("/开窗切轨", {})}>开窗切轨</button>
          </div>
          <Sheet rows={data.切轨} cols={["窗号", "程号", "停机毫秒", "态"]} />
        </>
      );
    }
    if (stage === "认领席") {
      return (
        <>
          <div className="ops">
            <button className="primary" onClick={() => act("/对端认领起卷", {})}>对端认领起卷</button>
          </div>
          <Sheet rows={data.认领} cols={["席号", "程号", "对端卷号", "态"]} />
        </>
      );
    }
    if (stage === "页差帘") {
      return <Sheet rows={data.页差} cols={["帘号", "程号", "源页账", "对端页账", "差数", "世代", "字节估"]} />;
    }
    if (stage === "加代证") {
      return (
        <>
          <h3 className="sub">加代证（旧代新代同屏）</h3>
          <Sheet rows={data.加代证} cols={["证号", "程号", "旧代", "新代"]} />
          <h3 className="sub">缺口账</h3>
          <Sheet rows={data.缺口账} cols={["号", "程号", "缺口代", "态"]} />
        </>
      );
    }
    if (stage === "迁成核") {
      const 闸 = 核?.程号 ? 闸map[核.程号] : null;
      return (
        <>
          <p className={`verdict ${核?.通过 ? "pass" : "fail"}`}>
            {核?.通过 ? "核对通过" : `未通过 · ${核?.原因 || "迁程未齐"}`}
          </p>
          <div className="badge-row big">
            <strong>迁程眉代徽</strong>
            <代徽 闸={闸} />
            {闸?.原因?.length ? <span className="fail">{闸.原因.join("；")}</span> : null}
          </div>
          <div className="meter">
            {[
              ["预拷已入", 核?.预拷已入],
              ["追赶收敛", 核?.追赶收敛],
              ["切轨已合", 核?.切轨已合],
              ["对端已起", 核?.对端已起],
              ["代徽亮", 核?.代徽亮],
            ].map(([k, v]) => (
              <div className="cell" key={k}>
                <strong>{k}</strong>
                <span className={v ? "pass" : "fail"}>{v ? "是" : "否"}</span>
              </div>
            ))}
          </div>
          {核?.站 ? (
            <div className="sheet stations-sheet">
              <table>
                <thead><tr>{Object.keys(核.站).map((k) => <th key={k}>{k}</th>)}</tr></thead>
                <tbody><tr>{Object.values(核.站).map((v, i) => <td key={i}>{String(v ?? "缺")}</td>)}</tr></tbody>
              </table>
            </div>
          ) : null}
        </>
      );
    }
    return null;
  }, [stage, data, 核, 最新程, 闸map]);

  return (
    <div className="app">
      <aside className="hero">
        <h1 className="brand">活迁</h1>
        <p className="lead">预拷入轨，脏页追赶，短窗切轨，对端起卷。五站同代、加代有证，代徽才亮。</p>
        <nav className="spine" aria-label="迁程站点">
          {STAGES.map((s) => (
            <button
              key={s.id}
              type="button"
              className={s.id === stage ? "active" : ""}
              onClick={() => setStage(s.id)}
            >
              {s.id}
              <span className="hint">{s.hint}</span>
            </button>
          ))}
        </nav>
      </aside>
      <main className="work">
        <div className="work-head">
          <h2>{stage}</h2>
        </div>
        {flash.text ? (
          <p className={`flash${flash.bad ? " bad" : ""}`}>{flash.text}</p>
        ) : (
          <p className="flash" />
        )}
        {panel}
      </main>
    </div>
  );
}
