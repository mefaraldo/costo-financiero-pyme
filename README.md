# Costo financiero pyme

Monitor de liquidez y costo financiero real para pymes argentinas: tasas, inflación y dólar.

## El problema

Una de las decisiones más difíciles para una pyme argentina es cómo financiar su capital de trabajo:

> **¿Conviene financiar la mercadería con crédito bancario o descuento de cheques, o usar fondos propios dolarizados?**

La respuesta depende de variables que cambian todo el tiempo: la tasa a la que prestan los bancos, la inflación y el tipo de cambio. Están dispersas en distintas fuentes, y una pyme rara vez tiene un analista que las cruce.

## Qué hace

Un pipeline diario, orquestado con Airflow, que:

1. Extrae el **dólar** (BCRA), las **tasas de crédito para PyMEs** (BCRA), la **inflación** (INDEC) y las **líneas de crédito de una pyme** (base PostgreSQL simulada).
2. Guarda cada extracción en **Parquet** (staging) y la carga en **Redshift** (capa raw).
3. Construye con SQL dentro de Redshift un **esquema estrella**, una **dimensión SCD2** con la historia de las condiciones de crédito de la pyme y dos **data marts**.
4. Calcula la **tasa real** de cada línea de crédito y devuelve un **semáforo** con una recomendación:

| Semáforo | Cuándo | Qué le dice a la pyme |
|---|---|---|
| 🟡 AMARILLO | El dólar subió más que lo que cuesta el crédito en pesos | Conservar los ahorros en dólares y financiar la operación en pesos |
| 🟢 VERDE | La tasa real es negativa | Financiarse sale barato: buen momento para tomar crédito y adelantar compras |
| 🔴 ROJO | La tasa real es positiva y la inflación viene bajando | El crédito se come el margen: usar fondos propios o renegociar la tasa |
| ⚪ GRIS | Sin señal fuerte | Financiarse solo si hace falta |
| SIN DATOS | Todavía no se publicó la inflación del mes | No se puede calcular el costo real |

Además, compara la tasa que paga la pyme en cada línea contra el promedio PyME del mercado y recomienda **RENEGOCIAR** cuando paga más de 2 puntos por encima.

## Arquitectura

```
FUENTES                          STAGING        REDSHIFT
                                                 raw            modelo (estrella)         marts
API BCRA Cambiarias  (diaria) ─┐                 ┌─────────────┐ ┌───────────────────────┐ ┌──────────────────┐
API BCRA Monetarias  (mensual)─┼──> Parquet ───> │ raw_*       │>│ dim_fecha, dim_serie  │>│ mart_tasa_real   │
API datos.gob.ar     (mensual)─┤   data/raw/     │ (4 tablas)  │ │ fact_* (3 hechos)     │ │ mart_lineas_pyme │
PostgreSQL de la pyme         ─┘                 └─────────────┘ │ dim_linea_credito SCD2│ └──────────────────┘
                                                                  └───────────────────────┘
ORQUESTACIÓN: Airflow 3.4 (DAG diario, incremental e idempotente)
BASE: Docker Compose · GitHub · tests y CI con GitHub Actions
```

## Fuentes de datos

| Variable | Fuente | Frecuencia | Detalle |
|---|---|---|---|
| Dólar oficial (`USD`) y mayorista de referencia Com. A 3500 (`REF`) | API de Estadísticas Cambiarias del BCRA | Diaria | Se pide una fecha por corrida |
| Tasas de crédito a PyMEs | API de Estadísticas Monetarias v4 del BCRA | Mensual | Series 1921 (adelantos en cta. cte.), 1929 (documentos a sola firma) y 1931 (documentos descontados) |
| Inflación mensual | IPC Nacional del INDEC, vía la API de Series de Tiempo de datos.gob.ar | Mensual | Serie `148.3_INIVELNAL_DICI_M_26` con `percent_change` |
| Líneas de crédito de la pyme | PostgreSQL local (`pyme_db`) | Foto diaria | **Dataset simulado** de una pyme ficticia |

Las tres APIs son públicas y no requieren token. Los datos de la pyme son ficticios, porque los datos financieros de una empresa real no son públicos.

## Modelo de datos

### Capa raw (cargada por el DAG)

| Tabla | Contenido |
|---|---|
| `raw_cotizaciones` | Dólar oficial y mayorista, por día hábil |
| `raw_tasas_pyme` | TNA y TEM de las tres series PyME, por mes |
| `raw_inflacion` | Inflación mensual en % |
| `raw_lineas_credito` | Foto actual de las líneas de crédito de la pyme |

### Capa modelo: esquema estrella (SQL en Redshift)

| Tabla | Tipo | Granularidad |
|---|---|---|
| `dim_fecha` | Dimensión | Una fila por fecha |
| `dim_serie` | Dimensión | Una fila por serie (USD, REF, 1921, 1929, 1931, IPC) con su fuente, frecuencia y unidad |
| `dim_linea_credito` | Dimensión **SCD2** | Una fila por versión de cada línea de crédito |
| `fact_cotizacion_diaria` | Hecho | Serie × día hábil |
| `fact_tasa_mensual` | Hecho | Serie × mes |
| `fact_inflacion_mensual` | Hecho | Mes |

### Capa de consumo: data marts

| Tabla | Grano | Qué responde |
|---|---|---|
| `mart_tasa_real` | Mes × línea de crédito PyME | Tasa real del mercado, devaluación del mes, semáforo y mensaje |
| `mart_lineas_pyme` | Mes × línea de crédito de la pyme | Tasa pactada vs. mercado, spread, tasa real de la pyme y recomendación |

**Cálculos principales:**
- **TEM** (tasa efectiva mensual) = TNA × 30 / 365. Se calcula en pandas al extraer las tasas, para comparar con la inflación mensual en la misma unidad.
- **Tasa real** = (1 + TEM) / (1 + inflación) − 1 (ecuación de Fisher).
- **Devaluación mensual**: variación del dólar mayorista entre el último día hábil de cada mes.

### SCD2: historia de las condiciones de crédito

El sistema de la pyme guarda solo el estado actual: si el banco baja la tasa, el valor viejo se pisa. La SCD2 `dim_linea_credito` es el único lugar donde queda la historia:

| linea_id | tipo | tna_pactada | vigente_desde | vigente_hasta | es_actual |
|---|---|---|---|---|---|
| 1 | Adelanto en cuenta corriente | 48,00 | 2026-03-01 | 2026-07-31 | false |
| 1 | Adelanto en cuenta corriente | 44,00 | 2026-08-01 | — | true |

En cada corrida se cierra la versión vigente de las líneas que cambiaron y se abre una nueva. Si nada cambió, no se modifica nada. Es la única tabla del modelo que nunca se borra (un test lo verifica). `mart_lineas_pyme` usa la versión vigente al cierre de cada mes.

## Orquestación

El DAG `costo_financiero_pyme` corre todos los días a las 00:00 (hora de Argentina):

```
extraer_dolar              → cargar_dolar          ─┐
extraer_tasas              → cargar_tasas          ─┤
extraer_inflacion_mensual  → cargar_inflacion      ─┼─→ construir_modelo_y_mart
extraer_lineas_pyme        → cargar_lineas_pyme    ─┘
```

- **Extracción incremental:** usa `CronDataIntervalTimetable`, y cada corrida procesa su `data_interval`. El dólar pide solo el día de la corrida. Las series mensuales piden una **ventana móvil** (365 días para tasas y 400 para inflación) para capturar el dato del mes apenas se publica, aunque salga con atraso.
- **Backfill:** `start_date` el 1/10/2026 con `catchup=True`. Si Airflow estuvo apagado, recupera las corridas pendientes al volver a prenderse.
- **Reintentos:** 2 reintentos con 2 minutos de espera. Los logs de cada tarea quedan en Airflow.
- **Staging:** cada extracción se guarda en `data/raw/<fuente>/<fecha>.parquet` y la carga lee de ahí. Si una carga falla, se reintenta sin volver a llamar a la API.

## Idempotencia

Correr dos veces la misma corrida deja el mismo resultado:

- **Parquet:** un archivo por fuente y fecha, que se sobrescribe.
- **Carga en Redshift:** dentro de una transacción, se borra el rango de fechas que trajo la extracción y se vuelve a insertar (`DELETE` + `INSERT`). Para las series mensuales, se reemplaza solo desde la fecha más vieja que devolvió la API, para no borrar meses que no vuelven a venir (por ejemplo, el primer mes de la ventana de inflación, que llega vacío porque la variación necesita el mes anterior).
- **Modelo:** las tablas del modelo y los marts se reconstruyen completas desde la capa raw en cada corrida.
- **SCD2:** solo cambia si cambió alguna condición en el sistema de la pyme.

## Cómo correrlo

**Requisitos:** Docker Desktop (probado en un equipo con 8 GB de RAM), Git y, para correr los tests localmente, Python 3.13.

```bash
# 1. Clonar el repositorio
git clone https://github.com/mefaraldo/costo-financiero-pyme.git
cd costo-financiero-pyme

# 2. Configurar las variables de entorno
cp .env.example .env              # Linux / Mac
# copy .env.example .env          # Windows
# Completar en .env las credenciales de Redshift y una contraseña para la base de la pyme

# 3. Crear las carpetas que usa Airflow para logs, plugins y staging
mkdir -p logs plugins data        # Linux / Mac
# mkdir logs, plugins, data       # Windows (PowerShell)

# 4. Levantar todo (Airflow, su base interna y la base de la pyme)
docker compose up -d
```

5. Abrir **http://localhost:8080** (la primera vez tarda unos minutos en arrancar).
6. Activar el DAG `costo_financiero_pyme` con el interruptor. Arranca el backfill desde el 1/10/2026.
7. (Opcional) Simular la historia de renegociaciones de la pyme y poblar la SCD2:
   ```bash
   docker compose exec airflow python -m costos_pyme.simular_pyme
   ```
8. Ver qué quedó cargado en Redshift (capa raw, mart de tasa real, SCD2 y mart de la pyme):
   ```bash
   docker compose exec airflow python -m costos_pyme.verificar
   ```

**Tests locales:**
```bash
python -m venv .venv
.venv\Scripts\Activate.ps1        # Windows (PowerShell)
# source .venv/bin/activate       # Linux / Mac
pip install -r requirements.txt
python -m pytest -v
```

## Estructura del repositorio

```
costo-financiero-pyme/
├── .github/workflows/tests.yml     # CI: corre los tests en cada Pull Request
├── costos_pyme/
│   ├── extraccion.py               # Dólar: extracción y transformación (BCRA)
│   ├── tasas.py                    # Tasas PyME y cálculo de la TEM (BCRA)
│   ├── inflacion.py                # Inflación mensual (INDEC vía datos.gob.ar)
│   ├── pyme.py                     # Líneas de crédito desde la base de la pyme
│   ├── carga.py                    # Staging en Parquet y carga idempotente en Redshift
│   ├── redshift.py                 # Conexión a Redshift
│   ├── modelo.py                   # Ejecuta los scripts SQL del modelo (ELT)
│   ├── simular_pyme.py             # Simula las renegociaciones de la pyme
│   ├── verificar.py                # Muestra lo cargado en Redshift
│   └── sql/                        # 01-05: estrella · 06: mart · 07: SCD2 · 08: mart pyme
├── dags/costo_financiero_pyme.py   # DAG de Airflow
├── pyme_db/init.sql                # Datos iniciales de la pyme simulada
├── tests/                          # Tests unitarios
├── docker-compose.yaml
├── .env.example                    # Variables de entorno a completar (sin valores reales)
├── pytest.ini
└── requirements.txt
```

## Tests y CI

18 tests unitarios sobre las transformaciones y la preparación de las cargas. No necesitan conexión a Redshift, así que corren en GitHub Actions sin credenciales:

- **Dólar:** filtra solo las series del dólar, esquema y fecha correctos, día sin datos.
- **Tasas:** cálculo de la TEM, orden cronológico, nombre de serie, sin datos.
- **Inflación:** conversión a porcentaje, descarte de meses vacíos, sin datos.
- **Carga:** SQL de reemplazo, valores vacíos, Parquet sin duplicados, rango a reemplazar.
- **Modelo:** reemplazo del esquema, el modelo termina con un mart y la SCD2 nunca se borra.

GitHub Actions corre los tests en cada Pull Request y en cada push a `main`. El proyecto se desarrolló con un Pull Request por paso.

## Funcionalidades adicionales

| Funcionalidad | Dónde está |
|---|---|
| **Tabla SCD2** | `dim_linea_credito` (`sql/07_dim_linea_credito_scd2.sql`): historia de las condiciones de crédito de la pyme |
| **Esquema estrella** | `dim_fecha`, `dim_serie` y tres hechos con granularidad definida (`sql/01` a `sql/05`) |
| **ELT en capas** | Capa raw cargada por el DAG → modelo y marts construidos con SQL dentro de Redshift |
| **Múltiples fuentes** | BCRA (dos APIs), INDEC vía datos.gob.ar y PostgreSQL, combinadas en los marts |
| **Base SQL auxiliar** | PostgreSQL `pyme_db` en el Docker Compose, con los datos de la pyme que usa el pipeline |
| **Data marts** | `mart_tasa_real` y `mart_lineas_pyme`, creados con SQL en Redshift |
| **Múltiples PRs** | Un Pull Request por paso, cada uno con descripción y tests en verde |

## Decisiones de diseño

- **Tasas PyME en lugar de la tasa mayorista.** La serie diaria de adelantos a empresas corresponde a operaciones de $10 millones o más, a 1–7 días y con acuerdo, que no representan a una pyme. Se usan las series mensuales específicas para PyMEs, y la frecuencia diaria del pipeline la aporta el dólar.
- **Inflación oficial del INDEC** vía datos.gob.ar: es el dato oficial, está al día y permite filtrar por fechas.
- **Airflow 3.4 en configuración liviana.** El `docker-compose.yaml` oficial levanta 7 contenedores (CeleryExecutor, Redis, workers) y necesita al menos 4 GB de RAM solo para Docker. Se usa Airflow en modo `standalone` con LocalExecutor y paralelismo limitado, más PostgreSQL para su metadata.
- **Extracción separada de la transformación:** las funciones que llaman a las APIs no transforman, así las transformaciones se testean sin internet.
- **Recalcular el modelo completo en cada corrida.** Con este volumen es más simple que un modelo incremental, toma automáticamente las correcciones de las fuentes y aplica cualquier cambio de lógica a toda la historia. Con volúmenes grandes convendría un modelo incremental.
- **Semáforo pensado para no economistas:** colores y mensajes que dicen qué hacer, no qué teoría aplica.
- **Credenciales fuera del código:** todas se leen del `.env`, que no se versiona.

## Limitaciones y mejoras futuras

- La señal AMARILLO usa la **devaluación pasada** como aproximación de la esperada. Una mejora sería usar expectativas de mercado (REM del BCRA o dólar futuro).
- La tasa real usa la **inflación observada**. La inflación esperada (REM) daría una señal más anticipada.
- La devaluación de octubre no se calcula porque el backfill del dólar empieza el 1/10 y no hay cierre de septiembre.
- Mientras el modelo se reconstruye, sus tablas no están disponibles por unos segundos. En producción se construirían en tablas temporales y se reemplazarían al final.
- Las líneas de crédito de la pyme son simuladas. En un caso real se leerían del sistema de gestión de la empresa.

## Video Explicativo

[Ver el video](https://drive.google.com/file/d/1M89cNY5weX77PVIwAcsI_XT3R-36lsoS/view?usp=drive_link)