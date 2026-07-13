CREATE TABLE usuarios (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    username_telegram VARCHAR(100),
    telegram_id BIGINT UNIQUE,
    codigo CHAR(4) NOT NULL UNIQUE,
    rol ENUM('admin','empleado') NOT NULL,
    activo BOOLEAN DEFAULT TRUE,
    intentos_fallidos INT DEFAULT 0,
    creado_en DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE cuentas (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nombre_titular VARCHAR(150) NOT NULL,
    correo VARCHAR(150) NOT NULL UNIQUE,
    contrasena_cifrada VARBINARY(255) NOT NULL,
    foto_id_path VARCHAR(255) NOT NULL,
    foto_persona_path VARCHAR(255) NOT NULL,
    estado ENUM(
        'DISPONIBLE',
        'ESPERANDO_VALIDACION',
        'VERIFICADA',
        'ESPERANDO_DATOS_PAGO',
        'ACTIVA',
        'RECHAZADA'
    ) DEFAULT 'DISPONIBLE',
    creado_por INT NOT NULL,
    fecha_creacion DATETIME DEFAULT CURRENT_TIMESTAMP,
    fecha_actualizacion DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    notas TEXT,
    FOREIGN KEY (creado_por) REFERENCES usuarios(id)
);

CREATE TABLE historial_estados (
    id INT AUTO_INCREMENT PRIMARY KEY,
    cuenta_id INT NOT NULL,
    estado_anterior VARCHAR(30),
    estado_nuevo VARCHAR(30) NOT NULL,
    usuario_id INT NOT NULL,
    motivo VARCHAR(255),
    fecha DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (cuenta_id) REFERENCES cuentas(id),
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
);
