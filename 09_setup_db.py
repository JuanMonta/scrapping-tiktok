"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 09_setup_bd.py
DESCRIPCIÓN:
    Script de inicialización de la base de datos MariaDB.
    Crea la base de datos, establece el juego de caracteres utf8mb4 (para emojis),
    construye la tabla de cola temporal ('cola_enlaces') y el esquema relacional
    normalizado con seguimiento de videos activos o caídos/baneados.

    Es IDEMPOTENTE y AUTOREPARABLE: puede ejecutarse varias veces y además
    agrega columnas nuevas a esquemas antiguos sin perder los datos existentes.
=============================================================================
"""

import sys

import pymysql

import config

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def asegurar_columnas_migracion(cursor):
    """Autorepara esquemas viejos agregando columnas nuevas sin perder datos.

    Usa 'ADD COLUMN IF NOT EXISTS' (soportado por MariaDB 10.0.2+).
    Las tablas ya deben existir antes de llamar a esta función.
    """
    alteraciones = [
        ("videos", "descripcion TEXT"),
        ("videos", "duracion_segundos INT DEFAULT 0"),
        ("videos", "musica_cancion VARCHAR(255) DEFAULT 'Desconocido'"),
        ("videos", "musica_artista VARCHAR(255) DEFAULT 'Desconocido'"),
        ("videos", "fecha_publicacion_original VARCHAR(50)"),
        ("videos", "estado VARCHAR(30) NOT NULL DEFAULT 'ACTIVO'"),
        ("videos", "transcripcion_whisper LONGTEXT"),
        ("comentarios", "clasificacion_ia VARCHAR(50) DEFAULT 'Sin clasificar'"),
    ]
    for tabla, definicion in alteraciones:
        cursor.execute(
            f"ALTER TABLE `{tabla}` ADD COLUMN IF NOT EXISTS {definicion};"
        )
    print("✅ Migración de columnas verificada (esquemas viejos autoreparados).")


def inicializar_base_de_datos():
    nombre_bd = config.BD_CONFIG["database"]
    if not nombre_bd:
        print("\n[ERROR] No se definió 'DB_DATABASE' en el archivo .env.")
        print("Añade una línea como: DB_DATABASE=tiktok_analytics")
        return

    print(
        f"🔌 Conectando al servidor {config.MOTOR_BD.upper()} en {config.BD_CONFIG['host']}..."
    )

    conexion = None
    try:
        conexion = pymysql.connect(
            host=config.BD_CONFIG["host"],
            port=config.BD_CONFIG["port"],
            user=config.BD_CONFIG["user"],
            password=config.BD_CONFIG["password"],
            charset=config.BD_CONFIG["charset"],
        )
        cursor = conexion.cursor()

        cursor.execute(
            f"CREATE DATABASE IF NOT EXISTS `{nombre_bd}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
        )
        print(f"✅ Base de datos `{nombre_bd}` verificada/creada exitosamente.")

        cursor.execute(f"USE `{nombre_bd}`;")

        # ---------------------------------------------------------------------
        # TABLA DE COLA: ENLACES PENDIENTES (Sustituye a enlaces_videos.txt)
        # ---------------------------------------------------------------------
        print("🛠️ Creando tabla temporal de trabajo `cola_enlaces`...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS `cola_enlaces` (
                `url` VARCHAR(255) NOT NULL,
                `fecha_agregado` DATETIME NOT NULL,
                PRIMARY KEY (`url`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        """)

        # ---------------------------------------------------------------------
        # TABLA 1: VIDEOS (Con columna de ESTADO para detectar baneos/caídas)
        # ---------------------------------------------------------------------
        print("🛠️ Creando tabla principal `videos`...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS `videos` (
                `id_video` VARCHAR(50) NOT NULL,
                `url_origen` VARCHAR(255) NOT NULL,
                `titulo` TEXT NOT NULL,
                `descripcion` TEXT,
                `duracion_segundos` INT DEFAULT 0,
                `musica_cancion` VARCHAR(255) DEFAULT 'Desconocido',
                `musica_artista` VARCHAR(255) DEFAULT 'Desconocido',
                `fecha_publicacion_original` VARCHAR(50),
                `fecha_primer_scraping` DATETIME NOT NULL,
                `estado` VARCHAR(30) NOT NULL DEFAULT 'ACTIVO',
                `transcripcion_whisper` LONGTEXT,
                PRIMARY KEY (`id_video`),
                KEY `idx_estado` (`estado`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        """)

        # ---------------------------------------------------------------------
        # TABLA 2: HISTORIAL DE MÉTRICAS
        # ---------------------------------------------------------------------
        print("🛠️ Creando tabla `historial_metricas`...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS `historial_metricas` (
                `id_metrica` BIGINT AUTO_INCREMENT NOT NULL,
                `id_video` VARCHAR(50) NOT NULL,
                `fecha_revision` DATE NOT NULL,
                `dias_de_antiguedad` INT NOT NULL DEFAULT 0,
                `vistas` BIGINT DEFAULT 0,
                `likes` BIGINT DEFAULT 0,
                `comentarios` BIGINT DEFAULT 0,
                `compartidos` BIGINT DEFAULT 0,
                PRIMARY KEY (`id_metrica`),
                KEY `idx_video_fecha` (`id_video`, `fecha_revision`),
                CONSTRAINT `fk_metricas_video` FOREIGN KEY (`id_video`) 
                    REFERENCES `videos` (`id_video`) ON DELETE CASCADE ON UPDATE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        """)

        # ---------------------------------------------------------------------
        # TABLA 3: COMENTARIOS
        # ---------------------------------------------------------------------
        print("🛠️ Creando tabla `comentarios`...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS `comentarios` (
                `id_comentario` VARCHAR(50) NOT NULL,
                `id_video` VARCHAR(50) NOT NULL,
                `texto` TEXT NOT NULL,
                `likes` INT DEFAULT 0,
                `fecha_publicacion` VARCHAR(50),
                `clasificacion_ia` VARCHAR(50) DEFAULT 'Sin clasificar',
                PRIMARY KEY (`id_comentario`),
                KEY `idx_video_likes` (`id_video`, `likes`),
                CONSTRAINT `fk_comentarios_video` FOREIGN KEY (`id_video`) 
                    REFERENCES `videos` (`id_video`) ON DELETE CASCADE ON UPDATE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        """)
        print(
            "\n🎉 ¡Esquema MariaDB actualizado! Listo para procesar con cola de enlaces y detección de caídas."
        )

        # ---------------------------------------------------------------------
        # TABLA 4: EMBEDDINGS: Cerebro Semántico
        # ---------------------------------------------------------------------
        print("🛠️ Creando tabla normalizada de vectores `embeddings_videos`...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS `embeddings_videos` (
                `id_embedding` BIGINT AUTO_INCREMENT NOT NULL,
                `id_video` VARCHAR(50) NOT NULL,
                `num_parrafo` INT NOT NULL,
                `texto_fragmento` TEXT NOT NULL,
                `vector_json` LONGTEXT NOT NULL,
                PRIMARY KEY (`id_embedding`),
                KEY `idx_video_parrafo` (`id_video`, `num_parrafo`),
                CONSTRAINT `fk_embeddings_video` FOREIGN KEY (`id_video`) 
                    REFERENCES `videos` (`id_video`) ON DELETE CASCADE ON UPDATE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        """)
        print(
            "🎉 ¡Tabla `embeddings_videos` creada exitosamente! Lista para recibir inteligencia."
        )

        # Autoreparación de esquemas antiguos (después de garantizar que las tablas existen)
        asegurar_columnas_migracion(cursor)

        # Verificación final: listamos las tablas reales
        cursor.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = %s ORDER BY table_name;",
            (nombre_bd,),
        )
        tablas = [fila[0] for fila in cursor.fetchall()]
        print("\n📋 Tablas verificadas en la base de datos:")
        for t in tablas:
            print(f"   - {t}")

    except pymysql.MySQLError as e:
        print(f"\n❌ Error de MariaDB: {e}")
    finally:
        if conexion is not None and conexion.open:
            if "cursor" in locals():
                cursor.close()
            conexion.close()
            print("🔌 Conexión cerrada.")


if __name__ == "__main__":
    try:
        inicializar_base_de_datos()
    except KeyboardInterrupt:
        print("\n⏹️ Ejecución interrumpida por el usuario (Ctrl+C).")
        print("Los cambios ya aplicados quedaron registrados (DDL se auto-confirma).")
        raise SystemExit(130) from None
