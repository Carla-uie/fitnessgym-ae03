import csv, json, random
from datetime import date, datetime, timedelta
from pathlib import Path

random.seed(42)
AHORA = datetime(2026, 12, 10, 18, 0)   # "hoy" fijo para el prototipo
Path("datos/limpio").mkdir(parents=True, exist_ok=True)
Path("datos/lago").mkdir(parents=True, exist_ok=True)

CENTROS = [[1, "Vigo", "Vigo", 350], [2, "A Coruña", "A Coruña", 400],
           [3, "Santiago", "Santiago de Compostela", 300],
           [4, "Pontevedra", "Pontevedra", 250], [5, "Ourense", "Ourense", 250]]
TARIFAS = [[1, "Básica", 29.90], [2, "Entrenador Personal", 59.90]]
ACTIVIDADES = ["Spinning", "Pilates", "HIIT", "Yoga", "BodyPump"]

def guardar_csv(ruta, cabecera, filas):
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cabecera)
        w.writerows(filas)

def guardar_csv_dict(ruta, filas):
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)

def guardar_jsonl(ruta, docs):
    with open(ruta, "w", encoding="utf-8") as f:
        for d in docs:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")

def rango_edad(nac):
    edad = 2026 - nac.year
    if edad < 25: return "<25"
    if edad < 35: return "25-34"
    if edad < 45: return "35-44"
    if edad < 55: return "45-54"
    return "55+"

# ---------- SOCIOS (2000) ----------
socios = []
for n in range(1, 2001):
    nac = date(random.randint(1955, 2008), random.randint(1, 12), random.randint(1, 28))
    tarifa = 2 if random.random() < 0.25 else 1
    alta = date(2024, 1, 1) + timedelta(days=random.randint(0, 700))
    socios.append([f"S-{n:04d}", f"Socio {n}", f"socio{n:04d}@fitnessgym.test",
                   nac, tarifa, "true", alta])

# ---------- CLASES (10 nov - 31 dic) ----------
clases = []
dia = date(2026, 11, 10)
while dia <= date(2026, 12, 31):
    for c in CENTROS:
        for hora in random.sample([7, 12, 18, 19, 20], 3):
            clases.append([len(clases) + 1, c[0], random.choice(ACTIVIDADES),
                           dia, f"{hora:02d}:00", 60, random.randint(15, 30)])
    dia += timedelta(days=1)
# clase forzada para la pregunta P1
clases.append([len(clases) + 1, 1, "Spinning", date(2026, 12, 20), "18:30", 60, 20])
id_forzada = len(clases)

# ---------- RESERVAS (5000) ----------
pares = [("S-0224", id_forzada, "CONFIRMADA", "PENDIENTE")]   # reserva forzada de P1
usados = {("S-0224", id_forzada)}
plazas = {id_forzada: 1}
while len(pares) < 5000:
    cl = random.choice(clases)
    s = random.choice(socios)[0]
    if (s, cl[0]) in usados or plazas.get(cl[0], 0) >= cl[6]:
        continue
    usados.add((s, cl[0]))
    plazas[cl[0]] = plazas.get(cl[0], 0) + 1
    if cl[3] <= AHORA.date():
        estado = random.choices(["ASISTIDA", "CANCELADA", "CONFIRMADA"], [70, 15, 15])[0]
    else:
        estado = random.choices(["CONFIRMADA", "CANCELADA"], [90, 10])[0]
    pago = "PAGADO" if random.random() < 0.88 else "PENDIENTE"
    pares.append((s, cl[0], estado, pago))

reservas = []
for i, (s, idc, est, pago) in enumerate(pares, 1):
    fecha = datetime.combine(clases[idc - 1][3], datetime.min.time()) - timedelta(days=3, hours=-10)
    reservas.append({"id_reserva": i, "id_socio": s, "id_clase": idc,
                     "fecha_reserva": fecha.strftime("%Y-%m-%d %H:%M:%S"),
                     "estado_reserva": est, "estado_pago": pago})

# ---------- SESIONES DE PULSERA (5000, un resumen por sesión) ----------
sesiones = []
for n in range(1, 5001):
    s = random.choice(socios)
    dur = random.choice([30, 45, 60, 75])
    ppm = round(min(max(random.gauss(132 if s[4] == 1 else 142, 10), 80), 190), 1)
    zona = round(dur * min(max((ppm - 100) / 60, 0.05), 0.9), 1)
    dia_s = date(2026, 11, 10) + timedelta(days=random.randint(0, 30))
    sesiones.append({
        "_id": f"SES-{n:05d}", "id_socio": s[0], "rango_edad": rango_edad(s[3]),
        "tipo_tarifa": "BASICA" if s[4] == 1 else "ENTRENADOR_PERSONAL",
        "id_centro": random.randint(1, 5), "fecha_sesion": f"{dia_s}T18:00:00Z",
        "duracion_total_min": dur, "ppm_media": ppm,
        "minutos_zona_aerobica_140": zona})

# ---------- EVENTOS DE TORNOS (solo lago) ----------
ev = []
for _ in range(5000):
    c = random.choices([1, 2, 3, 4, 5], [35, 25, 15, 13, 12])[0]
    entrada = datetime(2026, 12, random.randint(3, 10), random.randint(7, 21), random.randint(0, 59))
    if entrada > AHORA:
        continue
    s = random.choice(socios)[0]
    ev.append((entrada, c, s, "ENTRADA"))
    salida = entrada + timedelta(minutes=random.randint(40, 120))
    if salida <= AHORA:                    # si no, sigue dentro
        ev.append((salida, c, s, "SALIDA"))
ev.sort()
eventos = [{"id_evento": f"E-{i:06d}", "id_socio": s, "id_centro": c,
            "tipo_evento": t, "timestamp_evento": ts.strftime("%Y-%m-%d %H:%M:%S")}
           for i, (ts, c, s, t) in enumerate(ev, 1)]

# ---------- PAGOS DE CUOTA (3 meses por socio) ----------
pagos = []
for s in socios:
    for mes in (10, 11, 12):
        pagos.append([len(pagos) + 1, s[0], date(2026, mes, 1),
                      59.90 if s[4] == 2 else 29.90,
                      random.choice(["TARJETA", "SEPA"]),
                      "PAGADO" if random.random() < 0.95 else "PENDIENTE"])

# ---------- SUCIEDAD (solo para el lago) ----------
def ensuciar(filas, clave, cambios):
    extra = []
    for f in filas:
        if random.random() < 0.02:                 # 2 % de filas malas nuevas
            g = dict(f)
            g[clave] = f"{f[clave]}-X"
            g.update(random.choice(cambios))
            extra.append(g)
    extra += [dict(f) for f in random.sample(filas, len(filas) // 100)]  # 1 % duplicados
    return filas + extra

reservas_sucias = ensuciar(reservas, "id_reserva",
                           [{"id_socio": ""}, {"estado_reserva": "??"}])
sesiones_sucias = ensuciar(sesiones, "_id",
                           [{"ppm_media": 300}, {"minutos_zona_aerobica_140": -3.0},
                            {"rango_edad": None}])
eventos_sucios = ensuciar(eventos, "id_evento",
                          [{"tipo_evento": "ENTRDA"}, {"tipo_evento": None}])

# ---------- GUARDAR ----------
cab_centros = ["id_centro", "nombre", "ciudad", "aforo_maximo"]
cab_tarifas = ["id_tarifa", "nombre", "precio_mensual"]
cab_socios = ["id_socio", "nombre_completo", "email", "fecha_nacimiento",
              "id_tarifa", "estado_activo", "fecha_alta"]
cab_clases = ["id_clase", "id_centro", "actividad", "fecha_sesion",
              "hora_inicio", "duracion_min", "capacidad_max"]
cab_pagos = ["id_pago", "id_socio", "fecha_pago", "importe", "metodo_pago", "estado_pago"]

L, G = Path("datos/limpio"), Path("datos/lago")
guardar_csv(L / "centros.csv", cab_centros, CENTROS)
guardar_csv(L / "tarifas.csv", cab_tarifas, TARIFAS)
guardar_csv(L / "socios.csv", cab_socios, socios)
guardar_csv(L / "clases.csv", cab_clases, clases)
guardar_csv_dict(L / "reservas.csv", reservas)
guardar_csv(L / "pagos.csv", cab_pagos, pagos)
guardar_jsonl(L / "sesiones_pulsera.jsonl", sesiones)

guardar_csv(G / "centros.csv", cab_centros, CENTROS)
guardar_csv(G / "tarifas.csv", cab_tarifas, TARIFAS)
guardar_csv(G / "socios.csv", cab_socios, socios)
guardar_csv(G / "clases.csv", cab_clases, clases)
guardar_csv_dict(G / "reservas.csv", reservas_sucias)
guardar_jsonl(G / "sesiones_pulsera.jsonl", sesiones_sucias)
guardar_jsonl(G / "eventos_tornos.jsonl", eventos_sucios)

print("Socios", len(socios), "| Clases", len(clases), "| Reservas", len(reservas),
      "| Pagos", len(pagos), "| Sesiones", len(sesiones), "| Eventos", len(eventos))
print("Con suciedad -> reservas", len(reservas_sucias), "sesiones", len(sesiones_sucias),
      "eventos", len(eventos_sucios))