"""Plot the selected pair of real runs. All x coordinates use server monotonic time."""
import argparse
import csv
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

def plot(pair):
    fig, ax = plt.subplots(figsize=(11,5.6))
    colors = ['#116BA1','#C34F22']
    summaries = []
    responses = []
    handles = []
    for rule,label,color,style in zip(['throughputRule','bolaRule'],['ThroughputRule','BolaRule'],colors,['-','--']):
        folder = pair/rule
        meta = json.loads((folder/'run.json').read_text())
        with (folder/'requests.csv').open() as file:
            rows = list(csv.DictReader(file))
        x = [float(r['time_s']) for r in rows]
        y = [float(r['bitrate_mbps']) for r in rows]
        for a,b in meta['pulses']:
            before = [rate for t,rate in zip(x,y) if t < a][-1]
            during = [(t,rate) for t,rate in zip(x,y) if a <= t < b]
            first = next((t for t,rate in during if rate < before),None)
            next_drop = next((start for start,_ in meta['pulses'] if start > a),float('inf'))
            lower = next((t for t,rate in zip(x,y) if a <= t < next_drop and rate < before),None)
            responses.append([label,a,b,before,len(during),
                              round(first-a,3) if first is not None else '',
                              round(lower-a,3) if lower is not None else '',
                              'lower than pre-drop level' if first is not None
                              else 'no lower request during pulse'])
        ax.step(x,y,where='post',color=color,linestyle=style,linewidth=2.6)
        ax.plot(x,y,linestyle='none',marker='o' if style=='-' else 'x',ms=3.8,color=color)
        handles.append(Line2D([],[],color=color,linestyle=style,linewidth=2.6,label=label))
        summaries.append(f"{label}: {meta['stalls_s']:.2f} s")
    for a,b in meta['pulses']:
        ax.axvspan(a,b,color='#DBE2EA',alpha=.9,zorder=0)
    ax.legend(handles=handles,loc='lower right',framealpha=.94)
    ax.set(xlabel='Seconds since first video segment request',ylabel='Requested video bitrate (Mbps)',
           ylim=(0,3.38),yticks=[.35,.75,1.5,3])
    ax.spines[['right','top']].set_visible(False)
    ax.grid(axis='y',alpha=.18)
    fig.subplots_adjust(left=.095,right=.975,top=.78,bottom=.23)
    fig.text(.095,.91,'Video bitrate during three bandwidth drops',fontsize=22,weight='bold')
    fig.text(.095,.835,'Shaded: server cap drops from 6.0 to 0.65 Mbps for 8 s   |   Markers: segment requests',fontsize=11)
    fig.text(.095,.068,'Rebuffering after startup   •   '+'     |     '.join(summaries),fontsize=12,weight='bold')
    ax.set_xlim(left=0)
    fig.savefig(pair/'abr-pilot.png',dpi=190,facecolor='white')
    plt.close(fig)
    with (pair/'pulse-response.csv').open('w',newline='') as file:
        writer = csv.writer(file)
        writer.writerow(['rule','start_s','end_s','pre_drop_mbps','requests_during',
                         'lower_request_within_drop_s','lower_request_before_next_drop_s','observation'])
        writer.writerows(responses)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('pair',type=Path)
    plot(parser.parse_args().pair)
