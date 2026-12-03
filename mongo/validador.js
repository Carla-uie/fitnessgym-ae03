db.runCommand({
  collMod: "sesiones_pulsera",
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["id_socio", "rango_edad", "tipo_tarifa", "fecha_sesion", "ppm_media", "minutos_zona_aerobica_140"],
      properties: {
        id_socio: { bsonType: "string" },
        rango_edad: { enum: ["<25", "25-34", "35-44", "45-54", "55+"] },
        tipo_tarifa: { enum: ["BASICA", "ENTRENADOR_PERSONAL"] },
        fecha_sesion: { bsonType: "string" },
        ppm_media: { bsonType: ["double", "int", "long"], minimum: 35, maximum: 230 },
        minutos_zona_aerobica_140: { bsonType: ["double", "int", "long"], minimum: 0 }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
});
