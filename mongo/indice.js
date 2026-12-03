db.sesiones_pulsera.createIndex({ tipo_tarifa: 1, fecha_sesion: -1 })

db.sesiones_pulsera.find({
  tipo_tarifa: "ENTRENADOR_PERSONAL",
  fecha_sesion: { $gte: "2026-11-20T00:00:00Z" }
}).explain("executionStats")
