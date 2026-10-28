#!/usr/bin/env python3
"""Generate a self-contained HTML kanban board from plan/backlog.yaml.

Usage:  python3 scripts/board.py [--open]
Output: plan/board.html  (no CDN, no JS deps, opens in any browser)
"""
from __future__ import annotations

import html
import json
import sys
import webbrowser
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "plan" / "backlog.yaml"
OUT = ROOT / "plan" / "board.html"

MILESTONE_ORDER = ["M1", "M2", "M3", "M4", "M5"]
MILESTONE_TITLES = {
    "M1": "Каркас и изоляция",
    "M2": "Меню и заказ",
    "M3": "Кабинет и темы",
    "M4": "Деньги и чек",
    "M5": "Пилот",
}


def esc(x) -> str:
    return html.escape(str(x))


def main() -> None:
    data = yaml.safe_load(SRC.read_text(encoding="utf-8"))
    tasks = data["tasks"]
    by_m = {m: [] for m in MILESTONE_ORDER}
    for t in tasks:
        by_m.setdefault(t.get("milestone", "M1"), []).append(t)

    cards = {m: [] for m in by_m}
    for m, items in by_m.items():
        for t in items:
            deps = t.get("depends_on") or []
            acc = t.get("acceptance") or []
            scope = (t.get("scope") or {}).get("files") or []
            deps_html = (
                "".join(f'<span class="dep">{esc(d)}</span>' for d in deps)
                if deps
                else '<span class="muted">—</span>'
            )
            acc_html = "".join(f"<li>{esc(a)}</li>" for a in acc)
            scope_html = "".join(f"<code>{esc(s)}</code>" for s in scope)
            cards[m].append(
                f"""
        <article class="card" data-id="{esc(t['id'])}" data-done="{1 if t.get('status') == 'done' else 0}" data-search="{esc((t['id'] + ' ' + t['title'] + ' ' + ' '.join(acc)).lower())}">
          <header><span class="id">{esc(t['id'])}</span>
            <button class="done" title="отметить выполненной" aria-pressed="false">✓</button>
          </header>
          <h3>{esc(t['title'])}</h3>
          <div class="deps"><span class="label">зависит:</span> {deps_html}</div>
          <details><summary>приёмка · {len(acc)}</summary><ul>{acc_html}</ul></details>
          <details><summary>файлы</summary><div class="scope">{scope_html}</div></details>
        </article>"""
            )

    cols = []
    for m in MILESTONE_ORDER:
        meta = (data.get("milestones") or {}).get(m) or {}
        done_when = meta.get("done_when") or ""
        n = len(by_m.get(m, []))
        cols.append(
            f"""
      <section class="col" data-milestone="{m}">
        <div class="col-head">
          <div><span class="badge">{m}</span> <strong>{esc(MILESTONE_TITLES.get(m, m))}</strong></div>
          <span class="count">{n}</span>
        </div>
        <p class="exit">{esc(done_when)}</p>
        {"".join(cards[m])}
      </section>"""
        )

    doc = f"""<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>menio · бэклог MVP</title>
<style>
  :root {{
    --bg:#0f0e0c; --surface:#181513; --surface2:#211d19; --line:#332c25;
    --text:#f2ece2; --muted:#9a8f80; --accent:#c8a96a; --ok:#7fae7a;
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--text);
    font:14px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; }}
  header.top {{ padding:20px 24px 8px; border-bottom:1px solid var(--line); }}
  header.top h1 {{ margin:0 0 4px; font-size:20px; letter-spacing:.01em; }}
  header.top p {{ margin:0; color:var(--muted); font-size:13px; }}
  .toolbar {{ display:flex; gap:12px; align-items:center; padding:12px 24px; }}
  .toolbar input {{ flex:1; max-width:420px; background:var(--surface); color:var(--text);
    border:1px solid var(--line); border-radius:8px; padding:8px 12px; font-size:13px; }}
  .toolbar .stat {{ color:var(--muted); font-size:12px; }}
  .board {{ display:grid; grid-template-columns:repeat(5,minmax(260px,1fr)); gap:14px;
    padding:0 24px 40px; overflow-x:auto; align-items:start; }}
  .col {{ background:linear-gradient(180deg,var(--surface),transparent 60%);
    border:1px solid var(--line); border-radius:12px; padding:12px; min-height:200px; }}
  .col-head {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:6px; }}
  .badge {{ background:var(--accent); color:#1a1510; font-weight:700; border-radius:6px;
    padding:1px 6px; font-size:11px; }}
  .count {{ color:var(--muted); font-size:12px; }}
  .exit {{ color:var(--muted); font-size:11.5px; margin:0 0 10px; min-height:34px; }}
  .card {{ background:var(--surface2); border:1px solid var(--line); border-radius:10px;
    padding:10px 10px 8px; margin-bottom:10px; }}
  .card header {{ display:flex; justify-content:space-between; align-items:center; }}
  .card .id {{ font:600 11px/1 ui-monospace,monospace; color:var(--accent); letter-spacing:.04em; }}
  .card h3 {{ font-size:13.5px; font-weight:600; margin:6px 0 8px; line-height:1.35; }}
  .done {{ background:transparent; border:1px solid var(--line); color:var(--muted);
    border-radius:6px; width:22px; height:22px; cursor:pointer; line-height:1; }}
  .card.is-done {{ opacity:.45; }}
  .card.is-done .done {{ border-color:var(--ok); color:var(--ok); }}
  .deps {{ font-size:11.5px; color:var(--muted); margin-bottom:6px; }}
  .dep {{ display:inline-block; background:#2a241d; border:1px solid var(--line);
    border-radius:5px; padding:0 5px; margin:0 3px 3px 0; color:#d8cbb8; }}
  details {{ margin-top:4px; }}
  summary {{ cursor:pointer; color:var(--muted); font-size:11.5px; outline:none; }}
  details ul {{ margin:6px 0 0 16px; padding:0; font-size:11.5px; color:#cfc5b7; }}
  details li {{ margin-bottom:4px; }}
  .scope {{ margin-top:6px; display:flex; flex-wrap:wrap; gap:4px; }}
  .scope code {{ font-size:10.5px; background:#2a241d; border-radius:4px; padding:1px 5px;
    color:#c9bda9; }}
  .muted {{ color:var(--muted); }}
  @media (max-width:900px) {{ .board {{ grid-template-columns:1fr; }} }}
</style></head><body>
<header class="top">
  <h1>menio · бэклог MVP</h1>
  <p>{esc(data.get('meta', {}).get('project', 'menio'))} · {len(tasks)} задач · сгенерировано из plan/backlog.yaml</p>
</header>
<div class="toolbar">
  <input id="q" placeholder="поиск по ID, названию, приёмке…" autocomplete="off">
  <span class="stat" id="stat"></span>
</div>
<div class="board">{"".join(cols)}</div>
<script>
  const KEY='menio-board-done';
  const done=new Set(JSON.parse(localStorage.getItem(KEY)||'[]'));
  const cards=[...document.querySelectorAll('.card')];
  const q=document.getElementById('q'), stat=document.getElementById('stat');
  function apply(){{
    const s=q.value.trim().toLowerCase();
    let shown=0, d=0;
    cards.forEach(c=>{{
      const hit=!s||c.dataset.search.includes(s);
      c.style.display=hit?'':'none';
      if(hit) shown++;
      if(c.classList.contains('is-done')) d++;
    }});
    stat.textContent=shown+' из '+cards.length+' · закрыто '+d;
  }}
  cards.forEach(c=>{{
    if(c.dataset.done==='1') done.add(c.dataset.id);
    if(done.has(c.dataset.id)) c.classList.add('is-done');
    c.querySelector('.done').addEventListener('click',()=>{{
      const id=c.dataset.id;
      c.classList.toggle('is-done');
      if(c.classList.contains('is-done')) done.add(id); else done.delete(id);
      localStorage.setItem(KEY,JSON.stringify([...done]));
      apply();
    }});
  }});
  q.addEventListener('input',apply);
  apply();
</script>
</body></html>"""

    OUT.write_text(doc, encoding="utf-8")
    print(f"✓ {OUT.relative_to(ROOT)}  ({len(tasks)} задач)")

    if "--open" in sys.argv:
        webbrowser.open(OUT.as_uri())


if __name__ == "__main__":
    main()
