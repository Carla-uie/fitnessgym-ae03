WITH detalle_sesion AS (
    SELECT s.id_socio, s.nombre_completo, c.nombre AS centro,
           cd.actividad, cd.fecha_sesion, cd.hora_inicio, cd.duracion_min,
           r.id_reserva, r.estado_reserva, r.estado_pago,
           COUNT(*) OVER (PARTITION BY cd.id_clase) AS total_reservas_sesion
    FROM reserva r
    INNER JOIN socio s ON r.id_socio = s.id_socio
    INNER JOIN clase_dirigida cd ON r.id_clase = cd.id_clase
    INNER JOIN centro c ON cd.id_centro = c.id_centro
    WHERE s.id_socio = 'S-0224'
      AND cd.actividad = 'Spinning'
      AND cd.fecha_sesion = DATE '2026-12-20'
)
SELECT * FROM detalle_sesion
ORDER BY hora_inicio ASC, id_reserva ASC;

WITH clases_ocupacion AS (
    SELECT c.nombre AS centro,
           CASE
               WHEN EXTRACT(HOUR FROM cd.hora_inicio) < 12 THEN 'Mañana (<12h)'
               WHEN EXTRACT(HOUR FROM cd.hora_inicio) < 17 THEN 'Mediodía (12h-17h)'
               ELSE 'Tarde/Noche (>=17h)'
           END AS franja_horaria,
           cd.id_clase, cd.capacidad_max,
           COUNT(r.id_reserva) FILTER (WHERE r.estado_reserva IN ('CONFIRMADA','ASISTIDA')) AS plazas_ocupadas
    FROM clase_dirigida cd
    INNER JOIN centro c ON cd.id_centro = c.id_centro
    LEFT JOIN reserva r ON cd.id_clase = r.id_clase
    WHERE cd.fecha_sesion >= DATE '2026-12-10' - INTERVAL '30 days'
      AND cd.fecha_sesion <= DATE '2026-12-10'
    GROUP BY c.nombre, franja_horaria, cd.id_clase, cd.capacidad_max
)
SELECT centro, franja_horaria,
       COUNT(*) AS num_clases,
       ROUND(AVG(plazas_ocupadas::NUMERIC / NULLIF(capacidad_max, 0) * 100), 2) AS ocupacion_media_pct,
       RANK() OVER (PARTITION BY centro
                    ORDER BY AVG(plazas_ocupadas::NUMERIC / NULLIF(capacidad_max, 0)) DESC) AS ranking_franja_en_centro
FROM clases_ocupacion
GROUP BY centro, franja_horaria
ORDER BY centro ASC, ocupacion_media_pct DESC;
