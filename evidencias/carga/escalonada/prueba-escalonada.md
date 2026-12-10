# Prueba de carga escalonada con inicio de sesión

**Aplicación:** Punto Moto, API backend (Django + DRF + SQLite, servida con Waitress, 4 hilos)
**Herramienta:** Vegeta v12.13.0
**Fecha:** 9 de diciembre de 2026
**Entorno:** PC local con Windows 11 y 7.3 GB de RAM. Cliente y servidor en el mismo equipo (`127.0.0.1:8765`). Base de datos **de prueba** con 100 productos ficticios. Durante la prueba, el equipo también descargaba las imágenes de OpenVAS.

> Esta prueba es **adicional** a la prueba base de la guía (`/health`, 10 peticiones/s durante 10 s). Se ejecutó solo sobre el entorno local propio, con escalones cortos de 10 s y pausas entre ellos, y sin intención de tumbar el servidor.

## 1. Objetivo

Medir cómo responde una operación **real del negocio con sesión iniciada** cuando la carga aumenta por escalones, y encontrar el punto en que el servidor deja de dar abasto.

## 2. Ruta probada

`GET /api/v1/catalog/search?q=...` es el buscador de productos de la pantalla de venta. Solo lee datos.

Vegeta rotó entre 4 búsquedas: `pastillas pulsar`, `filtro aceite`, `kit arrastre boxer` y `bujia`. Cada respuesta pesa unos 2.5 KB (hasta 8 productos).

Cada petición lleva **dos credenciales**:

| Capa | Cabecera | Comprobación previa |
|---|---|---|
| Credencial de la aplicación | `X-Punto-Moto-Token` | Sin ella: **401** `invalid_app_token` |
| Sesión del usuario | `Authorization: Token ...` | Sin ella: **401** `not_authenticated`; con un token falso: **401** `authentication_failed` |

El inicio de sesión (`POST /auth/login`) se hizo **una sola vez** antes de la carga. Hay dos motivos: el login está limitado a 10 intentos por minuto, y cada inicio de sesión reemplaza el token anterior.

## 3. Configuración

| Fase | Tasa | Duración | Peticiones |
|---|---|---|---|
| Calentamiento (descartado) | 5/s | 5 s | 25 |
| Escalón 1 | 10/s | 10 s | 100 |
| Escalón 2 | 25/s | 10 s | 250 |
| Escalón 3 | 50/s | 10 s | 500 |

Entre fases hubo 5 s de pausa. El calentamiento se descartó porque la prueba base mostró que las primeras peticiones son lentas (arranque en frío).

## 4. Resultados (hechos reportados por Vegeta)

| Escalón | Tasa enviada | Throughput | Éxito | Mín | Media | p50 | p90 | p95 | p99 | Máx |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 10.10/s | 10.08/s | 100 % (100 × 200) | 18 ms | 28 ms | 27 ms | 35 ms | 38 ms | 44 ms | 47 ms |
| 2 | 25.09/s | 25.02/s | 100 % (250 × 200) | 15 ms | 117 ms | 30 ms | 459 ms | 682 ms | 856 ms | 950 ms |
| 3 | 50.08/s | **43.10/s** | 100 % (500 × 200) | 31 ms | **1 079 ms** | **1 231 ms** | 1 614 ms | 1 640 ms | 1 670 ms | 1 674 ms |

En el escalón 3, Vegeta terminó de enviar a los 9.98 s, pero tuvo que **esperar 1.6 s más** por las últimas respuestas.

### Mediana de latencia segundo a segundo

| Segundo | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|---|
| Escalón 2 (25/s) | 124 | 470 | 62 | 28 | 25 | 24 | 23 | 26 | 30 | 33 |
| Escalón 3 (50/s) | 208 | 397 | 696 | 943 | 1 081 | 1 334 | 1 505 | 1 563 | 1 608 | 1 637 |

## 5. Interpretación (análisis del equipo)

**Escalón 1 (10/s): estable.** Todas las respuestas tardaron menos de 50 ms. La búsqueda cuesta unos 27 ms, frente a 10 ms de `/health`, porque consulta productos, marcas y motos, y serializa hasta 8 resultados.

**Escalón 2 (25/s): sostenible, con un pico transitorio.** La mediana se mantuvo en 30 ms, pero el p90 subió a 459 ms. La tabla por segundo explica la diferencia: el pico ocurrió **solo en los dos primeros segundos** (124 y 470 ms), y desde el segundo 3 la latencia volvió a 23–33 ms. El servidor absorbió el aumento brusco de carga y se recuperó.

**Escalón 3 (50/s): saturación.** Es el resultado más importante:
- El **throughput (43.1/s) quedó por debajo de la tasa enviada (50/s)**: el servidor no alcanzó a procesar todo lo que llegaba.
- La latencia **creció cada segundo** (de 208 ms a 1 637 ms). Es la señal típica de una **cola que se acumula**: llegan más peticiones de las que salen.
- Según la ley de Little, en promedio hubo unas **46 peticiones dentro del sistema** al mismo tiempo (43.1/s × 1.08 s), frente a solo 4 hilos de Waitress.
- No hubo errores porque Waitress **encola** las peticiones en lugar de rechazarlas. Si la carga siguiera más tiempo, la latencia seguiría creciendo hasta producir *timeouts*.

**Capacidad estimada:** unas **43 búsquedas por segundo** en este equipo y con esta configuración.

**Hipótesis sobre el límite (por verificar):** Python ejecuta un solo hilo a la vez gracias al *GIL* (Global Interpreter Lock). Aunque Waitress tiene 4 hilos, el trabajo de CPU se hace de a uno. Si cada búsqueda necesita unos 23 ms de CPU, el máximo sería 1 / 0.023 ≈ **43 por segundo**, que coincide con lo medido. Por eso agregar más hilos probablemente no aumentaría la capacidad.

**Factores que afectan los números:** Vegeta y el servidor compartían CPU y RAM, y el equipo descargaba OpenVAS al mismo tiempo. En un equipo sin otras tareas los valores podrían ser mejores.

## 6. ¿Soportaría 50 usuarios?

Hay que distinguir **peticiones por segundo** de **usuarios**. Un vendedor en el mostrador hace, como mucho, una búsqueda cada pocos segundos. Con 50 usuarios buscando una vez cada 2 segundos llegarían **25 búsquedas/s**, carga que el escalón 2 mostró sostenible.

Aun así, **no se puede afirmar** que soporte 50 usuarios en uso real:
- No se probaron **escrituras**, como ventas o movimientos de inventario. SQLite permite un solo escritor a la vez, y ahí puede estar el cuello de botella.
- Cada escalón duró solo 10 s.

En el uso previsto (un local, 1 o 2 personas a la vez), la capacidad medida supera ampliamente la necesidad.

## 7. Recomendaciones derivadas

1. **Probar escrituras** (crear ventas en una base de prueba) con 2 a 5 usuarios simultáneos, para medir los bloqueos de SQLite, que es el uso real del local.
2. Si en el futuro se necesitara más capacidad, usar **varios procesos** en lugar de más hilos (por el GIL), o **cachear** el catálogo. Hoy no es necesario para un local.
3. Repetir la prueba en un **equipo sin otras tareas** y con escalones más largos (1 minuto) para confirmar la capacidad estimada.

## 8. Evidencias

En la carpeta `evidencias/carga/escalonada/`:
- `escalon-N-XXrps-report.txt`: reporte de texto de Vegeta.
- `escalon-N-XXrps.json`: reporte en JSON.
- `escalon-N-XXrps-histograma.txt`: distribución de tiempos.
- `escalon-N-XXrps-grafica.html`: gráfica de latencia en el tiempo.
