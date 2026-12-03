# FitnessGym - Proyecto final AE03 (Grupo 02)

Red de 5 gimnasios inteligentes en Galicia (Vigo, A Coruña, Santiago, Pontevedra y Ourense) con reservas de clases, pulseras de actividad y tornos de acceso.
El prototipo construye un lago de datos (bronze, silver y gold) con DuckDB y responde a cinco preguntas de negocio.

## Requisitos

- Python 3.10 o superior (probado con 3.12)
- Paquete `duckdb`: `pip install -r requirements.txt`

## Ejecutar desde un lago vacío

```
git clone https://github.com/Carla-uie/fitnessgym-ae03.git
cd fitnessgym-ae03
pip install -r requirements.txt
python run_pipeline.py
```

Si no existen los datos, el propio script ejecuta `generar_datos.py`, que genera datos sintéticos con la semilla 42. Los datos y el lago no se suben al repositorio.

## Contenido

- `generar_datos.py`: generador de datos sintéticos (semilla 42)
- `run_pipeline.py`: lago bronze, silver y gold, y respuestas a P1-P5
- `sql/`: DDL de PostgreSQL (Neon) y consultas P1 y P2
- `mongo/`: validador, pipelines P3 y P4 e índice (MongoDB Atlas)
