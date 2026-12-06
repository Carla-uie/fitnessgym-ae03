"""benchmark_escala.py - ¿Cuánto tarda DuckDB con el volumen de un año?"""
import shutil, time
from pathlib import Path
import duckdb

DIR = Path("datos/escala")
shutil.rmtree(DIR, ignore_errors=True)
DIR.mkdir(parents=True)
D = DIR.as_posix()

N_EVENTOS = 32000 * 365
N_SESIONES = 5000 * 365
N_SOCIOS = 40000
INI = 1767225600 * 1000000        # 2026-01-01 00:00:00 UTC, en microsegundos

con = duckdb.connect()
inicio = time.time()

def paso(nombre, sql):
    t0 = time.time()
    con.execute(sql).fetchall()
    print(f"{nombre}: {time.time() - t0:.1f} s")

# BRONZE sintético
paso("bronze eventos", f"""
    COPY (SELECT 'E-' || i AS id_evento,
                 'S-' || lpad(CAST(1 + hash(i) % {N_SOCIOS} AS VARCHAR), 5, '0') AS id_socio,
                 CAST(1 + hash(i * 7) % 5 AS INTEGER) AS id_centro,
                 CASE WHEN i % 2 = 0 THEN 'ENTRADA' ELSE 'SALIDA' END AS tipo_evento,
                 make_timestamp({INI} + i * 2700000) AS timestamp_evento
          FROM range({N_EVENTOS}) t(i))
    TO '{D}/bronze_eventos.parquet' (FORMAT PARQUET)""")

paso("bronze sesiones", f"""
    COPY (SELECT 'SES-' || i AS id_sesion,
                 'S-' || lpad(CAST(1 + hash(i) % {N_SOCIOS} AS VARCHAR), 5, '0') AS id_socio,
                 ['<25','25-34','35-44','45-54','55+'][1 + CAST(hash(i * 3) % 5 AS INTEGER)] AS rango_edad,
                 CAST(80 + hash(i * 5) % 110 AS DOUBLE) AS ppm_media,
                 CAST(hash(i * 11) % 50 AS DOUBLE) AS minutos_zona_aerobica_140,
                 DATE '2026-01-01' + CAST(i % 365 AS INTEGER) AS fecha_sesion
          FROM range({N_SESIONES}) t(i))
    TO '{D}/bronze_sesiones.parquet' (FORMAT PARQUET)""")

paso("bronze socios y tarifas", f"""
    COPY (SELECT 'S-' || lpad(CAST(i + 1 AS VARCHAR), 5, '0') AS id_socio,
                 CASE WHEN i % 4 = 0 THEN 2 ELSE 1 END AS id_tarifa
          FROM range({N_SOCIOS}) t(i))
    TO '{D}/bronze_socios.parquet' (FORMAT PARQUET)""")
paso("tarifas", f"""
    COPY (SELECT * FROM (VALUES (1, 'Básica'), (2, 'Entrenador Personal')) t(id_tarifa, nombre))
    TO '{D}/bronze_tarifas.parquet' (FORMAT PARQUET)""")

# SILVER: reglas + DISTINCT + partición por fecha
paso("silver eventos", f"""
    COPY (SELECT DISTINCT id_evento, id_socio, id_centro, tipo_evento, timestamp_evento,
                 CAST(timestamp_evento AS DATE) AS fecha_evento
          FROM read_parquet('{D}/bronze_eventos.parquet')
          WHERE tipo_evento IN ('ENTRADA', 'SALIDA'))
    TO '{D}/silver_eventos' (FORMAT PARQUET, PARTITION_BY (fecha_evento))""")

paso("silver sesiones", f"""
    COPY (SELECT DISTINCT *
          FROM read_parquet('{D}/bronze_sesiones.parquet')
          WHERE ppm_media BETWEEN 35 AND 230 AND minutos_zona_aerobica_140 >= 0)
    TO '{D}/silver_sesiones' (FORMAT PARQUET, PARTITION_BY (fecha_sesion))""")

SES = f"read_parquet('{D}/silver_sesiones/*/*.parquet', hive_partitioning=true)"
EVE = f"read_parquet('{D}/silver_eventos/*/*.parquet', hive_partitioning=true)"

# GOLD: P3, P4 (con cruce) y P5
paso("gold P3", f"""SELECT rango_edad, count(*), avg(minutos_zona_aerobica_140)
                    FROM {SES} GROUP BY rango_edad""")
paso("gold P4", f"""SELECT t.nombre, count(*), quantile_cont(s.ppm_media, 0.5),
                           quantile_cont(s.minutos_zona_aerobica_140, 0.5)
                    FROM {SES} s
                    JOIN read_parquet('{D}/bronze_socios.parquet') so ON s.id_socio = so.id_socio
                    JOIN read_parquet('{D}/bronze_tarifas.parquet') t ON so.id_tarifa = t.id_tarifa
                    WHERE s.fecha_sesion >= DATE '2026-11-20'
                    GROUP BY t.nombre""")
paso("gold P5", f"""SELECT id_centro,
                           sum(CASE WHEN tipo_evento = 'ENTRADA' THEN 1 ELSE -1 END)
                    FROM {EVE}
                    WHERE fecha_evento = DATE '2026-12-10'
                      AND timestamp_evento <= TIMESTAMP '2026-12-10 18:00:00'
                    GROUP BY id_centro""")

print(f"\nTotal: {time.time() - inicio:.1f} s")