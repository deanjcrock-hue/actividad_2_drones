# Actividad 2 - Planificación multiobjetivo de rutas de drones

Asignatura: Diseño Avanzado de Algoritmos.

El objetivo de este proyecto es comparar tres algoritmos para planificar rutas de drones teniendo en cuenta la distancia recorrida, el riesgo acumulado y el número de recargas. Las rutas parten del hub, visitan todos los destinos una sola vez y regresan al punto de partida sin atravesar zonas restringidas ni superar la capacidad de la batería.

## Requisitos y ejecución en Windows 11

- Python 3.10 o superior.
- Matplotlib para generar las gráficas.

Abrir PowerShell o el terminal de Visual Studio Code en la carpeta raíz del proyecto y ejecutar:

```powershell
python -m pip install -r requirements.txt
python run.py --benchmark
```

El segundo comando ejecuta los tres algoritmos sobre las cuatro instancias (10, 15, 20 y 25 destinos), con cinco réplicas por algoritmo e instancia. Los resultados se guardan en la carpeta `results`.

Para realizar nuevas mediciones sin sobrescribir las anteriores:

```powershell
python run.py --benchmark --out results_windows
```

Si Python está disponible mediante el lanzador de Windows, se puede utilizar `py` en lugar de `python`. También se incluye un Makefile para equipos que dispongan de GNU Make (`make run` y `make test`), aunque no es necesario instalarlo para ejecutar el proyecto.

## Ejecución individual

Se puede seleccionar una instancia JSON y el algoritmo que se quiere utilizar:

```powershell
python run.py instances/n10.json --algorithm BB
python run.py instances/n25.json --algorithm GEO
python run.py instances/n25.json --algorithm SA --seed 17250
```

Branch-and-Bound tiene un límite de 150.000 nodos por defecto. Para ejecutar la búsqueda individual sin ese límite:

```powershell
python run.py instances/n10.json --algorithm BB --budget 0
```

El campo `complete` indica si BB ha terminado de explorar el árbol de búsqueda. Si es `false`, las soluciones obtenidas son factibles, pero no se garantiza que el frente sea el óptimo global. GEO y SA son heurísticas; un frente vacío no demuestra que la instancia sea infactible.

## Estructura del proyecto

| Archivo o carpeta | Descripción |
| --- | --- |
| `exact_bb/` | Backtracking y Branch-and-Bound con poda por cotas inferiores. |
| `geo_heuristic/` | Heurística geométrica y selección del vecino visible ponderado. |
| `metaheuristic/` | Recocido simulado con varios pesos y reinicios. |
| `common.py` | Construcción del grafo, visibilidad, batería y dominancia de Pareto. |
| `generate.py` | Generación de las instancias de prueba. |
| `instances/` | Cuatro mapas en formato JSON. |
| `run.py` | Ejecución de los algoritmos y benchmark. |
| `metrics.py` | Cálculo del hipervolumen y la diversidad. |
| `plots.py` | Generación de gráficas. |
| `tests/` | Pruebas automatizadas. |
| `results/` | Resultados experimentales y gráficas. |

## Formato de las instancias

El vértice 0 es el hub y los demás son destinos. Algunos destinos disponen de una estación de recarga integrada, que se puede utilizar durante la visita. Las coordenadas se expresan en kilómetros. Se consideran prohibidos tanto el interior como el borde de los polígonos no-fly.

Ejemplo de una instancia:

```json
{
  "name": "ejemplo",
  "capacity": 2300,
  "vertices": [
    {"xy": [0, 0], "station": true},
    {"xy": [2, 0], "station": true},
    {"xy": [3, 2], "station": false}
  ],
  "no_fly": [[[4, 4], [6, 4], [6, 6], [4, 6]]],
  "sensitive": [{"xy": [1, 2], "radius": 1.5, "weight": 12}]
}
```

Los pesos de las aristas representan la distancia en milésimas de kilómetro, el riesgo en milésimas de una unidad sintética y el consumo en unidades enteras de energía. El riesgo y el consumo dependen del sentido del desplazamiento. Los datos son sintéticos y no corresponden a mapas aéreos reales.

En cada solución, `route` contiene el orden de visita sin incluir el hub inicial y final, `values` contiene la distancia, el riesgo y el número de recargas, `charges` indica dónde se recarga y `energy` recoge el consumo total. La recarga al regresar al hub no se contabiliza.

Para volver a generar los cuatro mapas con las mismas semillas:

```powershell
python generate.py
```

## Pruebas y resultados

Las pruebas automatizadas se ejecutan con:

```powershell
python -m unittest discover -s tests -v
```

El benchmark registra el tiempo desde la lectura de la instancia hasta que termina el algoritmo. La memoria se mide en una segunda ejecución con la misma semilla mediante `tracemalloc`, para evitar que la instrumentación afecte a los tiempos. BB y SA incluyen el coste de inicialización con GEO.

| Archivo de resultados | Contenido |
| --- | --- |
| `summary.csv` | Resultados medios de las cinco réplicas de cada técnica. |
| `replicates.json` | Los 60 registros individuales, semillas y soluciones. |
| `fronts.json` | Frentes no dominados obtenidos al combinar las réplicas. |
| `normalization.json` | Límites de normalización y referencia del hipervolumen. |
| `environment.json` | Entorno real en el que se han realizado las mediciones. |
| `tests.txt` | Resultados de las pruebas originales. |
| `tests_refactor.txt` | Resultados de las 23 pruebas tras la refactorización. |
| Archivos `.png` | Gráficas de tiempo, hipervolumen, diversidad, Pareto y ruta. |

El hipervolumen y la diversidad se calculan sobre los tres objetivos normalizados por instancia, utilizando una referencia común de (1.1, 1.1, 1.1) para el hipervolumen. Si un objetivo es constante, su valor normalizado es cero. La diversidad de un frente con una única solución es cero.

Las semillas de generación son `1700 + N` y las de cada réplica `17000 + 10*N + r`, con `r` entre 0 y 4. Los resultados de calidad son reproducibles con las mismas semillas, pero los tiempos y la memoria pueden variar según el equipo y la versión de Python. El entorno de las mediciones originales se conserva en `results/environment.json`; las nuevas ejecuciones en Windows 11 registran su propio entorno.

La versión refactorizada conserva los resultados experimentales originales en `results/`. Se han contrastado las 60 ejecuciones con las mismas semillas: los frentes, rutas, recargas y contadores de búsqueda coinciden exactamente con los de la versión anterior. Los tiempos y la memoria originales no se han sustituido por nuevas mediciones; para medir el código refactorizado se puede usar `python run.py --benchmark --out results_refactor`.

## Referencias

Material de la asignatura Diseño Avanzado de Algoritmos:

- Tema 4, apartados 4.3 y 4.4: vuelta atrás, ramificación y poda.
- Tema 5, apartados 5.5 y 5.7 y entrenamientos 1 y 4: geometría y dominancia de Pareto.
- Tema 6, entrenamientos 3 a 5: TSP, heurísticas y aproximación.
- Tema 7, entrenamientos 2 y 4: intersección de segmentos e inclusión de puntos.
- Tema 8, apartados 8.4 y 8.5: búsqueda local y recocido simulado.
