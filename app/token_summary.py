"""Summarize recorded Deep Agents token usage, cache hit rates, and published-rate estimate (offline, stdlib only)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def summarize(paths):
    inp = cached = out = tot = called = skipped = responses = missing_usage = 0
    for p in paths:
        d = json.loads(p.read_text(encoding='utf8'))
        msgs = d.get('messages') or next((t['messages'] for t in d.get('tools', []) if 'messages' in t), [])
        ai_msgs = [m for m in msgs if m.get('type') == 'ai']
        t_tot = 0
        for m in ai_msgs:
            responses += 1
            u = m.get('usage_metadata')
            if not u:
                missing_usage += 1
                continue
            inp += u.get('input_tokens') or 0
            out += u.get('output_tokens') or 0
            t_tot += u.get('total_tokens') or 0
            cached += (u.get('input_token_details') or {}).get('cache_read') or 0
        tot += t_tot
        if ai_msgs:
            called += 1
        else:
            skipped += 1
    hit = round(100 * cached / inp, 1) if inp else 0.0
    avg = round(tot / called) if called else 0
    uncached = max(0, inp - cached)
    offpeak_usd = (uncached * 0.15 + cached * 0.003 + out * 0.60) / 1_000_000
    peak_usd = offpeak_usd * 2
    return dict(
        events=len(paths),
        called=called,
        skipped=skipped,
        responses=responses,
        missing_usage=missing_usage,
        input=inp,
        cached=cached,
        cache_hit_pct=hit,
        output=out,
        total=tot,
        avg_per_model_event=avg,
        offpeak_usd=offpeak_usd,
        peak_usd=peak_usd,
    )


if __name__ == '__main__':
    story = sorted(ROOT.glob('examples/story-*.json'))
    triage = sorted(ROOT.glob('examples/triage/*.json'))
    extension = [ROOT / 'examples/extension/notice272.json']
    for label, paths in [('story', story), ('triage', triage), ('extension', extension), ('total', story + triage + extension)]:
        s = summarize(paths)
        print(
            f"{label} ({s['events']} events): model_events={s['called']}, skipped(0tok)={s['skipped']}, "
            f"responses={s['responses']}, input={s['input']}, cached={s['cached']} ({s['cache_hit_pct']}%), "
            f"output={s['output']}, total={s['total']}, avg_per_model_event={s['avg_per_model_event']}, "
            f"est_usd=${s['offpeak_usd']:.5f}~${s['peak_usd']:.5f}"
        )
        if s['missing_usage']:
            print(f"  WARNING: {s['missing_usage']} AI responses missing usage_metadata")
