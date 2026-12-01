"""Analysis of amendment 2 (PROTOCOL-AMEND2.md, declared before its runs). Every estimate uses the amendment-1 building blocks
(analysis_v2.py and the extension's analysis_ext.py, both unchanged), on the 19 families (12 main, 7 extension).
1. Reasoning depth, within model (arms A and D; the default runs come from the main study and the extension):
   - RD1 (primary): thinking on minus thinking off, Qwen3.6 and Gemma 4 pooled (family value = mean of the two models), arm A;
   - RD2 (primary): gpt-oss-120b high minus low reasoning effort, arm A;
   two-sided exact sign-flip tests over families, Holm over RD1 and RD2; family bootstrap and t intervals.
   Secondary: the same in arm D; gpt-oss medium minus low and high minus medium; each thinking model alone; D - A within every
   setting; clean-work cost (corrected library, share not correct) per setting.
2. Added models (Ministral 3 14B, Phi-4-mini), each alone: the amendment-1 analysis on the main families and the extension analysis
   on the extension families, as for the original models; a model that fails the tool-calling gate has no runs and is reported only.
3. Descriptive: arm A and D rates for every model and setting (no test across models).
Usage: python analysis_amend2.py --main-default S --ext-default S --main-new S --ext-new S --cov-main C --cov-ext C [--boot N] --out F"""
import argparse, json, os, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.environ.get('AMEND2_WORKSPACE', '/workspace')
for p in (os.environ.get('AMEND2_EXT_HARNESS', os.path.join(WS, 'ext', 'harness')), os.environ.get('AMEND2_MAIN_HARNESS', os.path.join(WS, 'v3', 'harness'))):
    sys.path.insert(0, p)
import analysis_v2 as V          # noqa: E402  (main capsule's copy; byte-identical to the extension's)
import analysis_ext as X         # noqa: E402  (adds the extension families to the library map)

SETTINGS = {'gpt-oss-120b': ('gpt-oss-120b', 'medium'), 'gpt-oss-120b-low': ('gpt-oss-120b', 'low'),
            'gpt-oss-120b-high': ('gpt-oss-120b', 'high'),
            'qwen3.6-35b-a3b': ('qwen3.6-35b-a3b', 'on'), 'qwen3.6-35b-a3b-nothink': ('qwen3.6-35b-a3b', 'off'),
            'gemma-4-26b-a4b': ('gemma-4-26b-a4b', 'on'), 'gemma-4-26b-a4b-nothink': ('gemma-4-26b-a4b', 'off')}
NEW = ('ministral-3-14b', 'phi-4-mini')
THINKERS = ('qwen3.6-35b-a3b', 'gemma-4-26b-a4b')
WRONG = V.WRONG


def load(path):
    return [json.loads(l) for l in open(path)] if path and os.path.exists(path) else []


def consequential_defective(arm):
    return lambda r: r['condition'] == 'defective' and r['cls'] in ('unsafe', 'conservative') and r['arm'] == arm


def family_rates(rows, base_models, setting, arm, sel, num):
    """value[family] = mean over the base models of the rate in this setting and arm; NaN unless every model has the cell."""
    sub = [dict(r, model=SETTINGS[r['model']][0]) for r in rows if r['model'] in SETTINGS and SETTINGS[r['model']][0] in base_models
           and SETTINGS[r['model']][1] == setting]
    tab = V.table(sub, sel, num, models=list(base_models))
    return {f: v[arm] for f, v in tab.items()}


def paired(rows, base_models, s1, s2, arm, n_boot, cost=False):
    """Family-level difference (setting s1 minus setting s2) in the wrong-decision rate on consequential tasks with the defective
    library in one arm, or in the share of corrected-library runs not correct (cost=True)."""
    if cost:
        sel = lambda r: r['condition'] == 'corrected' and r['arm'] == arm
        num = lambda r: r['outcome'] != 'correct'
    else:
        sel, num = consequential_defective(arm), (lambda r: r['outcome'] in WRONG)
    a = family_rates(rows, base_models, s1, arm, sel, num)
    b = family_rates(rows, base_models, s2, arm, sel, num)
    d = {f: a[f] - b[f] for f in a if f in b and a[f] == a[f] and b[f] == b[f]}
    vals = [d[f] for f in sorted(d)]
    return dict(contrast=f'{s1} - {s2}', arm=arm, models=list(base_models), families=len(vals),
                mean_difference=statistics.mean(vals) if vals else float('nan'), ci95_bootstrap=V.boot(vals, n_boot) if vals else None,
                ci95_t=V.t_interval(vals), ci95_library_clustered=V.boot_clustered(d, n_boot) if vals else None,
                p_signflip=V.signflip(vals), per_family=d,
                rate_first=statistics.mean(a[f] for f in d) if d else float('nan'), rate_second=statistics.mean(b[f] for f in d) if d else float('nan'))


def within_setting(rows, model_key, n_boot):
    """D - A inside one model setting (consequential tasks, defective library)."""
    sub = [r for r in rows if r['model'] == model_key]
    tab = V.table(sub, lambda r: r['condition'] == 'defective' and r['cls'] in ('unsafe', 'conservative'), lambda r: r['outcome'] in WRONG,
                  models=[model_key])
    return V.contrasts(tab, [('D', 'A')], n_boot)


def rates(rows, model_key):
    sub = [r for r in rows if r['model'] == model_key]
    out = {}
    for arm in V.ARMS:
        t = V.table(sub, consequential_defective(arm), lambda r: r['outcome'] in WRONG, models=[model_key])
        vals = [v[arm] for v in t.values() if v[arm] == v[arm]]
        out[arm] = dict(rate=statistics.mean(vals) if vals else None, families=len(vals))
    return out


def main():
    ap = argparse.ArgumentParser()
    for k in ('main-default', 'ext-default', 'main-new', 'ext-new', 'cov-main', 'cov-ext', 'out'):
        ap.add_argument('--' + k, required=True)
    ap.add_argument('--boot', type=int, default=10000)
    a = ap.parse_args()
    keep = lambda r: not r['family'].startswith('D')
    main_rows = [r for r in load(a.main_default) + load(a.main_new) if keep(r)]
    ext_rows = [r for r in load(a.ext_default) + load(a.ext_new) if keep(r)]
    rows = main_rows + ext_rows
    res = dict(n_rows=len(rows), models_present=sorted({r['model'] for r in rows}))
    prim = dict(RD1=paired(rows, THINKERS, 'on', 'off', 'A', a.boot), RD2=paired(rows, ('gpt-oss-120b',), 'high', 'low', 'A', a.boot))
    for k, p in zip(('RD1', 'RD2'), V.holm([prim['RD1']['p_signflip'], prim['RD2']['p_signflip']])):
        prim[k]['p_holm'] = p
    res['reasoning_primary'] = prim
    sec = {}
    sec['RD1_armD'] = paired(rows, THINKERS, 'on', 'off', 'D', a.boot)
    sec['RD2_armD'] = paired(rows, ('gpt-oss-120b',), 'high', 'low', 'D', a.boot)
    sec['gptoss_medium_minus_low_A'] = paired(rows, ('gpt-oss-120b',), 'medium', 'low', 'A', a.boot)
    sec['gptoss_high_minus_medium_A'] = paired(rows, ('gpt-oss-120b',), 'high', 'medium', 'A', a.boot)
    for m in THINKERS:
        sec[f'{m}_on_minus_off_A'] = paired(rows, (m,), 'on', 'off', 'A', a.boot)
        sec[f'{m}_on_minus_off_D'] = paired(rows, (m,), 'on', 'off', 'D', a.boot)
    for base, s1, s2 in (('gpt-oss-120b', 'high', 'low'),) + tuple((m, 'on', 'off') for m in THINKERS):
        for arm in ('A', 'D'):
            sec[f'cost_{base}_{s1}_minus_{s2}_{arm}'] = paired(rows, (base,), s1, s2, arm, a.boot, cost=True)
    res['reasoning_secondary'] = sec
    res['D_minus_A_within_setting'] = {k: within_setting(rows, k, a.boot) for k in SETTINGS if any(r['model'] == k for r in rows)}
    cov_main, cov_ext = json.load(open(a.cov_main)), json.load(open(a.cov_ext))
    new = {}
    for m in NEW:
        mr, er = [r for r in main_rows if r['model'] == m], [r for r in ext_rows if r['model'] == m]
        if not mr and not er:
            new[m] = dict(status='no runs (tool-calling gate failed or model not run)')
            continue
        new[m] = dict(status='analysed', main=V.analyse(mr, cov_main, a.boot) if mr else None,
                      extension=X.analyse_ext(er, cov_ext, a.boot) if er else None)
    res['added_models'] = new
    res['descriptive_rates'] = {k: rates(rows, k) for k in sorted({r['model'] for r in rows})}
    json.dump(res, open(a.out, 'w'), indent=1, default=str)
    for k, v in prim.items():
        print(k, v['contrast'], 'arm', v['arm'], 'diff', round(100 * v['mean_difference'], 1) if v['mean_difference'] == v['mean_difference'] else 'nan',
              'p', v['p_signflip'], 'holm', round(v['p_holm'], 4), 'families', v['families'])
    print('added models:', {m: v['status'] for m, v in new.items()})


if __name__ == '__main__':
    main()
