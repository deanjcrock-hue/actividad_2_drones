"""Gráficas de resultados medidos."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from common import Graph

def plot(out,summary,unions,paths):
    plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':160})
    colors={'BB':'#174e77','GEO':'#e28b30','SA':'#28846d'}; markers={'BB':'o','GEO':'s','SA':'^'}
    for key,label,name,err in [('time_mean','Tiempo medio (s)','time','time_sd'),('hv_mean','Hipervolumen medio (3D)','hypervolume','hv_sd'),('div_mean','Distancia euclídea media','diversity',None)]:
        fig,ax=plt.subplots(figsize=(7.1,2.7),layout='constrained')
        for m in colors:
            rows=[r for r in summary if r['method']==m]; x=[r['n'] for r in rows]; y=[r[key] for r in rows]
            ax.plot(x,y,marker=markers[m],color=colors[m],label=m,linewidth=1.6)
            if err: ax.errorbar(x,y,yerr=[r[err] for r in rows],fmt='none',color=colors[m],capsize=3)
        if key=='time_mean': ax.set_yscale('log')
        ax.set_xticks(sorted(unions)); ax.set_xlabel('Destinos (N)'); ax.set_ylabel(label); ax.grid(alpha=.22); ax.legend(ncol=3,loc='best',fontsize=10)
        fig.savefig(out/f'{name}.png',bbox_inches='tight'); plt.close(fig)
    from matplotlib.lines import Line2D
    charge_colors={c:matplotlib.colormaps['viridis']((c-3)/3) for c in range(3,7)}
    all_c=sorted({s['values'][2] for methods in unions.values() for sols in methods.values() for s in sols})
    charge_colors={c:matplotlib.colormaps['viridis'](i/max(1,len(all_c)-1)) for i,c in enumerate(all_c)}
    fig,axs=plt.subplots(2,2,figsize=(6.8,5.1),layout='constrained')
    for ax,(n,methods) in zip(axs.flat,unions.items()):
        for m in ('BB','GEO','SA'):
            solutions=methods[m]
            for sol in solutions:
                d,r,c=sol['values']
                ax.scatter(d/1000,r/1000,facecolors='none',edgecolors=[charge_colors[c]],marker=markers[m],s={'BB':115,'GEO':72,'SA':33}[m],linewidths=1.6)
        ax.set_title(f'N = {n}'); ax.set_xlabel('Distancia (km)'); ax.set_ylabel('Riesgo (u.)'); ax.grid(alpha=.2)
    handles=[Line2D([0],[0],marker=markers[m],color='none',markeredgecolor='black',markerfacecolor='none',label=m,markersize=7) for m in colors]
    handles += [Line2D([0],[0],marker='o',color='none',markeredgecolor=charge_colors[c],markerfacecolor=charge_colors[c],label=f'{c} rec.',markersize=7) for c in all_c]
    fig.legend(handles=handles,loc='outside lower center',ncol=len(handles),fontsize=9)
    fig.savefig(out/'pareto.png',bbox_inches='tight'); plt.close(fig)
    g=Graph.load(paths[-1]); n=g.n; sol=min(unions[n]['BB'],key=lambda s:s['values'][0]); fig,ax=plt.subplots(figsize=(5.4,4.0),layout='constrained')
    from matplotlib.patches import Polygon
    for p in g.data['no_fly']: ax.add_patch(Polygon(p,facecolor='#f4c9c4',edgecolor='#a52b23',hatch='//',alpha=.8))
    seq=[0]+list(sol['route'])+[0]; ax.plot([g.points[i][0] for i in seq],[g.points[i][1] for i in seq],color='#174e77',lw=1.4)
    for i,(x,y) in enumerate(g.points):
        ax.scatter(x,y,marker='*' if i==0 else 's' if i in g.stations else 'o',s=95 if i==0 else 28,color='#28846d' if i in sol['charges'] else '#174e77')
        ax.annotate(str(i),(x,y),xytext=(3,3),textcoords='offset points',fontsize=8)
    ax.set_aspect('equal'); ax.set_xlabel('x (km)'); ax.set_ylabel('y (km)'); ax.grid(alpha=.2); fig.savefig(out/'route.png',bbox_inches='tight'); plt.close(fig)
