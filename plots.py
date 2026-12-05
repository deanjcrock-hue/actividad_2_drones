"""Gráficas de resultados medidos."""
from pathlib import Path
import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon
from common import Graph

COLORS = {'BB': '#174e77', 'GEO': '#e28b30', 'SA': '#28846d'}
MARKERS = {'BB': 'o', 'GEO': 's', 'SA': '^'}


def plot_series(out: Path, summary: list[dict], unions: dict, key: str,
                label: str, name: str, error: str | None = None) -> None:
    """Dibuja una métrica por tamaño y algoritmo, con barras de error opcionales."""
    fig, ax = plt.subplots(figsize=(7.1, 2.7), layout='constrained')
    for method in COLORS:
        rows = [row for row in summary if row['method'] == method]
        x = [row['n'] for row in rows]
        y = [row[key] for row in rows]
        ax.plot(x, y, marker=MARKERS[method], color=COLORS[method], label=method, linewidth=1.6)
        if error:
            ax.errorbar(x, y, yerr=[row[error] for row in rows], fmt='none',
                        color=COLORS[method], capsize=3)
    if key == 'time_mean':
        ax.set_yscale('log')
    ax.set_xticks(sorted(unions))
    ax.set_xlabel('Destinos (N)')
    ax.set_ylabel(label)
    ax.grid(alpha=.22)
    ax.legend(ncol=3, loc='best', fontsize=10)
    fig.savefig(out / f'{name}.png', bbox_inches='tight')
    plt.close(fig)


def plot_time(out: Path, summary: list[dict], unions: dict) -> None:
    """Dibuja los tiempos medios en escala logarítmica."""
    plot_series(out, summary, unions, 'time_mean', 'Tiempo medio (s)', 'time', 'time_sd')


def plot_hypervolume(out: Path, summary: list[dict], unions: dict) -> None:
    """Dibuja el hipervolumen medio y su desviación típica."""
    plot_series(out, summary, unions, 'hv_mean', 'Hipervolumen medio (3D)', 'hypervolume', 'hv_sd')


def plot_diversity(out: Path, summary: list[dict], unions: dict) -> None:
    """Dibuja la diversidad media de los frentes."""
    plot_series(out, summary, unions, 'div_mean', 'Distancia euclídea media', 'diversity')


def plot_pareto(out: Path, unions: dict) -> None:
    """Representa distancia, riesgo y recargas de los frentes conjuntos."""
    all_charges = sorted({solution['values'][2] for methods in unions.values()
                          for solutions in methods.values() for solution in solutions})
    # Cojo todas las recargas que aparecen y asigno un color a cada cantidad.
    charge_colors = {count: matplotlib.colormaps['viridis'](i / max(1, len(all_charges) - 1))
                     for i, count in enumerate(all_charges)}
    fig, axs = plt.subplots(2, 2, figsize=(6.8, 5.1), layout='constrained')
    for ax, (n, methods) in zip(axs.flat, unions.items()):
        for method in ('BB', 'GEO', 'SA'):
            for solution in methods[method]:
                distance, risk, charges = solution['values']
                ax.scatter(distance / 1000, risk / 1000, facecolors='none',
                           edgecolors=[charge_colors[charges]], marker=MARKERS[method],
                           s={'BB': 115, 'GEO': 72, 'SA': 33}[method], linewidths=1.6)
        ax.set_title(f'N = {n}')
        ax.set_xlabel('Distancia (km)')
        ax.set_ylabel('Riesgo (u.)')
        ax.grid(alpha=.2)
    handles = [Line2D([0], [0], marker=MARKERS[method], color='none', markeredgecolor='black',
                      markerfacecolor='none', label=method, markersize=7) for method in COLORS]
    handles += [Line2D([0], [0], marker='o', color='none', markeredgecolor=charge_colors[count],
                       markerfacecolor=charge_colors[count], label=f'{count} rec.', markersize=7)
                for count in all_charges]
    fig.legend(handles=handles, loc='outside lower center', ncol=len(handles), fontsize=9)
    fig.savefig(out / 'pareto.png', bbox_inches='tight')
    plt.close(fig)


def plot_route(out: Path, unions: dict, paths: list[Path]) -> None:
    """Dibuja la ruta de BB de menor distancia en la última instancia."""
    graph = Graph.load(paths[-1])
    solution = min(unions[graph.n]['BB'], key=lambda solution: solution['values'][0])
    fig, ax = plt.subplots(figsize=(5.4, 4.0), layout='constrained')
    for polygon in graph.data['no_fly']:
        ax.add_patch(Polygon(polygon, facecolor='#f4c9c4', edgecolor='#a52b23', hatch='//', alpha=.8))
    # Añado el depósito para que se vea tambien el trayecto de vuelta.
    sequence = [0] + list(solution['route']) + [0]
    ax.plot([graph.points[i][0] for i in sequence], [graph.points[i][1] for i in sequence],
            color='#174e77', lw=1.4)
    for i, (x, y) in enumerate(graph.points):
        ax.scatter(x, y, marker='*' if i == 0 else 's' if i in graph.stations else 'o',
                   s=95 if i == 0 else 28, color='#28846d' if i in solution['charges'] else '#174e77')
        ax.annotate(str(i), (x, y), xytext=(3, 3), textcoords='offset points', fontsize=8)
    ax.set_aspect('equal')
    ax.set_xlabel('x (km)')
    ax.set_ylabel('y (km)')
    ax.grid(alpha=.2)
    fig.savefig(out / 'route.png', bbox_inches='tight')
    plt.close(fig)


def plot(out: Path, summary: list[dict], unions: dict, paths: list[Path]) -> None:
    """Genera las cinco gráficas del benchmark."""
    plt.rcParams.update({'font.size': 11, 'axes.spines.top': False,
                         'axes.spines.right': False, 'figure.dpi': 160})
    plot_time(out, summary, unions)
    plot_hypervolume(out, summary, unions)
    plot_diversity(out, summary, unions)
    plot_pareto(out, unions)
    plot_route(out, unions, paths)
