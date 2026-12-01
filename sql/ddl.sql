CREATE TABLE centro (
    id_centro      SERIAL PRIMARY KEY,
    nombre         VARCHAR(100) NOT NULL UNIQUE,
    ciudad         VARCHAR(60)  NOT NULL,
    aforo_maximo   INTEGER      NOT NULL CHECK (aforo_maximo > 0)
);
CREATE TABLE tarifa (
    id_tarifa      SERIAL PRIMARY KEY,
    nombre         VARCHAR(50)    NOT NULL UNIQUE,
    precio_mensual NUMERIC(8, 2)  NOT NULL CHECK (precio_mensual >= 0)
);
CREATE TABLE socio (
    id_socio         VARCHAR(20) PRIMARY KEY,
    nombre_completo  VARCHAR(120) NOT NULL,
    email            VARCHAR(120) NOT NULL UNIQUE,
    fecha_nacimiento DATE         NOT NULL,
    id_tarifa        INTEGER      NOT NULL REFERENCES tarifa(id_tarifa),
    estado_activo    BOOLEAN      NOT NULL DEFAULT TRUE,
    fecha_alta       DATE         NOT NULL DEFAULT CURRENT_DATE
);
CREATE TABLE pago_cuota (
    id_pago      SERIAL PRIMARY KEY,
    id_socio     VARCHAR(20)   NOT NULL REFERENCES socio(id_socio),
    fecha_pago   DATE          NOT NULL,
    importe      NUMERIC(8, 2) NOT NULL CHECK (importe >= 0),
    metodo_pago  VARCHAR(30)   NOT NULL CHECK (metodo_pago IN ('TARJETA', 'SEPA', 'EFECTIVO')),
    estado_pago  VARCHAR(20)   NOT NULL CHECK (estado_pago IN ('PAGADO', 'PENDIENTE', 'DEVUELTO'))
);
CREATE TABLE clase_dirigida (
    id_clase       SERIAL PRIMARY KEY,
    id_centro      INTEGER     NOT NULL REFERENCES centro(id_centro),
    actividad      VARCHAR(60) NOT NULL,
    fecha_sesion   DATE        NOT NULL,
    hora_inicio    TIME        NOT NULL,
    duracion_min   INTEGER     NOT NULL CHECK (duracion_min BETWEEN 15 AND 180),
    capacidad_max  INTEGER     NOT NULL CHECK (capacidad_max > 0)
);
CREATE TABLE reserva (
    id_reserva      SERIAL PRIMARY KEY,
    id_socio        VARCHAR(20) NOT NULL REFERENCES socio(id_socio),
    id_clase        INTEGER     NOT NULL REFERENCES clase_dirigida(id_clase),
    fecha_reserva   TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    estado_reserva  VARCHAR(20) NOT NULL CHECK (estado_reserva IN ('CONFIRMADA', 'CANCELADA', 'ASISTIDA')),
    estado_pago     VARCHAR(20) NOT NULL CHECK (estado_pago IN ('PAGADO', 'PENDIENTE', 'REEMBOLSADO')),
    CONSTRAINT uq_socio_clase UNIQUE (id_socio, id_clase)
);


