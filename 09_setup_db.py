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


def _columna_existe(cursor, tabla, columna):
    cursor.execute(
        """
        SELECT COUNT(*) FROM information_schema.columns
        WHERE table_schema = DATABASE()
          AND table_name = %s
          AND column_name = %s;
        """,
        (tabla, columna),
    )
    return cursor.fetchone()[0] > 0


def asegurar_columnas_migracion(cursor):
    """Autorepara esquemas viejos agregando columnas nuevas sin perder datos.

    Usa 'ADD COLUMN IF NOT EXISTS' (soportado por MariaDB 10.0.2+).
    Las tablas ya deben existir antes de llamar a esta función.

    Incluye la migración de 'tag_origen' -> 'fuente_origen': agrega la nueva
    columna, copia los datos existentes con el prefijo 'tag:' y elimina la
    columna vieja (el concepto se amplió de 'tag' a 'fuente de descubrimiento').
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
        # === Enriquecimiento para creación de contenido (P1/P2) ===
        ("videos", "fuente_origen VARCHAR(100) DEFAULT 'desconocido'"),
        ("videos", "fecha_publicacion_dt DATETIME NULL"),
        ("videos", "tema_clasificado_ia VARCHAR(100) DEFAULT 'Sin clasificar'"),
        ("historial_metricas", "guardados BIGINT DEFAULT 0"),
        ("cola_enlaces", "fuente_origen VARCHAR(100) DEFAULT 'desconocido'"),
    ]
    for tabla, definicion in alteraciones:
        cursor.execute(
            f"ALTER TABLE `{tabla}` ADD COLUMN IF NOT EXISTS {definicion};"
        )

    # Backfill desde esquema antiguo: tag_origen -> fuente_origen ('tag:<valor>')
    for tabla in ("videos", "cola_enlaces"):
        if _columna_existe(cursor, tabla, "tag_origen"):
            cursor.execute(
                f"""
                UPDATE `{tabla}`
                SET `fuente_origen` = CONCAT('tag:', `tag_origen`)
                WHERE `tag_origen` <> 'desconocido'
                  AND `fuente_origen` = 'desconocido';
                """
            )
            cursor.execute(f"ALTER TABLE `{tabla}` DROP COLUMN `tag_origen`;")

    # Índice para filtrar por fuente de descubrimiento (se agrega solo si falta)
    cursor.execute(
        """
        SELECT COUNT(*) FROM information_schema.statistics
        WHERE table_schema = DATABASE()
          AND table_name = 'videos'
          AND index_name = 'idx_fuente_origen';
        """
    )
    if cursor.fetchone()[0] == 0:
        cursor.execute(
            "ALTER TABLE `videos` ADD INDEX `idx_fuente_origen` (`fuente_origen`);"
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
                `fuente_origen` VARCHAR(100) DEFAULT 'desconocido',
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
                `fuente_origen` VARCHAR(100) DEFAULT 'desconocido',
                `fecha_publicacion_dt` DATETIME NULL,
                `tema_clasificado_ia` VARCHAR(100) DEFAULT 'Sin clasificar',
                `estado` VARCHAR(30) NOT NULL DEFAULT 'ACTIVO',
                `transcripcion_whisper` LONGTEXT,
                PRIMARY KEY (`id_video`),
                KEY `idx_estado` (`estado`),
                KEY `idx_fuente_origen` (`fuente_origen`)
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
                `guardados` BIGINT DEFAULT 0,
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

        # ---------------------------------------------------------------------
        # VISTA ANALÍTICA: Desempeño de videos con métricas derivadas
        # ---------------------------------------------------------------------
        print("🛠️ Creando vista analítica `v_video_desempeno`...")
        cursor.execute("""
            CREATE OR REPLACE VIEW `v_video_desempeno` AS
            SELECT
                v.id_video,
                v.url_origen,
                v.titulo,
                v.fuente_origen,
                v.estado,
                v.fecha_publicacion_original,
                v.fecha_publicacion_dt,
                v.fecha_primer_scraping,
                v.duracion_segundos,
                v.musica_cancion,
                v.musica_artista,
                v.tema_clasificado_ia,
                v.transcripcion_whisper,
                h_ult.fecha_revision AS ultima_revision,
                h_ult.dias_de_antiguedad AS dias_desde_scraping,
                h_ult.vistas,
                h_ult.likes,
                h_ult.comentarios,
                h_ult.compartidos,
                COALESCE(h_ult.guardados, 0) AS guardados,
                h_prim.vistas AS vistas_iniciales,
                (h_ult.vistas - h_prim.vistas) AS delta_vistas,
                DATEDIFF(h_ult.fecha_revision, h_prim.fecha_revision) AS dias_entre_revisiones,
                ROUND(
                    (h_ult.vistas - h_prim.vistas)
                    / NULLIF(DATEDIFF(h_ult.fecha_revision, h_prim.fecha_revision), 0),
                    2
                ) AS velocidad_vistas_por_dia,
                ROUND(
                    (h_ult.likes + h_ult.comentarios + h_ult.compartidos + COALESCE(h_ult.guardados, 0))
                    / NULLIF(h_ult.vistas, 0),
                    4
                ) AS tasa_interaccion,
                ROUND(
                    COALESCE(h_ult.guardados, 0) / NULLIF(h_ult.vistas, 0),
                    4
                ) AS ratio_guardados_vistas,
                TIMESTAMPDIFF(
                    HOUR,
                    COALESCE(v.fecha_publicacion_dt, v.fecha_primer_scraping),
                    v.fecha_primer_scraping
                ) AS horas_desde_publicacion_al_scrapear,
                DATEDIFF(
                    CURDATE(),
                    COALESCE(v.fecha_publicacion_dt, v.fecha_primer_scraping)
                ) AS dias_desde_publicacion
            FROM videos v
            LEFT JOIN historial_metricas h_ult
                ON h_ult.id_video = v.id_video
                AND h_ult.id_metrica = (
                    SELECT h2.id_metrica FROM historial_metricas h2
                    WHERE h2.id_video = v.id_video
                    ORDER BY h2.fecha_revision DESC, h2.id_metrica DESC
                    LIMIT 1
                )
            LEFT JOIN historial_metricas h_prim
                ON h_prim.id_video = v.id_video
                AND h_prim.id_metrica = (
                    SELECT h2.id_metrica FROM historial_metricas h2
                    WHERE h2.id_video = v.id_video
                    ORDER BY h2.fecha_revision ASC, h2.id_metrica ASC
                    LIMIT 1
                );
        """)
        print(
            "✅ Vista `v_video_desempeno` creada/actualizada (métricas derivadas en tiempo real)."
        )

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
