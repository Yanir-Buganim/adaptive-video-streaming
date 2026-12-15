"""Summarize paired trials without treating repeated pulses as independent runs."""
import csv
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

RULES = ['throughputRule','bolaRule']
LABELS = ['ThroughputRule','BolaRule']
METRICS = [('bitrate_mbps','Average video bitrate','Mbps'),
           ('switches_per_min','Quality switches','per minute'),
           ('rebuffer_s','Rebuffering','seconds'),
           ('startup_s','Startup','seconds')]

def export(path, rows):
    with path.open('w',newline='') as file:
        writer = csv.DictWriter(file,fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

def read_csv(path):
    with path.open() as file:
        return list(csv.DictReader(file))

def summarize(output, pairs):
    traces = {r:[] for r in RULES}
    all_runs, all_pulses, aggregate = [], [], []
    for n in range(1,pairs+1):
        parent = output/f'pair-{n:02d}'
        for rule in RULES:
            folder = parent/rule
            requests = read_csv(folder/'requests.csv')
            ts = np.array([float(row['time_s']) for row in requests])
            ts[0] = 0
            rates = np.array([float(row['bitrate_mbps']) for row in requests])
            traces[rule].append((ts,rates))
            meta = json.loads((folder/'run.json').read_text())
            player = json.loads((folder/'player.json').read_text())
            startup = next(e['t'] for e in player['events'] if e['name']=='playing')-player['initialized']
            switches = int(np.count_nonzero(np.diff(rates)))
            all_runs.append(dict(pair=n,rule=rule,bitrate_mbps=float(rates.mean()),
                                 switches=switches,switches_per_min=switches/1.5,
                                 rebuffer_s=meta['stalls_s'],startup_s=startup))
        for row in read_csv(parent/'pulse-response.csv'):
            all_pulses.append(dict(pair=n,**row))
    export(output/'runs.csv',all_runs)
    export(output/'pulses.csv',all_pulses)
    pulse_summary=[]
    for label in LABELS:
        for start in sorted({int(row['start_s']) for row in all_pulses}):
            matching=[row for row in all_pulses if row['rule']==label and int(row['start_s'])==start]
            for field in ['lower_request_within_drop_s','lower_request_before_next_drop_s']:
                values=[float(row[field]) for row in matching if row[field]!='']
                pulse_summary.append(dict(rule=label,pulse_start_s=start,window=field,runs=len(matching),
                                          downshift=len(values),no_downshift=len(matching)-len(values),
                                          median_latency_among_downshifts_s=np.median(values) if values else ''))
    export(output/'pulse-summary.csv',pulse_summary)
    for rule in RULES:
        for metric,_,_ in METRICS:
            values=[x[metric] for x in all_runs if x['rule']==rule]
            aggregate.append(dict(rule=rule,metric=metric,n=len(values),mean=np.mean(values),
                                  median=np.median(values),sample_sd=np.std(values,ddof=1) if pairs>1 else ''))
    export(output/'summary.csv',aggregate)
    colors=['#176493','#C45126']
    fig,ax=plt.subplots(figsize=(10,5))
    end=min(t[-1] for group in traces.values() for t,_ in group)
    grid=np.arange(0,end,0.2)
    for rule,label,color,style in zip(RULES,LABELS,colors,['-','--']):
        values=np.array([r[np.searchsorted(t,grid,side='right')-1] for t,r in traces[rule]])
        q1,median,q3=np.percentile(values,[25,50,75],axis=0)
        ax.fill_between(grid,q1,q3,step='post',color=color,alpha=.15)
        ax.step(grid,median,where='post',label=label,color=color,ls=style,lw=2.4)
    for a,b in meta['pulses']:
        ax.axvspan(a,b,color='#CBD4E0',alpha=.4,zorder=0)
    ax.set(xlim=(0,end),ylim=(0,3.35),yticks=[.35,.75,1.5,3],xlabel='Seconds since first video request',ylabel='Requested video bitrate (Mbps)')
    ax.legend(loc='lower right')
    ax.spines[['right','top']].set_visible(False)
    fig.suptitle('Video bitrate across three bandwidth drops',fontsize=19,weight='bold')
    ax.set_title(f'{pairs} runs per rule  |  Line: median  |  Color band: middle 50%  |  Gray: 0.65 Mbps cap',fontsize=10)
    fig.tight_layout()
    fig.savefig(output/'bitrate-timeline.png',dpi=200); plt.close(fig)
    fig,axes=plt.subplots(1,4,figsize=(12.2,4.6))
    for ax,(key,title,unit) in zip(axes,METRICS):
        matrix=np.array([[row[key] for row in all_runs if row['rule']==rule] for rule in RULES])
        for pair in matrix.T:
            ax.plot([0,1],pair,color='#b1b9c1',alpha=.6,lw=1)
        for i,color in enumerate(colors):
            ax.scatter(np.full(pairs,i),matrix[i],color=color,s=24)
            ax.plot([i-.11,i+.11],[matrix[i].mean()]*2,color='#172333',lw=3)
        ax.set(xlim=(-.28,1.28),xticks=[0,1],xticklabels=['Throughput','BOLA'],ylabel=unit,title=title)
        ax.set_ylim(bottom=-max(.015,float(matrix.max())*.04))
        ax.spines[['right','top']].set_visible(False)
    fig.suptitle(f'Playback metrics across {pairs} paired trials',fontsize=19,weight='bold')
    fig.text(.5,.90,'Each gray line connects a pair of runs. Black bars show means.',ha='center')
    fig.tight_layout(rect=(0,0,1,.87))
    fig.savefig(output/'playback-metrics.png',dpi=200); plt.close(fig)
    print('Saved results to',output,flush=True)
