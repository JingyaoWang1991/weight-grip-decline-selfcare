"""Publication figures. All numerical inputs are frozen analysis outputs, never hand-entered effects."""
from pathlib import Path
import json,hashlib,datetime
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image
from matplotlib.patches import FancyBboxPatch,Patch
from matplotlib.lines import Line2D
from matplotlib.colors import LinearSegmentedColormap,TwoSlopeNorm,to_rgba
ROOT=Path(__file__).resolve().parent;REPO=ROOT.parents[1];DATA=REPO/'results'/'figure_inputs';OUTPUT=REPO/'results'/'figure_source_data'
FROZEN=DATA/'v4_clinical_manuscript';BASE=DATA/'v3_clinical_rebuild';EXT=BASE/'09_item_ADL_exploration';RES=EXT/'04_results';NEW=FROZEN/'02_analysis'
STYLE=json.loads((ROOT/'style.json').read_text());LABEL=STYLE['cohort_labels'];COLOR=STYLE['cohort_colors'];EC=STYLE['endpoint_colors'];GC=STYLE['group_colors'];INK=STYLE['ink'];MUTED=STYLE['muted'];GRID=STYLE['grid'];POOL=STYLE['pooled_label']
ITEMS=['bathing','dressing','eating','transferring','toileting'];TASKS=['Bathing','Dressing','Eating','Getting in/out\nof bed','Toileting'];GROUPS=['Stable_preserved','Loss_preserved','Stable_decline','Loss_decline','Gain_preserved','Gain_decline'];GL=['Stable weight /\npreserved grip','Weight loss\nonly','Grip decline\nonly','Dual\ndecline','Weight gain /\npreserved grip','Weight gain /\ngrip decline'];SHORT=['Stable / preserved','Weight loss only','Grip decline only','Dual decline'];PKEY=['P1_grip_vs_weight','P2_dual_vs_weight','P3_good_dual_vs_stable'];PTITLES=['Grip vs weight','Dual vs weight','Dual vs stable\n(good health)']
plt.rcParams.update({'font.family':'Arial','font.size':8,'axes.labelsize':8,'axes.titlesize':9,'xtick.labelsize':8,'ytick.labelsize':8,'axes.edgecolor':INK,'axes.labelcolor':INK,'text.color':INK,'xtick.color':INK,'ytick.color':INK,'axes.spines.top':False,'axes.spines.right':False,'axes.linewidth':.65,'xtick.major.width':.65,'ytick.major.width':.65,'lines.linewidth':1.1,'pdf.fonttype':42,'ps.fonttype':42,'svg.fonttype':'none','savefig.facecolor':'white'})
W=180/25.4
for x in ['publication','preview','qa']:(ROOT/x).mkdir(exist_ok=True)
OUTPUT.mkdir(parents=True,exist_ok=True)
inputs={};outputs={}
def read(p):
    inputs[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest();return pd.read_csv(p)
def panel(ax,letter,title):
    ax.text(0,1.09,letter.lower(),transform=ax.transAxes,fontweight='bold',fontsize=11,va='bottom')
    ax.annotate(title,(0,1.09),xycoords='axes fraction',xytext=(16,0),textcoords='offset points',fontsize=9,va='bottom')
def clean(ax,x=True):
    ax.spines[['top','right']].set_visible(False)
    if x:ax.grid(axis='x',color=GRID,lw=.6);ax.set_axisbelow(True)
contrast_checks=[]
SEQ=LinearSegmentedColormap.from_list('clinical_blue',['#F2FAFF','#9CDAF0','#2EAFD0','#0072B2','#004A78'])
def luminance(c):
    c=np.asarray(to_rgba(c)[:3]);c=np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
    return float(c @ np.array([.2126,.7152,.0722]))
def text_color(background):
    lum=luminance(background);candidates=['black','white'];ratios=[(max(luminance(c),lum)+.05)/(min(luminance(c),lum)+.05) for c in candidates]
    idx=int(np.argmax(ratios));assert ratios[idx]>=4.5,(background,ratios)
    contrast_checks.append(dict(background=list(to_rgba(background)),foreground=candidates[idx],contrast=ratios[idx]))
    return candidates[idx]
def country_ticks(ax,sources):
    ax.tick_params(axis='y',pad=12)
    for j,(tick,source) in enumerate(zip(ax.get_yticklabels(),sources)):
        tick.set_color(INK);tick.set_fontweight('bold')
        ax.plot([-.025,-.025],[j-.20,j+.20],transform=ax.get_yaxis_transform(),color=COLOR[source],lw=2.7,clip_on=False)
def country_title(ax,source,label=None,fontsize=8,pad=12):
    ax.set_title(label or LABEL[source],color=INK,weight='bold',fontsize=fontsize,pad=pad)
    ax.plot([.36,.64],[1.025,1.025],transform=ax.transAxes,color=COLOR[source],lw=2.6,clip_on=False)

def save(fig,name):
    for ext in ['pdf','svg']:
        p=ROOT/'publication'/f'{name}.{ext}';fig.savefig(p);outputs[str(p.relative_to(ROOT))]={'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
    p=ROOT/'publication'/f'{name}.tiff';fig.set_dpi(600);fig.canvas.draw();pixels=np.asarray(fig.canvas.buffer_rgba())[:,:,:3];Image.fromarray(pixels).save(p,compression='tiff_lzw',dpi=(600,600));assert p.stat().st_size<10_000_000,(name,p.stat().st_size)
    outputs[str(p.relative_to(ROOT))]={'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
    p=ROOT/'preview'/f'{name}.png';fig.savefig(p,dpi=220);outputs[str(p.relative_to(ROOT))]={'bytes':p.stat().st_size}
    plt.close(fig)
def rowsource(df,name):
    df.to_csv(OUTPUT/f'{name}.csv',index=False)
def primary():return read(RES/'primary_risks.csv'),read(RES/'primary_contrasts.csv')
def dbar(ax,z,labels,colors,states,legend=True,ylim=None):
    bottom=np.zeros(len(z))
    for state,label,color in zip(states,labels,colors):
        v=z[state].to_numpy()*100;ax.bar(np.arange(len(z)),v,bottom=bottom,color=color,width=.65,label=label)
        for j,(a,b) in enumerate(zip(v,bottom)):
            if a>=.6:
                outside=state=='death' and a<2.3 and (ylim or 18)>25
                ax.text(j,b+a+.4 if outside else b+a/2,f'{a:.1f}',ha='center',va='bottom' if outside else 'center',fontsize=8,color=INK if outside else text_color(color))
        bottom+=v
    ax.set_ylim(0,ylim or max(bottom)*1.17);ax.set_ylabel('Standardized risk (%)');ax.grid(axis='y',color=GRID,lw=.6);ax.set_axisbelow(True)
    if legend:ax.legend(frameon=False,ncol=len(states),loc='upper center',bbox_to_anchor=(.5,1.12),fontsize=8,handlelength=1)

def figure1():
    # Preferred: count the cohort state files. Those files are restricted; when they are absent
    # (as in this repository) the same counts are read from the published aggregates instead.
    if (EXT/'03_data/HRS_item_states.parquet').exists():
        share=pd.read_parquet(EXT/'03_data/SHARE_item_states.parquet');sh=share[share.alive_known.eq(1)]
        country_counts=sh.groupby('country').size().rename('n').reset_index();mapping=dict(zip(STYLE['SHARE_country_codes'],STYLE['SHARE_countries']));country_counts['country_name']=country_counts.country.astype(int).map(mapping);assert country_counts.country_name.notna().all() and len(country_counts)==13 and country_counts.n.sum()==19989;rowsource(country_counts,'SHARE_country_audit')
        parts=[]
        for name in ['CHARLS','HRS','ELSA']:
            p=EXT/f'03_data/{name}_item_states.parquet';inputs[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest();d=pd.read_parquet(p);s=d.overall_state_strict
            parts.append(dict(cohort=name,n=len(d),independent=int(s.eq(0).sum()),adl=int(s.eq(1).sum()),death=int(s.eq(2).sum()),unknown=int(s.isna().sum())))
        flow=pd.DataFrame(parts);rowsource(flow,'Figure1_strict_ascertainment')
    else:
        flow=pd.read_csv(OUTPUT/'Figure1_strict_ascertainment.csv');country_counts=pd.read_csv(OUTPUT/'SHARE_country_audit.csv')
    fig=plt.figure(figsize=(W,5.4));a=fig.add_axes([.035,.70,.93,.23]);a.axis('off');panel(a,'A','Study sequence')
    boxes=[(.01,.05,.28,.78,'Earlier visit','Weight and grip'),(.355,.05,.28,.78,'Landmark, age ≥60','Weight and grip\nSelf-rated health\nNo ADL difficulty'),(.70,.05,.28,.78,'Follow-up','ADL status or death')]
    for x,y,w,h,title,txt in boxes:
        a.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.008,rounding_size=.014',facecolor='#F4F7F8',edgecolor='#CED8DE',lw=.8));a.text(x+w/2,y+h-.15,title,ha='center',weight='bold',fontsize=8.5);a.text(x+w/2,y+.33,txt,ha='center',va='center',fontsize=8,linespacing=1.5)
    for x in [.30,.645]:a.annotate('',xy=(x+.04,.44),xytext=(x,.44),arrowprops={'arrowstyle':'->','color':MUTED,'lw':1.2})
    b=fig.add_axes([.27,.375,.61,.23]);fig.text(.035,.67,'b',weight='bold',fontsize=11);fig.text(.095,.67,'Primary cohorts · n = 19,310',fontsize=9);bottom=np.zeros(3);states=['independent','adl','death','unknown'];colors=[EC['none'],EC['difficulty'],EC['death'],EC['unknown']]
    for state,color in zip(states,colors):
        v=100*flow[state]/flow.n;b.barh(np.arange(3),v,left=bottom,color=color,height=.48,label={'independent':'No ADL difficulty','adl':'ADL difficulty','death':'Death','unknown':'Unknown'}[state]);bottom+=v
    b.set_yticks(np.arange(3),[LABEL[n] for n in flow.cohort]);b.invert_yaxis();b.set_xlim(0,100);b.set_xlabel('Observed states / eligible participants (%)');b.spines['left'].set_visible(False);b.tick_params(axis='y',length=0);b.grid(axis='x',color=GRID,lw=.6);b.set_axisbelow(True)
    country_ticks(b,flow.cohort)
    for j,row in flow.iterrows():b.text(101,j,f'n={row.n:,}',va='center',fontsize=8)
    fig.legend(*b.get_legend_handles_labels(),ncol=4,frameon=False,loc='upper center',bbox_to_anchor=(.57,.655),fontsize=8,handlelength=1,columnspacing=1)
    c=fig.add_axes([.035,.025,.93,.22]);c.axis('off');panel(c,'C','Supporting cohorts')
    for x,name,n,txt in [(0,'SHARE','19,989','Survivor ADL difficulty'),(.515,'KLOSA','7,291','ADL dependence or death')]:
        c.add_patch(FancyBboxPatch((x+.01,.04),.465,.79,boxstyle='round,pad=.008,rounding_size=.014',facecolor='#FAFBFC',edgecolor=COLOR[name],lw=.8));c.text(x+.025,.65,LABEL[name],fontsize=8.2,weight='bold',color=INK);c.text(x+.025,.44,f'n = {n}',fontsize=11,weight='bold');c.text(x+.025,.15,txt,fontsize=8,linespacing=1.5)
    save(fig,'Figure1_design_and_populations')

def figure2():
    if not (NEW/'main_risks.csv').exists():return
    r=read(NEW/'main_risks.csv');c=read(NEW/'main_contrasts.csv');rowsource(r,'Figure2_overall_risks');rowsource(c,'Figure2_overall_contrasts')
    fig,axs=plt.subplots(2,2,figsize=(W,6.0),gridspec_kw={'height_ratios':[1.08,1]});fig.subplots_adjust(left=.14,right=.98,bottom=.09,top=.88,hspace=.78,wspace=.65)
    for ax,target,letter,title in zip(axs[0],['good','poor'],['A','B'],['Good self-rated health','Poorer self-rated health']):
        z=r[r.target.eq(target)].pivot(index='group',columns='endpoint',values='estimate').loc[GROUPS];dbar(ax,z,['ADL difficulty','Death'],[EC['difficulty'],EC['death']],['adl','death'],legend=False,ylim=35)
        ax.set_xticks(range(6),GL,rotation=40,ha='right',fontsize=8);panel(ax,letter,title)
    fig.legend(handles=[Patch(color=EC['difficulty'],label='Alive with ADL difficulty'),Patch(color=EC['death'],label='Death')],frameon=False,ncol=2,loc='upper center',bbox_to_anchor=(.55,.995),fontsize=8)
    ax=axs[1,0];q=c[c.contrast.eq(PKEY[0])].set_index('endpoint').loc[['adl','death','adverse']];ys=np.arange(3)
    for j,ep in enumerate(['adl','death','adverse']):
        z=q.loc[ep];col=EC['difficulty'] if ep=='adl' else EC['death'] if ep=='death' else INK;ax.errorbar(z.rd_estimate*100,j,xerr=np.array([[z.rd_estimate-z.rd_lower],[z.rd_upper-z.rd_estimate]])*100,fmt='o',color=col,capsize=2,ms=4)
    ax.set_yticks(ys,['ADL\ndifficulty','Death','Either\noutcome']);ax.set_ylim(2.4,-.4);ax.axvline(0,color=MUTED,lw=.7,ls='--');ax.set_xlabel('Risk difference (percentage points)');clean(ax);panel(ax,'C','Grip vs weight')
    ax=axs[1,1];q=c[c.endpoint.eq('adverse')&c.contrast.isin(PKEY)].set_index('contrast').loc[PKEY]
    for j,key in enumerate(PKEY):
        z=q.loc[key];ax.errorbar(z.rd_estimate*100,j,xerr=np.array([[z.rd_estimate-z.rd_lower],[z.rd_upper-z.rd_estimate]])*100,fmt='o',color=INK,capsize=2,ms=4)
    ax.set_yticks(ys,['Grip vs\nweight','Dual vs\nweight','Dual vs stable\n(good health)']);ax.set_ylim(2.4,-.4);ax.axvline(0,color=MUTED,lw=.7,ls='--');ax.set_xlabel('Risk difference (percentage points)');clean(ax);panel(ax,'D','ADL difficulty or death')
    save(fig,'Figure2_overall_risk_profiles')

def figure3():
    r,c=primary();sel=c[c.item.isin(ITEMS)&c.endpoint.eq('item_difficulty')&c.contrast.isin(PKEY)].copy();rowsource(sel,'Figure3_priority_task_contrasts');profile=read(RES/'profile_heterogeneity.csv')
    fig=plt.figure(figsize=(W,4.0));gs=fig.add_gridspec(1,2,width_ratios=[1,1.05],left=.19,right=.98,bottom=.15,top=.76,wspace=.4);ax=fig.add_subplot(gs[0,0]);panel(ax,'A','Task-specific risk')
    for j,item in enumerate(ITEMS):
        z=r[r.item.eq(item)&r.target.eq('overall')&r.endpoint.eq('item_difficulty')].set_index('group');a=z.loc['Loss_preserved'];b=z.loc['Stable_decline'];ax.plot([a.estimate*100,b.estimate*100],[j,j],color='#C3CDD3',lw=2.2)
        for group,row,offset in [('Loss_preserved',a,-.1),('Stable_decline',b,.1)]:
            ax.errorbar(row.estimate*100,j+offset,xerr=np.array([[row.estimate-row.lower],[row.upper-row.estimate]])*100,fmt='o' if group=='Loss_preserved' else 's',color=GC[group],ms=4,capsize=2,lw=.85)
    ax.set_yticks(range(5),TASKS);ax.invert_yaxis();ax.set_xlabel('Standardized risk (%)');ax.set_xlim(0,9);clean(ax)
    ax.legend(handles=[Line2D([0],[0],marker='o',color=GC['Loss_preserved'],label='Weight loss only',lw=0),Line2D([0],[0],marker='s',color=GC['Stable_decline'],label='Grip decline only',lw=0)],frameon=False,loc='upper left',bbox_to_anchor=(-.15,1.34),fontsize=8)
    ax2=fig.add_subplot(gs[0,1]);panel(ax2,'B','Risk differences')
    arr=sel.pivot(index='item',columns='contrast',values='rd_estimate').loc[ITEMS,PKEY]*100
    cmap=LinearSegmentedColormap.from_list('rd',['#0072B2','#F8FBFD','#D55E00']);norm=TwoSlopeNorm(vmin=-2.5,vcenter=0,vmax=2.5);im=ax2.imshow(arr,aspect='auto',cmap=cmap,norm=norm)
    for i,item in enumerate(ITEMS):
        for j,key in enumerate(PKEY):
            z=sel[sel.item.eq(item)&sel.contrast.eq(key)].iloc[0];value='0.00' if abs(z.rd_estimate*100)<.005 else f'{z.rd_estimate*100:+.2f}';ax2.text(j,i,value+('*' if z.BH15_q<.05 else ''),ha='center',va='center',fontsize=8,color=text_color(cmap(norm(z.rd_estimate*100))))
    ax2.set_xticks(range(3),['Grip vs\nweight','Dual vs\nweight','Dual vs stable\n(good health)'],fontsize=8);ax2.set_yticks([]);ax2.spines[['top','bottom','left','right']].set_visible(False);ax2.tick_params(length=0)
    cax=fig.add_axes([.635,.95,.30,.025]);cb=fig.colorbar(im,cax=cax,orientation='horizontal',ticks=[-2,0,2]);cb.ax.tick_params(labelsize=8);cb.set_label('Risk difference (percentage points)',fontsize=8,labelpad=1)
    pp=profile.set_index('contrast').loc[PKEY[0],'Holm3_p'];save(fig,'Figure3_task_specific_profiles')

def figure4():
    r,c=primary();z=r[r.item.eq('burden')&r.target.eq('good')].pivot(index='group',columns='endpoint',values='estimate').loc[GROUPS[:4]];rowsource(z.reset_index(),'Figure4_burden_risks');q=c[c.item.eq('burden')&c.contrast.eq(PKEY[2])].set_index('endpoint');rowsource(q.reset_index(),'Figure4_burden_contrasts')
    fig=plt.figure(figsize=(W,4.75));gs=fig.add_gridspec(2,1,height_ratios=[1.3,.75],left=.16,right=.97,top=.83,bottom=.13,hspace=.70);ax=fig.add_subplot(gs[0]);panel(ax,'A','Good self-rated health');dbar(ax,z,['One difficulty','Two or more','Death'],[EC['one'],EC['multiple'],EC['death']],['one','multiple','death'],legend=False,ylim=18)
    ax.set_xticks(range(4),SHORT,fontsize=8);fig.legend(*ax.get_legend_handles_labels(),ncol=3,frameon=False,loc='upper center',bbox_to_anchor=(.64,.98),fontsize=8,handlelength=1)
    ax=fig.add_subplot(gs[1]);panel(ax,'B','Dual decline vs stable / preserved')
    for j,(ep,lab) in enumerate([('one','One difficulty'),('multiple','Two or more'),('death','Death')]):
        a=q.loc[ep];ax.errorbar(a.rd_estimate*100,j,xerr=np.array([[a.rd_estimate-a.rd_lower],[a.rd_upper-a.rd_estimate]])*100,fmt='o',color=EC[ep],ms=4.5,capsize=2);ax.text(4.7,j,f'{a.rd_estimate*100:+.2f} ({a.rd_lower*100:.2f}, {a.rd_upper*100:.2f})',va='center',fontsize=8)
    ax.set_yticks(range(3),['One difficulty','Two or more','Death']);ax.set_ylim(2.45,-.45);ax.set_xlim(-1,7.6);ax.set_xticks([-1,0,1,2,3,4]);ax.axvline(0,color=MUTED,lw=.7,ls='--');ax.set_xlabel('Risk difference (percentage points)');clean(ax)
    save(fig,'Figure4_good_health_functional_burden')

def supp1():
    d=read(RES/'descriptive_item_summary.csv');rowsource(d,'FigureS1_descriptive_items');sources=['CHARLS','HRS','ELSA','SHARE','KLOSA'];mat=d.pivot(index='cohort',columns='item',values='unadjusted_survivor_percent').loc[sources,ITEMS]
    fig,(a,b)=plt.subplots(1,2,figsize=(W,3.8),gridspec_kw={'width_ratios':[1.5,.7]});fig.subplots_adjust(left=.28,right=.98,bottom=.22,top=.77,wspace=.28);panel(a,'A','ADL difficulty / dependence');im=a.imshow(mat,cmap=SEQ,vmin=0,vmax=13,aspect='auto')
    for i in range(5):
        for j in range(5):a.text(j,i,f'{mat.iloc[i,j]:.1f}%',ha='center',va='center',color=text_color(SEQ(mat.iloc[i,j]/13)),fontsize=8)
    a.set_xticks(range(5),TASKS,rotation=35,ha='right',fontsize=8);a.set_yticks(range(5),[LABEL[s] for s in sources]);a.tick_params(length=0)
    country_ticks(a,sources)
    for sp in a.spines.values():sp.set_visible(False)
    panel(b,'B','Ascertainment');rates=[]
    for i,s in enumerate(sources):
        z=d[d.cohort.eq(s)];known=100*(z.observed_alive+z.observed_deaths)/z.eligible_n;b.plot([known.min(),known.max()],[i,i],color=COLOR[s],lw=3);b.scatter(known.mean(),i,color=COLOR[s],s=20);rates.append((s,float(known.min()),float(known.max())))
    b.set_yticks(range(5),[]);b.set_ylim(4.5,-.5);b.set_xlim(75,100);b.set_xlabel('Known state (%)');clean(b);cax=fig.add_axes([.4,.96,.35,.020]);fig.colorbar(im,cax=cax,orientation='horizontal',label='Observed survivor prevalence (%)')
    save(fig,'FigureS1_observed_tasks_and_ascertainment')

def supp2():
    r,_=primary();sub=r[r.item.isin(ITEMS)&r.endpoint.eq('item_difficulty')&r.target.isin(['good','poor'])];rowsource(sub,'FigureS2_SRH_task_risks');vmax=np.ceil(sub.estimate.max()*100)
    fig,axs=plt.subplots(1,2,figsize=(W,4.0));fig.subplots_adjust(left=.19,right=.87,bottom=.28,top=.88,wspace=.10)
    for ax,target,letter,title in zip(axs,['good','poor'],['A','B'],['Good self-rated health','Poorer self-rated health']):
        panel(ax,letter,title);z=sub[sub.target.eq(target)].pivot(index='item',columns='group',values='estimate').loc[ITEMS,GROUPS]*100;im=ax.imshow(z,aspect='auto',cmap=SEQ,vmin=0,vmax=vmax)
        for i in range(5):
            for j in range(6):ax.text(j,i,f'{z.iloc[i,j]:.1f}',ha='center',va='center',fontsize=8,color=text_color(SEQ(z.iloc[i,j]/vmax)))
        ax.set_xticks(range(6),['Stable / preserved','Weight loss only','Grip decline only','Dual decline','Gain / preserved','Gain / decline'],rotation=55,ha='right',fontsize=8);ax.set_yticks(range(5),TASKS if target=='good' else []);ax.tick_params(length=0)
        for sp in ax.spines.values():sp.set_visible(False)
    cax=fig.add_axes([.90,.28,.015,.60]);fig.colorbar(im,cax=cax,label='Standardized risk (%)');save(fig,'FigureS2_joint_SRH_task_risks')

def supp3():
    _,c=primary();z=c[c.item.isin(ITEMS)&c.endpoint.eq('item_difficulty')&c.contrast.isin(PKEY)];rowsource(z,'FigureS3_full_priority_intervals');fig,axs=plt.subplots(1,3,figsize=(W,3.65),sharey=True);fig.subplots_adjust(left=.20,right=.98,bottom=.18,top=.80,wspace=.16)
    for ax,key,letter,title in zip(axs,PKEY,['A','B','C'],PTITLES):
        panel(ax,letter,title);d=z[z.contrast.eq(key)].set_index('item').loc[ITEMS];ax.errorbar(d.rd_estimate*100,range(5),xerr=np.array([(d.rd_estimate-d.rd_lower)*100,(d.rd_upper-d.rd_estimate)*100]),fmt='o',color=INK,ms=3.7,capsize=2);ax.axvline(0,color=MUTED,lw=.7,ls='--');ax.set_xlim(-1.2,4.1);ax.set_xticks([-1,0,1,2,3,4]);ax.set_xlabel('Risk difference (pp)');ax.grid(axis='x',color=GRID,lw=.6);ax.set_axisbelow(True)
    axs[0].set_yticks(range(5),TASKS);axs[0].set_ylim(4.7,-.35);save(fig,'FigureS3_all_priority_task_intervals')

def supp4():
    d=pd.concat([read(RES/'sources_contrasts.csv'),read(RES/'replication_contrasts.csv')]);sources=['CHARLS','HRS','ELSA','SHARE','KLOSA'];names=['CHARLS','HRS','ELSA','SHARE_MI20','KLOSA_MI20'];z=d[d.analysis.isin(names)&d.contrast.eq(PKEY[2])&d.endpoint.eq('item_difficulty')];rowsource(z,'FigureS4_source_P3_intervals')
    fig,axs=plt.subplots(1,5,figsize=(W,3.5),sharey=True);fig.subplots_adjust(left=.19,right=.99,top=.75,bottom=.18,wspace=.12)
    for j,(ax,s,n) in enumerate(zip(axs,sources,names)):
        ax.text(-.02,1.32,chr(97+j),transform=ax.transAxes,fontweight='bold',fontsize=11,va='bottom')
        a=z[z.analysis.eq(n)].set_index('item').loc[ITEMS];ax.errorbar(a.rd_estimate*100,range(5),xerr=np.array([(a.rd_estimate-a.rd_lower)*100,(a.rd_upper-a.rd_estimate)*100]),fmt='o',color=COLOR[s],ms=3.5,capsize=2);ax.axvline(0,color=MUTED,lw=.7,ls='--');ax.set_xlim(-2.2,6.8);ax.set_xticks([-2,0,2,4,6]);ax.grid(axis='x',color=GRID,lw=.6);ax.set_axisbelow(True);country_title(ax,s,LABEL[s].replace(' (','\n(').replace('13 European countries','13 European\ncountries'),pad=14);ax.set_xlabel('RD (pp)',fontsize=8)
    axs[0].set_yticks(range(5),TASKS);axs[0].invert_yaxis();save(fig,'FigureS4_sources_good_health_support')

def supp5():
    co=read(RES/'cooccurrence_counts.csv');sources=['CHARLS','HRS','ELSA'];fig,axs=plt.subplots(1,3,figsize=(W,3.5));fig.subplots_adjust(left=.17,right=.99,bottom=.28,top=.85,wspace=.15);export=[]
    for j,(ax,s) in enumerate(zip(axs,sources)):
        ax.text(-.02,1.19,chr(97+j),transform=ax.transAxes,fontweight='bold',fontsize=11,va='bottom')
        z=co[co.cohort.eq(s)].pivot(index='item_a',columns='item_b',values='both_difficult').loc[ITEMS,ITEMS];diag=np.diag(z);union=diag[:,None]+diag[None,:]-z.values;arr=np.divide(z,union,out=np.zeros_like(z,dtype=float),where=union>0);im=ax.imshow(arr,cmap=SEQ,vmin=0,vmax=1)
        for i in range(5):
            for j in range(5):
                ax.text(j,i,f'{arr.iloc[i,j]:.2f}' if isinstance(arr,pd.DataFrame) else f'{arr[i,j]:.2f}',ha='center',va='center',fontsize=8,color=text_color(SEQ(arr.iloc[i,j] if isinstance(arr,pd.DataFrame) else arr[i,j])))
                export.append(dict(cohort=s,item_a=ITEMS[i],item_b=ITEMS[j],intersection=int(z.iloc[i,j]),union=int(union[i,j]),jaccard=float(arr.iloc[i,j] if isinstance(arr,pd.DataFrame) else arr[i,j])))
        country_title(ax,s);ax.set_xticks(range(5),['Bathing','Dressing','Eating','Bed transfer','Toileting'],rotation=55,ha='right',fontsize=8);ax.set_yticks(range(5),TASKS if s=='CHARLS' else []);ax.tick_params(length=0)
        for sp in ax.spines.values():sp.set_visible(False)
    cax=fig.add_axes([.44,.08,.38,.020]);cb=fig.colorbar(im,cax=cax,orientation='horizontal',ticks=[0,.5,1],label='Jaccard similarity');cb.ax.xaxis.set_label_position('top');rowsource(pd.DataFrame(export),'FigureS5_task_cooccurrence');save(fig,'FigureS5_task_cooccurrence')

def supp6():
    _,p=primary();d=pd.concat([p,read(RES/'sensitivity_contrasts.csv'),read(RES/'timing_contrasts.csv')]);analyses=['primary','complete_case','unweighted','original_overall_MI','wave_items'];al=['Primary','Complete covariates','Unweighted','Original wave'];z=d[d.analysis.isin(analyses)&d.item.isin(ITEMS)&d.contrast.isin(PKEY)&d.endpoint.eq('item_difficulty')];rowsource(z,'FigureS6_sensitivity_estimates');fig,axs=plt.subplots(1,3,figsize=(W,4.0),sharey=True);fig.subplots_adjust(left=.20,right=.99,bottom=.17,top=.73,wspace=.17);cols=[INK,'#0072B2','#009E73','#9B59B6'];markers=['o','s','^','v']
    for ax,key,letter,title in zip(axs,PKEY,['A','B','C'],PTITLES):
        panel(ax,letter,title)
        for k,(analysis,col,mark) in enumerate(zip(['primary','complete_case','unweighted','wave_items'],cols,markers)):
            a=z[z.analysis.eq(analysis)&z.contrast.eq(key)].set_index('item').loc[ITEMS];ys=np.arange(5)+(k-1.5)*.14
            if analysis=='primary':ax.errorbar(a.rd_estimate*100,ys,xerr=np.array([(a.rd_estimate-a.rd_lower)*100,(a.rd_upper-a.rd_estimate)*100]),fmt=mark,color=col,ms=3.3,capsize=2,lw=.8)
            else:ax.scatter(a.rd_estimate*100,ys,marker=mark,color=col,s=10)
        ax.axvline(0,color=MUTED,lw=.7,ls='--');ax.set_xlim(-1.2,4.1);ax.set_xticks([-1,0,1,2,3,4]);ax.grid(axis='x',color=GRID,lw=.6);ax.set_axisbelow(True);ax.set_xlabel('Risk difference (pp)')
    axs[0].set_yticks(range(5),TASKS);axs[0].invert_yaxis();fig.legend(handles=[Line2D([0],[0],marker=m,color=c,lw=0,label=l,markersize=4) for m,c,l in zip(markers,cols,al)],frameon=False,ncol=4,loc='upper center',bbox_to_anchor=(.57,.98),fontsize=8,columnspacing=1.2);save(fig,'FigureS6_sensitivity_stability')

def supp7():
    folder=DATA/'joint_bootstrap/full';check=folder/'summary.json'
    if not check.exists() or json.loads(check.read_text()).get('B_success')!=1000:
        print('S7 withheld until all 1000 bootstrap replicates complete',flush=True);return
    inputs[str(check)]=hashlib.sha256(check.read_bytes()).hexdigest()
    b=read(folder/'bootstrap_intervals.csv');assert b.B.eq(1000).all();_,c=primary();overall=read(NEW/'main_contrasts.csv');rows=[]
    fig,axs=plt.subplots(2,2,figsize=(W,7.0));fig.subplots_adjust(left=.22,right=.98,bottom=.08,top=.85,hspace=.65,wspace=.72)
    bt=b[b.outcome.isin(ITEMS)&b.contrast.isin(PKEY)&b.endpoint.eq('adl')];ct=c[c.item.isin(ITEMS)&c.contrast.isin(PKEY)&c.endpoint.eq('item_difficulty')]
    task_limits=(np.floor(min(bt.lower_rd.min(),ct.rd_lower.min())*200)/2-.25,np.ceil(max(bt.upper_rd.max(),ct.rd_upper.max())*200)/2+.25)
    def compare(ax,mi,boot,y):
        ax.hlines(y-.10,mi.rd_lower*100,mi.rd_upper*100,color=INK,lw=1.1);ax.plot(mi.rd_estimate*100,y-.10,'o',color=INK,ms=3.7)
        ax.hlines(y+.10,boot.lower_rd*100,boot.upper_rd*100,color='#0072B2',lw=1.1);ax.plot(mi.rd_estimate*100,y+.10,'D',markerfacecolor='white',markeredgecolor='#0072B2',ms=3.7)
        rows.append(dict(outcome=boot.outcome,contrast=boot.contrast,endpoint=boot.endpoint,estimate=mi.rd_estimate,Rubin_lower=mi.rd_lower,Rubin_upper=mi.rd_upper,bootstrap_lower=boot.lower_rd,bootstrap_upper=boot.upper_rd,B=boot.B))
    for ax,key,letter,title in zip(axs.ravel()[:3],PKEY,['A','B','C'],PTITLES):
        panel(ax,letter,title)
        for i,item in enumerate(ITEMS):
            mi=c[c.item.eq(item)&c.contrast.eq(key)&c.endpoint.eq('item_difficulty')].iloc[0];boot=b[b.outcome.eq(item)&b.contrast.eq(key)&b.endpoint.eq('adl')].iloc[0];compare(ax,mi,boot,i)
        ax.set_yticks(range(5),TASKS);ax.set_ylim(4.5,-.5);ax.set_xlim(task_limits);ax.set_xticks(np.arange(np.ceil(task_limits[0]),np.floor(task_limits[1])+1));ax.axvline(0,color=MUTED,lw=.7,ls='--');ax.set_xlabel('Risk difference (pp)');clean(ax)
    ax=axs.ravel()[3];panel(ax,'D','Overall and burden')
    selections=[('overall',PKEY[0],'adl','Grip vs weight:\nADL difficulty'),('overall',PKEY[0],'death','Grip vs weight:\ndeath'),('overall',PKEY[0],'adverse','Grip vs weight:\neither outcome'),('overall',PKEY[1],'adverse','Dual vs weight:\neither outcome'),('overall',PKEY[2],'adverse','Dual vs stable:\neither outcome'),('burden',PKEY[2],'one','Dual vs stable:\none difficulty'),('burden',PKEY[2],'multiple','Dual vs stable:\n≥2 difficulties'),('burden',PKEY[2],'death','Dual vs stable:\ndeath')]
    for i,(outcome,key,ep,label) in enumerate(selections):
        mi=overall[overall.contrast.eq(key)&overall.endpoint.eq(ep)].iloc[0] if outcome=='overall' else c[c.item.eq('burden')&c.contrast.eq(key)&c.endpoint.eq(ep)].iloc[0];boot=b[b.outcome.eq(outcome)&b.contrast.eq(key)&b.endpoint.eq(ep)].iloc[0];compare(ax,mi,boot,i)
    ax.set_yticks(range(len(selections)),[x[3] for x in selections],fontsize=8);ax.set_ylim(len(selections)-.5,-.5);ax.axvline(0,color=MUTED,lw=.7,ls='--');ax.set_xlabel('Risk difference (pp)');clean(ax)
    fig.legend(handles=[Line2D([0],[0],marker='o',color=INK,label='Primary interval',lw=1),Line2D([0],[0],marker='D',color='#0072B2',markerfacecolor='white',label='Full-procedure bootstrap',lw=1)],ncol=2,frameon=False,loc='upper center',bbox_to_anchor=(.57,.99),fontsize=8)
    rowsource(pd.DataFrame(rows),'FigureS7_bootstrap_comparison');save(fig,'FigureS7_full_procedure_uncertainty')

def supp8():
    folder=NEW/'prediction'
    if not (folder/'prediction_performance_differences.csv').exists():return
    cal=read(folder/'prediction_calibration_bins.csv');diff=read(folder/'prediction_performance_differences.csv');z=cal[cal.model.isin(['M1','M3'])&cal.training_regime.eq('response_ipw')&cal.evaluation_weighting.eq('response_ipw')&cal.evaluation_subset.eq('all_observed')&cal.endpoint.eq('adverse')];d=diff[diff.comparison.eq('M3 minus M1')&diff.training_regime.eq('response_ipw')&diff.evaluation_weighting.eq('response_ipw')&diff.metric.isin(['auc','brier'])];rowsource(z,'FigureS8_calibration');rowsource(d,'FigureS8_prediction_differences')
    sources=['CHARLS','HRS','ELSA'];fig=plt.figure(figsize=(W,5.8))
    for j,s in enumerate(sources):
        ax=fig.add_axes([.10+j*.30,.55,.25,.29]);country_title(ax,s);ax.text(-.02,1.15,'abc'[j],transform=ax.transAxes,fontweight='bold',fontsize=11)
        ax.plot([0,65],[0,65],color='#BCC7CE',ls=':',lw=1)
        for model,marker,style in [('M1','o','--'),('M3','^','-')]:
            a=z[z.heldout_source.eq(s)&z.model.eq(model)].sort_values('bin');ax.plot(a.mean_predicted*100,a.observed_fraction*100,color=COLOR[s],marker=marker,ms=3.2,lw=.9,ls=style,markerfacecolor='white' if model=='M1' else COLOR[s])
        ax.set_xlim(0,65);ax.set_ylim(0,65);ax.set_xticks([0,20,40,60]);ax.set_yticks([0,20,40,60]);ax.set_xlabel('Predicted risk (%)');ax.set_ylabel('Observed risk (%)' if j==0 else '');ax.grid(color=GRID,lw=.5);ax.set_axisbelow(True)
    fig.legend(handles=[Line2D([0],[0],marker='o',color=INK,ls='--',markerfacecolor='white',label='Current measurements (M1)'),Line2D([0],[0],marker='^',color=INK,label='Plus changes (M3)')],loc='upper center',bbox_to_anchor=(.55,.98),ncol=2,fontsize=8,frameon=False)
    sourcekeys=sources+['equal_cohort_mean_of_source_metrics'];display=[LABEL[s] for s in sources]+['Equal-source mean']
    for x,metric,letter,xlabel in [(.30,'auc','D','Change in AUC'),(.68,'brier','E','Change in Brier score')]:
        ax=fig.add_axes([x,.13,.27,.25]);panel(ax,letter,'M3 minus M1')
        a=d[d.metric.eq(metric)].set_index('heldout_source').loc[sourcekeys]
        for i,(s,row) in enumerate(a.iterrows()):
            col=COLOR.get(s,INK);ax.errorbar(row.estimate,i,xerr=np.array([[row.estimate-row.lower],[row.upper-row.estimate]]),fmt='D' if i==3 else 'o',color=col,ms=4,capsize=2)
        ax.set_yticks(range(4),display if metric=='auc' else []);ax.set_ylim(3.5,-.5);ax.axvline(0,color=MUTED,ls='--',lw=.7);ax.set_xlabel(xlabel);clean(ax)
        ax.set_xticks([-.005,0,.005,.010] if metric=='auc' else [-.002,0,.002,.004,.006]);ax.set_xlim((-.005,.0115) if metric=='auc' else (-.002,.0065))
        if metric=='auc':
            for t in ax.get_yticklabels():t.set_color(INK)
    save(fig,'FigureS8_strict_prediction_validation')

def supp9():
    p=NEW/'spline_standardized_risks.csv'
    if not p.exists():return
    d=read(p);rowsource(d,'FigureS9_continuous_risks');fig,axs=plt.subplots(2,2,figsize=(W,5.2),sharey=True);fig.subplots_adjust(left=.12,right=.98,bottom=.11,top=.91,hspace=.55,wspace=.26)
    for ax,(annual,var),letter in zip(axs.ravel(),[(False,'weight'),(False,'grip'),(True,'weight'),(True,'grip')],['A','B','C','D']):
        z=d[d.annual.eq(annual)&d.variable.eq(var)].sort_values('value');ax.fill_between(z.value,z.lower*100,z.upper*100,color='#BFE6F4',lw=0);ax.plot(z.value,z.estimate*100,color='#0072B2',lw=1.5);ax.axvline(0,color=MUTED,lw=.7,ls='--');ax.set_xlabel((('Annual ' if annual else '')+('weight change (%/year)' if annual and var=='weight' else 'grip change (kg/year)' if annual else 'weight change (%)' if var=='weight' else 'grip change (kg)')).capitalize());ax.set_ylabel('ADL difficulty or death (%)' if var=='weight' else '');clean(ax);panel(ax,letter,'')
    save(fig,'FigureS9_continuous_change_profiles')

def main():
    import argparse
    ap=argparse.ArgumentParser();ap.add_argument('--only',default='all');args=ap.parse_args();fns={'1':figure1,'2':figure2,'3':figure3,'4':figure4,'S1':supp1,'S2':supp2,'S3':supp3,'S4':supp4,'S5':supp5,'S6':supp6,'S7':supp7,'S8':supp8,'S9':supp9}
    for key,fn in fns.items():
        if args.only=='all' or key in args.only.split(','):fn();print('Pending' if key=='S7' and not (ROOT/'publication/FigureS7_full_procedure_uncertainty.pdf').exists() else 'Rendered',key,flush=True)
    old=ROOT/'qa/figure_manifest.json';prior=json.loads(old.read_text()) if old.exists() else {'inputs':{},'outputs':{}}
    prior['inputs'].update(inputs);prior['outputs'].update(outputs);prior.update(time_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),width_mm=180,tiff_dpi=600,font='Arial',country_order=STYLE['cohort_order'],script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),style_sha256=hashlib.sha256((ROOT/'style.json').read_bytes()).hexdigest())
    old.write_text(json.dumps(prior,indent=2),encoding='utf-8')
    if contrast_checks:(ROOT/'qa/text_contrast_checks.json').write_text(json.dumps(dict(required_minimum=4.5,minimum_observed=min(x['contrast'] for x in contrast_checks),checks=contrast_checks),indent=2),encoding='utf-8')
if __name__=='__main__':main()
