# Auditoría de rendimiento y seguridad: Punto Moto

Actividad práctica: **Pruebas de carga y seguridad de una aplicación web**.
Programa: **Análisis y Desarrollo de Software**.

## Integrantes

| Integrante | Rol principal |
|---|---|
| Jhon Alex Rosero Gallego - Andres Fernando Vidal | Prueba de carga con Vegeta, análisis y documentación |
| Juan David Cabrera Jaller - Cesar Agusto Paz | Prueba de seguridad con OpenVAS |

Los dos integrantes comprendemos ambas pruebas y podemos explicarlas en la sustentación.

## Aplicación evaluada

**Punto Moto** es un sistema de gestión para una tienda y taller de motos: una aplicación de escritorio (Tauri + React) que consume una **API local en Django** (Django REST Framework + SQLite, servida con Waitress).

- **Alcance autorizado:** la API backend de nuestra propia aplicación, ejecutada **solo en nuestro equipo** (`127.0.0.1:8765`), con una **base de datos de prueba** con datos ficticios.
- No se probó ningún sistema de terceros.

## Herramientas elegidas

| Prueba | Herramienta | Bonificación |
|---|---|---|
| Carga | **Vegeta v12.13.0** | +5 % |
| Seguridad | **OpenVAS (Greenbone Community Edition)** en Docker | +5 % |

## Contenido del repositorio

```text
auditoria-rendimiento-seguridad/
├── README.md
├── documento/
│   └── informe-tecnico.pdf            Informe técnico completo
├── evidencias/
│   ├── carga/
│   │   ├── vegeta-results.json        Reporte JSON de la prueba base (pedido por la guía)
│   │   ├── prueba-base/               GET /api/v1/health, 10 peticiones/s durante 10 s
│   │   ├── escalonada/                GET /api/v1/catalog/search con sesión, 10 → 25 → 50 peticiones/s
│   │   └── scripts/                   Script que preparó los datos ficticios de prueba
│   └── seguridad/
│       ├── controles-manuales.txt     Comprobación de controles de acceso de la API
│       └── informe-openvas.pdf        Reporte exportado de OpenVAS (a cargo de Juan)
├── guia-reproducir-pruebas.md         Pasos para repetir las pruebas
```

Cada prueba de carga incluye el reporte de texto de Vegeta (`*-report.txt`), el JSON (`*.json`), el histograma de latencias (`*-histograma.txt`) y la gráfica de latencia en HTML y PNG.

## Resumen de resultados de carga

| Prueba | Peticiones | Éxito | Mediana (p50) | p95 |
|---|---|---|---|---|
| Base: `/health` a 10/s | 100 | 100 % | 10 ms | 85 ms |
| Búsqueda con sesión a 10/s | 100 | 100 % | 27 ms | 38 ms |
| Búsqueda con sesión a 25/s | 250 | 100 % | 30 ms | 682 ms |
| Búsqueda con sesión a 50/s | 500 | 100 % | 1 231 ms | 1 640 ms (saturación) |

## Seguridad del repositorio

Este repositorio **no contiene** contraseñas, tokens, credenciales ni datos reales. La credencial de la aplicación y el usuario de prueba se generaron al azar para la prueba y se guardaron fuera del repositorio. Los archivos de objetivos de Vegeta, que llevaban esas credenciales, no se incluyen.
