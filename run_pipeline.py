"""
run_pipeline.py - Lago de datos de FitnessGym 

Los datos sucios entran por BRONZE, se limpian en SILVER y se resumen en GOLD.
Despues se responden las cinco preguntas (P1 a P5).

(Cada vez empieza desde un lago vacio.)
"""
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import duckdb


# 0. PREPARACION: rutas, lago vacio y datos

RAIZ = Path(__file__).resolve().parent

DATOS = (RAIZ / "datos" / "lago").as_posix()      # aqui estan los ficheros sucios
LAGO = RAIZ / "datos" / "lake"                    # aqui se construye el lago
BRONZE = (LAGO / "bronze").as_posix()
SILVER = (LAGO / "silver").as_posix()
GOLD = (LAGO / "gold").as_posix()

# "Hoy" del prototipo: es fijo para que los resultados no cambien con los dias
HOY = "2026-12-10"
AHORA = "2026-12-10 18:00:00"
HACE_UN_MES = "2026-11-10"

inicio = time.time()

# Empezamos siempre desde un lago vacio
shutil.rmtree(LAGO, ignore_errors=True)
for carpeta in (BRONZE, SILVER, GOLD):
    Path(carpeta).mkdir(parents=True, exist_ok=True)

# Si no existen los datos sucios, los genera el otro script
if not Path(DATOS).exists():
    print("No hay datos: ejecutando generar_datos.py ...")
    subprocess.run([sys.executable, str(RAIZ / "generar_datos.py")], cwd=RAIZ, check=True)

# Conexion a DuckDB. Es una base en memoria: el lago real son los ficheros Parquet.
con = duckdb.connect()


def contar(sql):
    """Ejecuta una consulta que devuelve un solo numero (por ejemplo un COUNT)."""
    return con.execute(sql).fetchone()[0]


def titulo(texto):
    print()
    print("=" * 60)
    print(texto)
    print("=" * 60)



# 1. BRONZE: guardar los datos tal cual llegan
# Los CSV se leen todo como TEXTO (all_varchar): no se corrige nada.
# A cada fila se le anade cuando entro (fecha_ingesta) y de donde viene (fuente).

titulo("BRONZE: datos tal cual llegan")

ingesta = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

# Tipos de los ficheros JSON (los CSV no hacen falta: se leen como texto)
columnas_sesiones = ("{'_id':'VARCHAR','id_socio':'VARCHAR','rango_edad':'VARCHAR',"
                     "'tipo_tarifa':'VARCHAR','id_centro':'INTEGER','fecha_sesion':'VARCHAR',"
                     "'duracion_total_min':'INTEGER','ppm_media':'DOUBLE',"
                     "'minutos_zona_aerobica_140':'DOUBLE'}")
columnas_eventos = ("{'id_evento':'VARCHAR','id_socio':'VARCHAR','id_centro':'INTEGER',"
                    "'tipo_evento':'VARCHAR','timestamp_evento':'VARCHAR'}")

# nombre de la tabla -> como se lee el fichero
fuentes = {
    "centros": f"read_csv('{DATOS}/centros.csv', header=true, all_varchar=true)",
    "tarifas": f"read_csv('{DATOS}/tarifas.csv', header=true, all_varchar=true)",
    "socios": f"read_csv('{DATOS}/socios.csv', header=true, all_varchar=true)",
    "clases": f"read_csv('{DATOS}/clases.csv', header=true, all_varchar=true)",
    "reservas": f"read_csv('{DATOS}/reservas.csv', header=true, all_varchar=true)",
    "sesiones_pulsera": f"read_json('{DATOS}/sesiones_pulsera.jsonl', "
                        f"format='newline_delimited', columns={columnas_sesiones})",
    "eventos_tornos": f"read_json('{DATOS}/eventos_tornos.jsonl', "
                      f"format='newline_delimited', columns={columnas_eventos})",
}

for nombre, lectura in fuentes.items():
    # 1) Guardar en Parquet, con las dos columnas extra
    con.execute(f"""
        COPY (SELECT *, CAST('{ingesta}' AS TIMESTAMP) AS fecha_ingesta, '{nombre}' AS fuente
              FROM {lectura})
        TO '{BRONZE}/{nombre}.parquet' (FORMAT PARQUET)
    """)
    # 2) Crear una "vista" para poder consultarlo como si fuera una tabla
    con.execute(f"CREATE VIEW bronze_{nombre} AS "
                f"SELECT * FROM read_parquet('{BRONZE}/{nombre}.parquet')")
    print(f"  bronze_{nombre}: {contar(f'SELECT count(*) FROM bronze_{nombre}')} filas")

# Reservas + datos de su clase (centro, actividad, fecha...), todavia sin limpiar
con.execute("""
    CREATE VIEW bronze_reservas_clases AS
    SELECT r.id_reserva, r.id_socio, r.id_clase, r.estado_reserva, r.estado_pago,
           c.id_centro, c.actividad, c.fecha_sesion, c.hora_inicio, c.capacidad_max
    FROM bronze_reservas r
    JOIN bronze_clases c ON r.id_clase = c.id_clase
""")


# 2. SILVER: limpiar
#    Para cada tabla: (a) contamos cuantas filas rompen cada regla,
#                     (b) guardamos solo las buenas, con los TIPOS bien puestos,
#                     (c) SELECT DISTINCT quita las filas duplicadas,
#                     (d) PARTITION_BY crea una carpeta por fecha.

titulo("SILVER: limpieza, tipos y particion por fecha")

# ---- Centros y socios: solo ponemos los tipos, no hay reglas ----
con.execute(f"""
    COPY (SELECT CAST(id_centro AS INTEGER) AS id_centro, nombre, ciudad,
                 CAST(aforo_maximo AS INTEGER) AS aforo_maximo
          FROM bronze_centros)
    TO '{SILVER}/silver_centros.parquet' (FORMAT PARQUET)
""")
con.execute(f"""
    COPY (SELECT id_socio, nombre_completo, CAST(id_tarifa AS INTEGER) AS id_tarifa
          FROM bronze_socios)
    TO '{SILVER}/silver_socios.parquet' (FORMAT PARQUET)
""")
con.execute(f"""
    COPY (SELECT CAST(id_tarifa AS INTEGER) AS id_tarifa, nombre,
                 CAST(precio_mensual AS DECIMAL(8,2)) AS precio_mensual
          FROM bronze_tarifas)
    TO '{SILVER}/silver_tarifas.parquet' (FORMAT PARQUET)
""")
con.execute(f"CREATE VIEW silver_tarifas AS "
            f"SELECT * FROM read_parquet('{SILVER}/silver_tarifas.parquet')")
con.execute(f"CREATE VIEW silver_centros AS SELECT * FROM read_parquet('{SILVER}/silver_centros.parquet')")
con.execute(f"CREATE VIEW silver_socios AS SELECT * FROM read_parquet('{SILVER}/silver_socios.parquet')")
print("  silver_centros, silver_socios y silver_tarifas: copiados con sus tipos")

# ---- Clases ----
print("\n  silver_clases")
total = contar("SELECT count(*) FROM bronze_clases")
malas = contar("SELECT count(*) FROM bronze_clases WHERE CAST(capacidad_max AS INTEGER) <= 0")
print(f"    {total} filas en bronze")
print(f"    regla 'capacidad_max > 0': {malas} filas descartadas")

con.execute(f"""
    COPY (SELECT DISTINCT
                 CAST(id_clase AS INTEGER) AS id_clase,
                 CAST(id_centro AS INTEGER) AS id_centro,
                 actividad,
                 CAST(fecha_sesion AS DATE) AS fecha_sesion,
                 CAST(hora_inicio AS TIME) AS hora_inicio,
                 CAST(capacidad_max AS INTEGER) AS capacidad_max
          FROM bronze_clases
          WHERE CAST(capacidad_max AS INTEGER) > 0)
    TO '{SILVER}/silver_clases' (FORMAT PARQUET, PARTITION_BY (fecha_sesion))
""")
con.execute(f"CREATE VIEW silver_clases AS "
            f"SELECT * FROM read_parquet('{SILVER}/silver_clases/*/*.parquet', hive_partitioning=true)")
print(f"    -> silver_clases: {contar('SELECT count(*) FROM silver_clases')} filas")

# ---- Reservas ----
print("\n  silver_reservas_clases")
total = contar("SELECT count(*) FROM bronze_reservas_clases")
sin_socio = contar("""SELECT count(*) FROM bronze_reservas_clases
                      WHERE id_socio IS NULL OR trim(id_socio) = ''""")
estado_malo = contar("""SELECT count(*) FROM bronze_reservas_clases
                        WHERE estado_reserva IS NULL
                           OR estado_reserva NOT IN ('CONFIRMADA','CANCELADA','ASISTIDA')""")
sin_capacidad = contar("""SELECT count(*) FROM bronze_reservas_clases
                          WHERE CAST(capacidad_max AS INTEGER) <= 0""")
buenas = contar("""SELECT count(*) FROM bronze_reservas_clases
                   WHERE id_socio IS NOT NULL AND trim(id_socio) <> ''
                     AND estado_reserva IN ('CONFIRMADA','CANCELADA','ASISTIDA')
                     AND estado_pago IN ('PAGADO','PENDIENTE','REEMBOLSADO')
                     AND CAST(capacidad_max AS INTEGER) > 0""")
print(f"    {total} filas en bronze")
print(f"    regla 'id_socio no vacio': {sin_socio} filas descartadas")
print(f"    regla 'estado_reserva valido': {estado_malo} filas descartadas")
print(f"    regla 'capacidad_max > 0': {sin_capacidad} filas descartadas")

con.execute(f"""
    COPY (SELECT DISTINCT
                 id_reserva, id_socio,
                 CAST(id_clase AS INTEGER) AS id_clase,
                 CAST(id_centro AS INTEGER) AS id_centro,
                 actividad,
                 CAST(fecha_sesion AS DATE) AS fecha_sesion,
                 CAST(hora_inicio AS TIME) AS hora_inicio,
                 CAST(capacidad_max AS INTEGER) AS capacidad_max,
                 estado_reserva, estado_pago
          FROM bronze_reservas_clases
          WHERE id_socio IS NOT NULL AND trim(id_socio) <> ''
            AND estado_reserva IN ('CONFIRMADA','CANCELADA','ASISTIDA')
            AND estado_pago IN ('PAGADO','PENDIENTE','REEMBOLSADO')
            AND CAST(capacidad_max AS INTEGER) > 0)
    TO '{SILVER}/silver_reservas_clases' (FORMAT PARQUET, PARTITION_BY (fecha_sesion))
""")
con.execute(f"CREATE VIEW silver_reservas_clases AS "
            f"SELECT * FROM read_parquet('{SILVER}/silver_reservas_clases/*/*.parquet', hive_partitioning=true)")
n = contar("SELECT count(*) FROM silver_reservas_clases")
print(f"    regla 'duplicados': {buenas - n} filas descartadas")
print(f"    -> silver_reservas_clases: {n} filas")

# ---- Sesiones de pulsera ----
print("\n  silver_sesiones_pulsera")
total = contar("SELECT count(*) FROM bronze_sesiones_pulsera")
ppm_malo = contar("""SELECT count(*) FROM bronze_sesiones_pulsera
                     WHERE ppm_media IS NULL OR ppm_media NOT BETWEEN 35 AND 230""")
minutos_malos = contar("""SELECT count(*) FROM bronze_sesiones_pulsera
                          WHERE minutos_zona_aerobica_140 IS NULL OR minutos_zona_aerobica_140 < 0""")
edad_mala = contar("""SELECT count(*) FROM bronze_sesiones_pulsera
                      WHERE rango_edad IS NULL
                         OR rango_edad NOT IN ('<25','25-34','35-44','45-54','55+')""")
buenas = contar("""SELECT count(*) FROM bronze_sesiones_pulsera
                   WHERE ppm_media BETWEEN 35 AND 230
                     AND minutos_zona_aerobica_140 >= 0
                     AND rango_edad IN ('<25','25-34','35-44','45-54','55+')""")
print(f"    {total} filas en bronze")
print(f"    regla 'ppm_media entre 35 y 230': {ppm_malo} filas descartadas")
print(f"    regla 'minutos_zona_aerobica_140 >= 0': {minutos_malos} filas descartadas")
print(f"    regla 'rango_edad en el catalogo': {edad_mala} filas descartadas")

con.execute(f"""
    COPY (SELECT DISTINCT
                 _id AS id_sesion, id_socio, rango_edad, tipo_tarifa, id_centro,
                 CAST(substr(fecha_sesion, 1, 10) AS DATE) AS fecha_sesion,
                 duracion_total_min, ppm_media, minutos_zona_aerobica_140
          FROM bronze_sesiones_pulsera
          WHERE ppm_media BETWEEN 35 AND 230
            AND minutos_zona_aerobica_140 >= 0
            AND rango_edad IN ('<25','25-34','35-44','45-54','55+'))
    TO '{SILVER}/silver_sesiones_pulsera' (FORMAT PARQUET, PARTITION_BY (fecha_sesion))
""")
con.execute(f"CREATE VIEW silver_sesiones_pulsera AS "
            f"SELECT * FROM read_parquet('{SILVER}/silver_sesiones_pulsera/*/*.parquet', hive_partitioning=true)")
n = contar("SELECT count(*) FROM silver_sesiones_pulsera")
print(f"    regla 'duplicados': {buenas - n} filas descartadas")
print(f"    -> silver_sesiones_pulsera: {n} filas")

# ---- Eventos de tornos ----
print("\n  silver_eventos_acceso")
total = contar("SELECT count(*) FROM bronze_eventos_tornos")
tipo_malo = contar("""SELECT count(*) FROM bronze_eventos_tornos
                      WHERE tipo_evento IS NULL OR tipo_evento NOT IN ('ENTRADA','SALIDA')""")
buenas = contar("""SELECT count(*) FROM bronze_eventos_tornos
                   WHERE tipo_evento IN ('ENTRADA','SALIDA') AND timestamp_evento IS NOT NULL""")
print(f"    {total} filas en bronze")
print(f"    regla 'tipo_evento es ENTRADA o SALIDA': {tipo_malo} filas descartadas")

con.execute(f"""
    COPY (SELECT DISTINCT
                 id_evento, id_socio, id_centro, tipo_evento,
                 CAST(timestamp_evento AS TIMESTAMP) AS timestamp_evento,
                 CAST(substr(timestamp_evento, 1, 10) AS DATE) AS fecha_evento
          FROM bronze_eventos_tornos
          WHERE tipo_evento IN ('ENTRADA','SALIDA') AND timestamp_evento IS NOT NULL)
    TO '{SILVER}/silver_eventos_acceso' (FORMAT PARQUET, PARTITION_BY (fecha_evento))
""")
con.execute(f"CREATE VIEW silver_eventos_acceso AS "
            f"SELECT * FROM read_parquet('{SILVER}/silver_eventos_acceso/*/*.parquet', hive_partitioning=true)")
n = contar("SELECT count(*) FROM silver_eventos_acceso")
print(f"    regla 'duplicados': {buenas - n} filas descartadas")
print(f"    -> silver_eventos_acceso: {n} filas")


# 3. GOLD: una tabla pequena por pregunta, ya con la respuesta calculada

titulo("GOLD: una tabla pequena por pregunta")


def crear_gold(nombre, consulta):
    """Guarda el resultado de la consulta como Parquet y crea su vista."""
    con.execute(f"COPY ({consulta}) TO '{GOLD}/{nombre}.parquet' (FORMAT PARQUET)")
    con.execute(f"CREATE VIEW {nombre} AS SELECT * FROM read_parquet('{GOLD}/{nombre}.parquet')")
    print(f"  {nombre}: {contar(f'SELECT count(*) FROM {nombre}')} filas")


# P2: ocupacion media por centro y franja horaria (ultimo mes)
#   Paso 1 (ocupacion): por cada clase, cuantas plazas estan ocupadas.
#                       LEFT JOIN para que cuenten tambien las clases sin reservas.
#   Paso 2: se agrupa por centro y franja horaria.
crear_gold("gold_ocupacion_clases", f"""
    WITH ocupacion AS (
        SELECT c.id_clase, c.id_centro, c.hora_inicio, c.capacidad_max,
               count(r.id_reserva) FILTER (
                   WHERE r.estado_reserva IN ('CONFIRMADA','ASISTIDA')) AS plazas
        FROM silver_clases c
        LEFT JOIN silver_reservas_clases r ON c.id_clase = r.id_clase
        WHERE c.fecha_sesion BETWEEN DATE '{HACE_UN_MES}' AND DATE '{HOY}'
        GROUP BY c.id_clase, c.id_centro, c.hora_inicio, c.capacidad_max
    )
    SELECT ce.nombre AS centro,
           CASE WHEN extract(hour FROM o.hora_inicio) < 12 THEN 'Mañana (<12h)'
                WHEN extract(hour FROM o.hora_inicio) < 17 THEN 'Mediodía (12h-17h)'
                ELSE 'Tarde/Noche (>=17h)' END AS franja_horaria,
           count(*) AS num_clases,
           round(avg(o.plazas * 100.0 / o.capacidad_max), 2) AS ocupacion_media_pct
    FROM ocupacion o
    JOIN silver_centros ce ON o.id_centro = ce.id_centro
    GROUP BY ce.nombre, franja_horaria
""")

# P3: minutos medios en zona aerobica por rango de edad
crear_gold("gold_rendimiento_edad", """
    SELECT rango_edad,
           count(*) AS num_sesiones,
           round(avg(ppm_media), 2) AS ppm_media_prom,
           round(avg(minutos_zona_aerobica_140), 2) AS min_aerobico_prom
    FROM silver_sesiones_pulsera
    GROUP BY rango_edad
""")

# P4: media y cuartiles (Q1, mediana, Q3) por tarifa
crear_gold("gold_rendimiento_tarifa", """
    SELECT t.nombre AS tarifa,
           count(*) AS num_sesiones,
           round(avg(s.ppm_media), 2) AS ppm_prom,
           round(quantile_cont(s.ppm_media, 0.25), 2) AS ppm_q1,
           round(quantile_cont(s.ppm_media, 0.50), 2) AS ppm_mediana,
           round(quantile_cont(s.ppm_media, 0.75), 2) AS ppm_q3,
           round(avg(s.minutos_zona_aerobica_140), 2) AS min_aerobico_prom,
           round(quantile_cont(s.minutos_zona_aerobica_140, 0.25), 2) AS min_q1,
           round(quantile_cont(s.minutos_zona_aerobica_140, 0.50), 2) AS min_mediana,
           round(quantile_cont(s.minutos_zona_aerobica_140, 0.75), 2) AS min_q3
    FROM silver_sesiones_pulsera s
    JOIN silver_socios so ON s.id_socio = so.id_socio
    JOIN silver_tarifas t ON so.id_tarifa = t.id_tarifa
    GROUP BY t.nombre
""")

# P5: aforo actual por centro
#   saldo = entradas - salidas del dia de hoy hasta AHORA
#   aforo_actual = el saldo, pero siempre entre 0 y el aforo maximo del centro
crear_gold("gold_aforo_actual_centro", f"""
    SELECT id_centro, centro, aforo_maximo, saldo,
           greatest(0, least(aforo_maximo, saldo)) AS aforo_actual
    FROM (
        SELECT ce.id_centro, ce.nombre AS centro, ce.aforo_maximo,
               CAST(coalesce(sum(CASE WHEN e.tipo_evento = 'ENTRADA' THEN 1
                                      WHEN e.tipo_evento = 'SALIDA' THEN -1
                                      ELSE 0 END), 0) AS INTEGER) AS saldo
        FROM silver_centros ce
        LEFT JOIN silver_eventos_acceso e
               ON e.id_centro = ce.id_centro
              AND e.fecha_evento = DATE '{HOY}'
              AND e.timestamp_evento <= TIMESTAMP '{AHORA}'
        GROUP BY ce.id_centro, ce.nombre, ce.aforo_maximo
    )
""")


# 4. LAS CINCO PREGUNTAS: ejecutar, medir el tiempo y mostrar el resultado

titulo("LAS CINCO PREGUNTAS")


def responder(nombre, consulta):
    t0 = time.time()
    resultado = con.execute(consulta)
    filas = resultado.fetchall()
    milisegundos = (time.time() - t0) * 1000

    print(f"\n{nombre}")
    print("  " + " | ".join(col[0] for col in resultado.description))
    for fila in filas[:20]:
        print("  " + " | ".join(str(valor) for valor in fila))
    print(f"  -> {len(filas)} filas en {milisegundos:.1f} ms")


responder("P1 (detalle): reserva del socio S-0224 en Spinning el 20/12/2026", """
    SELECT s.id_socio, s.nombre_completo, ce.nombre AS centro, r.actividad,
           r.fecha_sesion, r.hora_inicio, r.id_reserva, r.estado_reserva, r.estado_pago
    FROM silver_reservas_clases r
    JOIN silver_socios s ON r.id_socio = s.id_socio
    JOIN silver_centros ce ON r.id_centro = ce.id_centro
    WHERE r.id_socio = 'S-0224' AND r.actividad = 'Spinning'
      AND r.fecha_sesion = DATE '2026-12-20'
    ORDER BY r.hora_inicio, r.id_reserva
""")

responder("P2 (resumen): ocupacion media por centro y franja horaria", """
    SELECT * FROM gold_ocupacion_clases
    ORDER BY centro, ocupacion_media_pct DESC
""")

responder("P3 (resumen): minutos en zona aerobica (>140 ppm) por rango de edad", """
    SELECT * FROM gold_rendimiento_edad
    ORDER BY rango_edad
""")

responder("P4 (cruce): media y cuartiles por tarifa", """
    SELECT * FROM gold_rendimiento_tarifa
    ORDER BY tarifa
""")

responder(f"P5 (segundos): aforo actual en Vigo ({AHORA})", """
    SELECT centro, aforo_maximo, saldo, aforo_actual
    FROM gold_aforo_actual_centro
    WHERE centro = 'Vigo'
""")

print(f"\nPipeline completo en {time.time() - inicio:.1f} s")
