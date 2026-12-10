# Guía para reproducir las pruebas: carga con Vegeta y controles de seguridad

Guía paso a paso para que **Juan** repita en su equipo las pruebas que hizo Alex, sin OpenVAS. Todo se ejecuta **en tu propio PC**, contra `127.0.0.1`, con una base de datos de prueba y datos ficticios.

> **Antes de empezar.** Nunca subas a GitHub los archivos `token-prueba.txt`, `credenciales-prueba.txt`, `targets*.txt` ni `*.bin`: contienen credenciales. Solo se suben los reportes (`.txt`, `.json`, `.html`, `.png`).

---

## 0. Requisitos

- El repositorio de Punto Moto clonado (carpeta `tienda_mecanico`).
- Python 3.12 o superior.
- Windows con PowerShell.

Si aún no tienes el entorno del backend, desde `tienda_mecanico\backend` ejecuta:

```powershell
python -m venv .venv
```

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

---

## 1. Instalar Vegeta

1. Descarga `vegeta_12.13.0_windows_amd64.zip` y `vegeta_12.13.0_checksums.txt` desde la página oficial: https://github.com/tsenart/vegeta/releases/tag/v12.13.0
2. Crea la carpeta `C:\Users\<tu usuario>\tools\vegeta` y pon ahí los dos archivos.
3. **Verifica el checksum.** Así compruebas que el archivo no fue alterado; te lo pueden preguntar en la sustentación:

```powershell
cd $env:USERPROFILE\tools\vegeta
```

```powershell
(Get-FileHash vegeta_12.13.0_windows_amd64.zip -Algorithm SHA256).Hash.ToLower()
```

```powershell
Select-String vegeta_12.13.0_checksums.txt -Pattern windows_amd64.zip
```

Los dos valores deben ser **idénticos**.

4. Descomprime y prueba:

```powershell
Expand-Archive vegeta_12.13.0_windows_amd64.zip . -Force
```

```powershell
.\vegeta.exe -version
```

---

## 2. Preparar el laboratorio

Crea una carpeta de trabajo **fuera del repositorio**, con una subcarpeta para la base de datos de prueba:

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\auditoria-lab\data"
```

Genera una **credencial de prueba aleatoria** para la aplicación. Esta credencial reemplaza a la que Tauri genera al abrir el programa:

```powershell
$tok = -join ((48..57) + (97..122) | Get-Random -Count 40 | ForEach-Object { [char]$_ }); Set-Content -NoNewline -Encoding ascii "$env:USERPROFILE\auditoria-lab\token-prueba.txt" $tok
```

---

## 3. Arrancar el backend como en producción

Abre una **terminal nueva** y déjala abierta durante todas las pruebas. Este comando arranca el backend con **Waitress**, el servidor real de la aplicación, no con `runserver`. Usa la credencial de prueba y la carpeta de datos temporal, así que **no toca tus datos de desarrollo**.

```powershell
$env:PUNTO_MOTO_TOKEN = Get-Content -Raw "$env:USERPROFILE\auditoria-lab\token-prueba.txt"; $env:PUNTO_MOTO_DATA_DIR = "$env:USERPROFILE\auditoria-lab\data"; cd <ruta>\tienda_mecanico\backend; .\.venv\Scripts\python.exe run.py --port 8765
```

Debe mostrar: `Punto Moto backend escuchando en http://127.0.0.1:8765`.

**Para la sustentación:** se prueba la **API backend** porque Vegeta solo trabaja con servicios de red. La ventana de escritorio no es un servicio de red.

---

## 4. Prueba de carga base (configuración de la guía)

Abre **otra terminal**. Primero crea el archivo de objetivos: la petición que Vegeta va a repetir.

```powershell
cd $env:USERPROFILE\auditoria-lab
```

```powershell
$t = Get-Content -Raw token-prueba.txt; Set-Content -Encoding ascii targets.txt "GET http://127.0.0.1:8765/api/v1/health`nX-Punto-Moto-Token: $t`n"
```

Ejecuta la prueba: **10 peticiones por segundo durante 10 segundos**, es decir, 100 peticiones.

```powershell
C:\Users\$env:USERNAME\tools\vegeta\vegeta.exe attack '-targets=targets.txt' '-rate=10/s' '-duration=10s' '-output=base.bin'
```

> **Importante: las comillas.** PowerShell 5.1 parte en el punto los argumentos del tipo `-targets=targets.txt` y Vegeta no encuentra el archivo. Por eso cada argumento va entre comillas simples.

Genera los reportes:

```powershell
C:\Users\$env:USERNAME\tools\vegeta\vegeta.exe report base.bin
```

```powershell
C:\Users\$env:USERNAME\tools\vegeta\vegeta.exe report '-type=json' '-output=base.json' base.bin
```

```powershell
C:\Users\$env:USERNAME\tools\vegeta\vegeta.exe report '-type=hist[0,10ms,20ms,50ms,100ms,250ms,500ms]' base.bin
```

```powershell
C:\Users\$env:USERNAME\tools\vegeta\vegeta.exe plot '-output=base-grafica.html' base.bin
```

**Por qué `/health`:** solo lee datos, no requiere sesión de usuario y hace una consulta a SQLite (`SELECT 1`). Así mide el recorrido completo: Waitress → middleware de seguridad → Django → base de datos.

### Cómo leer el reporte

| Línea | Qué mirar |
|---|---|
| `Requests [total, rate, throughput]` | Si el *throughput* es menor que el *rate*, el servidor no dio abasto |
| `Latencies [min, mean, 50, 90, 95, 99, max]` | La **mediana (50)** y el **p95** dicen más que el promedio (*mean*) |
| `Success [ratio]` | Porcentaje de respuestas correctas |
| `Status Codes` | Debe salir `200:100`. Un `401` significa que falta la credencial |

**Resultado de Alex, para comparar:** 100 de 100 con 200, mediana de 10.2 ms, promedio de 25.8 ms, máximo de 489 ms. Las 5 peticiones más lentas fueron las 5 primeras, por el **arranque en frío**. Tus números serán parecidos, no idénticos: depende del equipo.

---

## 5. Prueba escalonada con inicio de sesión

### 5.1 Preparar datos y sesión

Copia el script `evidencias/carga/scripts/preparar_datos.py` del repositorio de la auditoría a tu carpeta `auditoria-lab`, y ejecútalo con el Python del backend:

```powershell
<ruta>\tienda_mecanico\backend\.venv\Scripts\python.exe $env:USERPROFILE\auditoria-lab\preparar_datos.py
```

El script:
- Crea un dueño de prueba con usuario y contraseña **aleatorios**, guardados en `credenciales-prueba.txt`.
- Carga **100 productos ficticios**: 10 repuestos × 5 motos × 2 marcas.
- Inicia sesión **una sola vez** y escribe `targets-busqueda.txt` con 4 búsquedas.

El login se hace una sola vez y no dentro de la carga por dos razones: está limitado a **10 intentos por minuto**, y cada login **reemplaza** el token anterior.

### 5.2 Ejecutar los escalones

Ruta probada: `GET /api/v1/catalog/search`, el buscador de la pantalla de venta.

```powershell
C:\Users\$env:USERNAME\tools\vegeta\vegeta.exe attack '-targets=targets-busqueda.txt' '-rate=5/s' '-duration=5s' '-output=escalon-0-calentamiento.bin'
```

Espera 5 segundos entre escalones:

```powershell
C:\Users\$env:USERNAME\tools\vegeta\vegeta.exe attack '-targets=targets-busqueda.txt' '-rate=10/s' '-duration=10s' '-output=escalon-1-10rps.bin'
```

```powershell
C:\Users\$env:USERNAME\tools\vegeta\vegeta.exe attack '-targets=targets-busqueda.txt' '-rate=25/s' '-duration=10s' '-output=escalon-2-25rps.bin'
```

```powershell
C:\Users\$env:USERNAME\tools\vegeta\vegeta.exe attack '-targets=targets-busqueda.txt' '-rate=50/s' '-duration=10s' '-output=escalon-3-50rps.bin'
```

Ve el reporte de cada escalón cambiando el nombre del archivo:

```powershell
C:\Users\$env:USERNAME\tools\vegeta\vegeta.exe report escalon-1-10rps.bin
```

- **El calentamiento se descarta:** sirve para que el arranque en frío no ensucie los resultados.
- **No subas de 50/s:** no se busca tumbar el servidor.

### Cómo interpretar

| Escalón | Resultado de Alex | Lectura |
|---|---|---|
| 10/s | Throughput 10.08/s, mediana de 27 ms | Estable |
| 25/s | Throughput 25.02/s, mediana de 30 ms, pico solo en los 2 primeros segundos | Sostenible |
| 50/s | **Throughput 43.1/s**, mediana de **1.2 s**, latencia que sube cada segundo | **Saturado**: las peticiones se acumulan en cola |

Conceptos que debes poder explicar:
- **Throughput menor que la tasa enviada** significa que el servidor no alcanza a procesar todo.
- **Latencia que crece segundo a segundo** indica una cola acumulándose.
- **50 peticiones por segundo no son 50 usuarios:** un vendedor busca cada pocos segundos.
- **Hipótesis del GIL:** Python ejecuta un hilo a la vez. Por eso los 4 hilos de Waitress no se suman y la capacidad queda en unas 43 búsquedas/s.

---

## 6. Pruebas de seguridad manuales (sin OpenVAS)

Estas pruebas comprueban los **controles de acceso** de la API. Ejecútalas con el backend corriendo.

Primero carga la credencial de prueba en una variable:

```powershell
$t = Get-Content -Raw "$env:USERPROFILE\auditoria-lab\token-prueba.txt"
```

### 6.1 Sin credencial de la aplicación → debe responder 401

```powershell
curl.exe -s -w "  HTTP %{http_code}`n" http://127.0.0.1:8765/api/v1/health
```

Esperado: `401` con `invalid_app_token`.

### 6.2 Con credencial correcta → 200

```powershell
curl.exe -s -w "  HTTP %{http_code}`n" -H "X-Punto-Moto-Token: $t" http://127.0.0.1:8765/api/v1/health
```

Esperado: `200` con `{"status":"ok",...}`.

### 6.3 Ruta de negocio sin sesión de usuario → 401

```powershell
curl.exe -s -w "  HTTP %{http_code}`n" -H "X-Punto-Moto-Token: $t" "http://127.0.0.1:8765/api/v1/catalog/search?q=bujia"
```

Esperado: `401` con `not_authenticated`.

### 6.4 Token de sesión falso → 401

```powershell
curl.exe -s -w "  HTTP %{http_code}`n" -H "X-Punto-Moto-Token: $t" -H "Authorization: Token tokenfalso123" "http://127.0.0.1:8765/api/v1/catalog/search?q=bujia"
```

Esperado: `401` con `authentication_failed`.

### 6.5 Host no permitido → 400

Simula que alguien llega a la API con otro nombre de servidor:

```powershell
curl.exe -s -o NUL -w "HTTP %{http_code}`n" -H "Host: atacante.com" -H "X-Punto-Moto-Token: $t" http://127.0.0.1:8765/api/v1/health
```

Esperado: `400`. Django lo rechaza porque `ALLOWED_HOSTS` solo permite `127.0.0.1` y `localhost`.

### 6.6 Origen no permitido (CORS) → 403

Simula una página web maliciosa que intenta llamar a la API desde el navegador:

```powershell
curl.exe -s -w "  HTTP %{http_code}`n" -H "Origin: http://sitio-malicioso.com" -H "X-Punto-Moto-Token: $t" http://127.0.0.1:8765/api/v1/health
```

Esperado: `403` con `origin_not_allowed`.

### 6.7 Límite de intentos de login → 429

Envía 11 intentos de login con una contraseña incorrecta. Desde el intento 11 debe bloquear:

```powershell
1..11 | ForEach-Object { curl.exe -s -o NUL -w "Intento $_ -> HTTP %{http_code}`n" -X POST -H "X-Punto-Moto-Token: $t" -H "Content-Type: application/json" -d '{\"username\":\"noexiste\",\"password\":\"incorrecta\"}' http://127.0.0.1:8765/api/v1/auth/login }
```

Esperado: los primeros 10 responden `400`, porque usuario o contraseña son incorrectos, y **el 11 responde `429`** (`throttled`). Es la protección contra **fuerza bruta**.

### 6.8 La API no está expuesta en la red

```powershell
Get-NetTCPConnection -LocalPort 8765 -State Listen | Select-Object LocalAddress, LocalPort
```

Esperado: `LocalAddress` = `127.0.0.1`. La API **solo acepta conexiones del propio equipo**, así que nadie en la red Wi-Fi puede llegar a ella.

### Resumen para el informe

| # | Control | Esperado |
|---|---|---|
| 6.1 | Credencial de la aplicación | 401 |
| 6.3 | Sesión de usuario obligatoria | 401 |
| 6.4 | Token de sesión válido | 401 con token falso |
| 6.5 | Host permitido | 400 con host ajeno |
| 6.6 | Origen permitido (CORS) | 403 con origen ajeno |
| 6.7 | Límite de intentos de login | 429 en el intento 11 |
| 6.8 | Solo escucha en local | `127.0.0.1` |

Toma una **captura de la terminal** con los resultados: es evidencia para el informe.

> **Limitación que debes saber explicar:** estas pruebas comprueban controles conocidos uno por uno. **No reemplazan** a un escáner automatizado como OpenVAS, que busca miles de vulnerabilidades conocidas (CVE). Tampoco garantizan que la aplicación sea 100 % segura.

---

## 7. Al terminar

1. Detén el backend con `Ctrl + C` en su terminal.
2. Sube al repositorio solo los reportes (`.txt`, `.json`, `.html`, capturas `.png`).
3. **No subas** `token-prueba.txt`, `credenciales-prueba.txt`, `targets*.txt`, `*.bin` ni la carpeta `data`.
