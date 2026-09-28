"""Draws one figure per experiment from backend/experiment_results/ (results.json + measurements).

    python ml/plot_experiments.py

Experiments without data (status not_ready) get no figure rather than an empty one.
"""
import json
import os
from collections import defaultdict

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, 'backend', 'experiment_results')
MEAS = os.path.join(RES, 'measurements')
FIG = os.path.join(RES, 'figures')
C1, C2, C3 = '#2a6fdb', '#e07a1f', '#2a9d6f'
plt.rcParams.update({'figure.dpi': 130, 'axes.spines.top': False, 'axes.spines.right': False, 'font.size': 9})


def rows(name):
    path = os.path.join(MEAS, f'{name}.json')
    return json.load(open(path, encoding='utf-8'))['rows'] if os.path.exists(path) else []


def save(fig, no, slug, results):
    status = results.get(no, {}).get('data_source', '')
    fig.text(0.99, 0.005, f'data: {status}', ha='right', va='bottom', fontsize=7, color='#666')
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, f'exp{no:02d}_{slug}.png'))
    plt.close(fig)


def confusion(ax, y_true, y_pred, labels, title):
    m = np.zeros((len(labels), len(labels)), int)
    for t, p in zip(y_true, y_pred):
        m[labels.index(t), labels.index(p)] += 1
    ax.imshow(m / np.maximum(m.sum(1, keepdims=True), 1), cmap='Blues', vmin=0, vmax=1)
    for i in range(len(labels)):
        for j in range(len(labels)):
            ax.text(j, i, m[i, j], ha='center', va='center', color='white' if m[i, j] > m[i].sum() / 2 else 'black')
    ax.set_xticks(range(len(labels)), labels, rotation=20)
    ax.set_yticks(range(len(labels)), labels)
    ax.set_xlabel('predicted')
    ax.set_ylabel('actual')
    ax.set_title(title)


def exp1(r, res):
    labels = ['background', 'glass_break', 'screaming']
    fig, axes = plt.subplots(1, 2, figsize=(9, 4))
    confusion(axes[0], [x['y_true'] for x in r], [x['y_pred'] for x in r], labels, 'Retrained MobileNetV2 (shipped)')
    b = [x for x in r if 'baseline_y_pred' in x]
    if b:
        confusion(axes[1], [x['y_true'] for x in b], [x['baseline_y_pred'] for x in b], labels, 'Previously bundled model')
    fig.suptitle(f'Exp 1 · Distress sound detection · {len(r)} held-out windows')
    save(fig, 1, 'confusion_matrix', res)


def exp2(r, res):
    order = ['continuous_walk', 'short_break', 'long_meal_break', 'incapacitated_stop', 'stationary_all_day']
    dev = defaultdict(int); fix = defaultdict(int); n = defaultdict(int)
    for x in r:
        n[x['scenario']] += 1; dev[x['scenario']] += x['predicted_anomaly']; fix[x['scenario']] += x['fixed_threshold_anomaly']
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    xs = np.arange(len(order))
    axes[0].bar(xs - 0.2, [dev[s] / n[s] for s in order], 0.4, label='On-device adaptive detector', color=C1)
    axes[0].bar(xs + 0.2, [fix[s] / n[s] for s in order], 0.4, label='Backend fixed 5-min rule', color=C2)
    axes[0].set_xticks(xs, [s.replace('_', '\n') for s in order])
    axes[0].set_ylabel('fraction of tracks flagged'); axes[0].set_ylim(0, 1.05); axes[0].legend(fontsize=7)
    axes[0].set_title('Flag rate by scenario (only "incapacitated" is a true anomaly)')
    fp = [x for x in r if not x['actual_anomaly'] and x['stop_minutes'] > 0]
    axes[1].scatter([x['stop_minutes'] for x in fp], [x['risk_score'] for x in fp], c=[C2 if x['predicted_anomaly'] else '#bbb' for x in fp], s=12)
    mins = np.linspace(0, 100, 50)
    axes[1].plot(20 - 12 * mins / 100, mins, color=C1, label='allowed stop (min) vs risk')
    axes[1].set_xlabel('normal break length (min)'); axes[1].set_ylabel('zone risk'); axes[1].legend(fontsize=7)
    axes[1].set_title('Normal breaks: orange = false alarm')
    fig.suptitle(f'Exp 2 · GPS abnormal-stoppage detection · {len(r)} simulated tracks')
    save(fig, 2, 'gps_detection', res)


def exp3(r, res):
    r = [x for x in r if 'predicted_risk' in x]
    if not r:
        return
    fig, ax = plt.subplots(figsize=(9, 4))
    names = [x['place'] for x in r]
    comp = {k: [x[f'{k}_component'] or 0 for x in r] for k in ('weather', 'news', 'historical')}
    ax.bar(names, [x['predicted_risk'] for x in r], color=C1, label='combined risk score')
    ax.plot(names, comp['weather'], 'o', color=C2, label='weather component')
    ax.plot(names, comp['news'], 's', color=C3, label='news component')
    ax2 = ax.twinx(); ax2.plot(names, [x['adaptive_threshold'] for x in r], 'k--', lw=1, label='audio threshold'); ax2.set_ylim(0.3, 0.8); ax2.set_ylabel('adaptive threshold')
    ax.set_ylabel('risk (0-100)'); ax.tick_params(axis='x', rotation=35); ax.legend(fontsize=7, loc='upper left'); ax2.legend(fontsize=7, loc='upper right')
    ax.set_title('Exp 3 · Live environmental risk scores (no ground truth → accuracy not computed)')
    save(fig, 3, 'risk_scores', res)


def exp4(r, res):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    risks = sorted({x['risk_score'] for x in r})
    stats = {}
    for risk in risks:
        sub = [x for x in r if x['risk_score'] == risk]
        for key in ('predicted_trigger', 'rule_engine_trigger'):
            tp = sum(x['actual_trigger'] and x[key] for x in sub); fp = sum(not x['actual_trigger'] and x[key] for x in sub)
            pos = sum(x['actual_trigger'] for x in sub); neg = len(sub) - pos
            stats[(risk, key)] = (tp / max(pos, 1), fp / max(neg, 1), tp / max(tp + fp, 1))
    xs = np.arange(len(risks))
    for i, (key, lab, c) in enumerate([('predicted_trigger', '2-of-3 adaptive', C1), ('rule_engine_trigger', 'single window ≥0.65', C2)]):
        axes[0].bar(xs + (i - 0.5) * 0.35, [stats[(k, key)][0] for k in risks], 0.35, color=c, label=f'{lab} recall')
        axes[1].bar(xs + (i - 0.5) * 0.35, [stats[(k, key)][1] for k in risks], 0.35, color=c, label=f'{lab} false-trigger rate')
    for ax, t in zip(axes, ('Distress clips correctly escalated', 'Background clips wrongly escalated')):
        ax.set_xticks(xs, [f'risk {int(k)}' for k in risks]); ax.set_ylim(0, 1.05); ax.legend(fontsize=7); ax.set_title(t)
    fig.suptitle(f'Exp 4 · Emergency decision engine · {len(r) // max(len(risks), 1)} test clips × {len(risks)} risk levels')
    save(fig, 4, 'decision_matrix', res)


def delivery(no, slug, r, title, res, compare=None):
    ok = [x for x in r if x.get('success') and x.get('delay_ms') is not None]
    if not r:
        return
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    d = sorted(x['delay_ms'] for x in ok)
    axes[0].plot(d, np.arange(1, len(d) + 1) / len(d), color=C1, label=title.split('·')[1].strip())
    if compare:
        cd = sorted(x['delay_ms'] for x in compare if x.get('success') and x.get('delay_ms') is not None)
        axes[0].plot(cd, np.arange(1, len(cd) + 1) / max(len(cd), 1), color=C2, label='Internet tier (exp 5)')
    axes[0].set_xlabel('delay (ms)'); axes[0].set_ylabel('CDF'); axes[0].legend(fontsize=7); axes[0].set_title('Delivery delay')
    axes[1].bar(['delivered', 'failed'], [len(ok), len(r) - len(ok)], color=[C3, C2]); axes[1].set_title(f'Success {len(ok)}/{len(r)}')
    fig.suptitle(title)
    save(fig, no, slug, res)


def exp7(r, res):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    bins = [0.05, 0.1, 0.15, 0.2, 0.25, 0.3]
    mesh, sms, centers = [], [], []
    for lo, hi in zip(bins[:-1], bins[1:]):
        sub = [x for x in r if lo <= x['coverage_fraction'] < hi]
        if sub:
            mesh.append(np.mean([x['success'] for x in sub])); sms.append(np.mean([x['baseline_success'] for x in sub])); centers.append(f'{int(lo*100)}-{int(hi*100)}%')
    xs = np.arange(len(centers))
    axes[0].bar(xs - 0.2, mesh, 0.4, color=C1, label='Mesh relay (A* next hop)'); axes[0].bar(xs + 0.2, sms, 0.4, color=C2, label='SMS only')
    axes[0].set_xticks(xs, centers); axes[0].set_xlabel('phones with signal'); axes[0].set_ylabel('delivery rate'); axes[0].legend(fontsize=7)
    hops = [x['hops'] for x in r if x['success']]
    axes[1].hist(hops, bins=range(0, max(hops) + 2), color=C1, align='left'); axes[1].set_xlabel('relay hops'); axes[1].set_title('Hops for delivered packets')
    fig.suptitle(f'Exp 7 · Mesh communication · {len(r)} simulated trail deployments')
    save(fig, 7, 'mesh_comparison', res)


def exp8(r, res):
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    ops = defaultdict(list)
    for x in r:
        if 'response_time_ms' in x:
            ops[x['operation']].append(x['response_time_ms'])
    axes[0].boxplot(list(ops.values()), tick_labels=[k.split(' (')[0] for k in ops], showfliers=False)
    axes[0].set_ylabel('response time (ms)'); axes[0].set_title('Authentication latency')
    tp = [x for x in r if 'throughput_rps' in x]
    axes[1].plot([x['concurrency'] for x in tp], [x['throughput_rps'] for x in tp], 'o-', color=C1)
    axes[1].set_xlabel('concurrent clients'); axes[1].set_ylabel('requests / s'); axes[1].set_title('Authenticated throughput')
    fig.suptitle('Exp 8 · Secure authentication (JWT + argon2)')
    save(fig, 8, 'auth_performance', res)


def exp10(r, res):
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    axes[0].hist([x['feature_ms'] for x in r], bins=30, alpha=0.7, color=C2, label='log-mel features')
    axes[0].hist([x['model_ms'] for x in r], bins=30, alpha=0.7, color=C1, label='TFLite model')
    axes[0].set_xlabel('ms per 2.1 s window'); axes[0].legend(fontsize=7); axes[0].set_title('Inference time')
    axes[1].plot([x['ram_mb'] for x in r], color=C3); axes[1].set_ylabel('process RSS (MB)'); axes[1].set_xlabel('window #'); axes[1].set_title('Memory')
    fig.suptitle('Exp 10 · Edge AI pipeline timing (desktop CPU, not a phone)')
    save(fig, 10, 'edge_performance', res)


def exp11(res):
    m = res.get(11, {}).get('summary_metrics', {})
    if not m:
        return
    fig, ax = plt.subplots(figsize=(7, 3.6))
    keys = ['mean_battery_start_pct', 'mean_battery_end_pct']
    ax.bar(['battery at start', 'battery at end'], [m[k] for k in keys], color=[C1, C2])
    ax.set_ylabel('battery %'); ax.set_ylim(0, 100)
    ax.set_title(f"Exp 11 · Battery (phone sessions, mean {m['mean_duration_hours']*60:.1f} min) · drain {m['mean_battery_drain_pct_per_hour']:.1f} %/h")
    ax.text(0.5, 0.5, 'Sessions too short (and one charging)\nfor a reliable drain rate', transform=ax.transAxes, ha='center', color='#a33')
    save(fig, 11, 'battery', res)


def exp12(r, res):
    if not r:
        return
    fig, ax = plt.subplots(figsize=(9, 4))
    xs = np.arange(len(r))
    ax.bar(xs, [x['detection_latency_ms'] / 1000 for x in r], color=C1, label='on-device detection')
    ax.bar(xs, [x['delivery_ms'] / 1000 for x in r], bottom=[x['detection_latency_ms'] / 1000 for x in r], color=C2, label='delivery to server')
    ax.set_xlabel('distress clip'); ax.set_ylabel('seconds from sound onset'); ax.legend(fontsize=7)
    ax.set_title(f'Exp 12 · End-to-end response timeline · {len(r)} clips (excl. 15 s cancel window)')
    save(fig, 12, 'timeline', res)


def exp14(r, res):
    fig, ax = plt.subplots(figsize=(7, 4))
    c = [x['concurrency'] for x in r]
    ax.plot(c, [x['latency_ms'] for x in r], 'o-', color=C1, label='mean latency'); ax.plot(c, [x['p95_latency_ms'] for x in r], 's--', color=C1, alpha=0.6, label='p95 latency')
    ax.set_xlabel('concurrent clients'); ax.set_ylabel('latency (ms)')
    ax2 = ax.twinx(); ax2.plot(c, [x['throughput_rps'] for x in r], '^-', color=C2, label='throughput'); ax2.set_ylabel('requests / s')
    ax.legend(loc='upper left', fontsize=7); ax2.legend(loc='lower right', fontsize=7)
    ax.set_title('Exp 14 · Scalability (single uvicorn worker, MongoDB Atlas)')
    save(fig, 14, 'scalability', res)


def exp15(results):
    fig, ax = plt.subplots(figsize=(11, 5.5)); ax.axis('off')
    cells = []
    for no in range(1, 16):
        e = results.get(no, {})
        m = e.get('summary_metrics', {})
        keys = [k for k in ('accuracy', 'positive_recall', 'positive_precision', 'macro_f1', 'false_alarm_rate', 'delivery_success_rate', 'mean_delay_ms',
                            'mean_response_time_ms', 'mean_throughput_rps', 'mean_inference_ms', 'mean_battery_drain_pct_per_hour', 'mean_duration_hours',
                            'mean_total_response_ms', 'mean_latency_ms', 'completed_experiment_count') if k in m][:3]
        text = ', '.join(f'{k} = {round(m[k], 3)}' for k in keys) if keys else (e.get('notes') or '')[:70]
        cells.append([no, e.get('name', ''), e.get('status', ''), e.get('data_source', ''), text])
    t = ax.table(cellText=cells, colLabels=['#', 'Experiment', 'Status', 'Data', 'Headline metric'], loc='center', cellLoc='left', colWidths=[0.04, 0.22, 0.09, 0.14, 0.51])
    t.auto_set_font_size(False); t.set_fontsize(7.5); t.scale(1, 1.35)
    for (row, col), cell in t.get_celld().items():
        if row > 0 and col == 2:
            cell.set_facecolor('#dff3e8' if cells[row - 1][2] == 'completed' else '#fbe3d6')
    ax.set_title('Exp 15 · Overall system — all experiments')
    save(fig, 15, 'final_comparison', results)


def main():
    os.makedirs(FIG, exist_ok=True)
    results = {e['experiment_no']: e for e in json.load(open(os.path.join(RES, 'results.json'), encoding='utf-8'))['experiments']}
    for f in os.listdir(FIG):
        if f.endswith('.png'):
            os.remove(os.path.join(FIG, f))
    r5 = rows('exp05')
    plots = {1: lambda: exp1(rows('exp01'), results), 2: lambda: exp2(rows('exp02'), results), 3: lambda: exp3(rows('exp03'), results),
             4: lambda: exp4(rows('exp04'), results), 5: lambda: delivery(5, 'internet_delivery', r5, 'Exp 5 · Internet alerts', results),
             6: lambda: delivery(6, 'sms_gateway', rows('exp06'), 'Exp 6 · SMS gateway leg (carrier not measured)', results, compare=r5),
             7: lambda: exp7(rows('exp07'), results), 8: lambda: exp8(rows('exp08'), results), 10: lambda: exp10(rows('exp10'), results),
             11: lambda: exp11(results), 12: lambda: exp12(rows('exp12'), results), 14: lambda: exp14(rows('exp14'), results), 15: lambda: exp15(results)}
    for no, draw in plots.items():
        if no != 15 and results.get(no, {}).get('status') != 'completed' and no != 3:
            print(f'exp {no}: no data, no figure'); continue
        draw()
    print('figures:', sorted(os.listdir(FIG)))


if __name__ == '__main__':
    main()
