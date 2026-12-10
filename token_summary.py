"""Summarize recorded Deep Agents token usage and cache hit rates (offline, stdlib only)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def summarize(paths):
    inp = cached = out = tot = called = skipped = 0
    for p in paths:
        d = json.loads(p.read_text(encoding='utf8'))
        msgs = d.get('messages') or next((t['messages'] for t in d.get('tools', []) if 'messages' in t), [])
        t_tot = 0
        for m in msgs:
            u = m.get('usage_metadata') or {}
            inp += u.get('input_tokens') or 0
            out += u.get('output_tokens') or 0
            t_tot += u.get('total_tokens') or 0
            cached += (u.get('input_token_details') or {}).get('cache_read') or 0
        tot += t_tot
        if t_tot > 0:
            called += 1
        else:
            skipped += 1
    hit = round(100 * cached / inp, 1) if inp else 0.0
    avg = round(tot / called) if called else 0
    return dict(called=called, skipped=skipped, input=inp, cached=cached, cache_hit_pct=hit, output=out, total=tot, avg_per_call=avg)


if __name__ == '__main__':
    for label, pat in [('story (6 events)', 'examples/story-*.json'), ('triage (3 files)', 'examples/triage/*.json')]:
        s = summarize(sorted(ROOT.glob(pat)))
        print(f"{label}: called={s['called']}, skipped(0tok)={s['skipped']}, total={s['total']} "
              f"(avg {s['avg_per_call']}/call, input={s['input']}, cache_hit={s['cache_hit_pct']}%, output={s['output']})")
