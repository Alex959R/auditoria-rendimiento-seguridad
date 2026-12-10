"""Prepara la base de PRUEBA de Punto Moto para la prueba de carga con sesion.

- Crea un dueno de prueba con usuario y contrasena aleatorios (se guardan en
  credenciales-prueba.txt, que NO se sube al repositorio).
- Carga datos ficticios: tipos, marcas, motos y ~100 productos.
- Inicia sesion una vez y escribe targets-busqueda.txt para Vegeta.

Uso: python preparar_datos.py   (con el backend de prueba corriendo en 127.0.0.1:8765)
"""
import json
import secrets
import urllib.error
import urllib.request
from pathlib import Path

LAB = Path(__file__).resolve().parent
BASE = "http://127.0.0.1:8765/api/v1"
APP_TOKEN = (LAB / "token-prueba.txt").read_text().strip()


def api(method, path, body=None, session=None):
    headers = {"X-Punto-Moto-Token": APP_TOKEN, "Content-Type": "application/json"}
    if session:
        headers["Authorization"] = f"Token {session}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read()
            return r.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


cred_file = LAB / "credenciales-prueba.txt"
status, setup = api("GET", "/setup/status")
if setup.get("needs_owner"):
    user = "auditor_" + secrets.token_hex(3)
    password = secrets.token_urlsafe(18)
    status, res = api("POST", "/setup/owner", {
        "username": user, "first_name": "Auditor", "last_name": "Prueba", "password": password,
    })
    assert status == 201, (status, res)
    cred_file.write_text(f"{user}\n{password}\n")
    print("Dueno de prueba creado (credenciales en credenciales-prueba.txt)")
else:
    user, password = cred_file.read_text().split()[:2]
    print("El dueno de prueba ya existia")

status, res = api("POST", "/auth/login", {"username": user, "password": password})
assert status == 200, (status, res)
session = res["token"]
print("Sesion iniciada: 1 login")

status, prods = api("GET", "/products", session=session)
if prods.get("count", 0) == 0:
    cats = {}
    for name, abbr in [("Frenos", "FRE"), ("Motor", "MOT"), ("Electrico", "ELE"),
                       ("Transmision", "TRA"), ("Suspension", "SUS")]:
        cats[abbr] = api("POST", "/catalog/categories", {"name": name, "abbreviation": abbr}, session)[1]["id"]
    brands = [api("POST", "/catalog/brands", {"name": n}, session)[1]["id"]
              for n in ["Genericos Andes", "Repuestos Sol"]]
    motos = [api("POST", "/catalog/motos", {"name": n, "abbreviation": a}, session)[1]["id"]
             for n, a in [("Pulsar 180", "PUL"), ("Boxer CT 100", "BOX"), ("FZ 2.0", "FZ"),
                          ("NKD 125", "NKD"), ("Gixxer 150", "GIX")]]
    parts = [("Pastillas de freno", "FRE", 18000), ("Disco de freno", "FRE", 95000),
             ("Bujia", "ELE", 9000), ("Bombillo farola", "ELE", 7000),
             ("Filtro de aceite", "MOT", 12000), ("Empaque culata", "MOT", 15000),
             ("Kit de arrastre", "TRA", 140000), ("Cadena", "TRA", 60000),
             ("Amortiguador trasero", "SUS", 110000), ("Clutch completo", "TRA", 85000)]
    created = 0
    for pname, cat, cost in parts:
        for moto in motos:
            for i, brand in enumerate(brands):
                c = cost + i * 2000
                s, r = api("POST", "/products", {
                    "name": pname, "category": cats[cat], "brand": brand, "moto": moto,
                    "cost_price": c, "sale_price": round(c * 1.35, -3), "min_stock": 2,
                }, session)
                assert s == 201, (s, r)
                created += 1
    print(f"Datos ficticios creados: {created} productos")
else:
    print(f"Ya habia {prods['count']} productos")

searches = ["pastillas%20pulsar", "filtro%20aceite", "kit%20arrastre%20boxer", "bujia"]
lines = []
for q in searches:
    lines += [f"GET {BASE}/catalog/search?q={q}",
              f"X-Punto-Moto-Token: {APP_TOKEN}",
              f"Authorization: Token {session}", ""]
(LAB / "targets-busqueda.txt").write_text("\n".join(lines))

for q in searches:
    s, r = api("GET", f"/catalog/search?q={q}", session=session)
    print(f"Comprobacion /catalog/search?q={q} -> {s}, {len(r)} resultados")
