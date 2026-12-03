db.sesiones_pulsera.aggregate([
  { $match: { minutos_zona_aerobica_140: { $gte: 0 }, rango_edad: { $type: "string" } } },
  { $group: {
      _id: "$rango_edad",
      media_minutos_aerobicos: { $avg: "$minutos_zona_aerobica_140" },
      ppm_media_grupo: { $avg: "$ppm_media" },
      num_sesiones: { $sum: 1 } } },
  { $sort: { _id: 1 } }
])

db.sesiones_pulsera.aggregate([
  { $match: { tipo_tarifa: { $in: ["ENTRENADOR_PERSONAL", "BASICA"] } } },
  { $group: {
      _id: "$tipo_tarifa",
      num_sesiones: { $sum: 1 },
      ppm_media_prom: { $avg: "$ppm_media" },
      ppm_cuartiles: { $percentile: { input: "$ppm_media", p: [0.25, 0.5, 0.75], method: "approximate" } },
      min_aerobico_prom: { $avg: "$minutos_zona_aerobica_140" },
      min_aerobico_cuartiles: { $percentile: { input: "$minutos_zona_aerobica_140", p: [0.25, 0.5, 0.75], method: "approximate" } } } },
  { $sort: { _id: 1 } }
])
