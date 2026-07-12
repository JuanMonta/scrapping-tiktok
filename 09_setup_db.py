"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 09_setup_bd.py
DESCRIPCIÓN:
    Script de inicialización de la base de datos MariaDB.
    Crea la base de datos, establece el juego de caracteres utf8mb4 (para emojis)
    y construye el esquema relacional normalizado para el BI Conversacional.
=============================================================================
"""

import pymysql
import config


def inicializar_base_de_datos():
    print(
        f"🔌 Conectando al servidor {config.MOTOR_BD.upper()} en {config.BD_CONFIG['host']}..."
    )

    # 1. Conexión inicial sin seleccionar base de datos para poder crearla si no existe
    try:
        conexion = pymysql.connect(
            host=config.BD_CONFIG["host"],
            port=config.BD_CONFIG["port"],
            user=config.BD_CONFIG["user"],
            password=config.BD_CONFIG["password"],
            charset=config.BD_CONFIG["charset"],
        )
        cursor = conexion.cursor()

        # Crear Base de Datos con soporte completo Unicode (emojis y lenguajes asiáticos)
        nombre_bd = config.BD_CONFIG["database"]
        cursor.execute(
            f"CREATE DATABASE IF NOT EXISTS `{nombre_bd}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
        )
        print(f"✅ Base de datos `{nombre_bd}` verificada/creada exitosamente.")

        # Seleccionar la base de datos
        cursor.execute(f"USE `{nombre_bd}`;")

        # ---------------------------------------------------------------------
        # TABLA 1: VIDEOS (Información estática y contenido transcribible)
        # ---------------------------------------------------------------------
        print("🛠️ Creando tabla `videos`...")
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
                `transcripcion_whisper` LONGTEXT,
                PRIMARY KEY (`id_video`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        """)

        # ---------------------------------------------------------------------
        # TABLA 2: HISTORIAL DE MÉTRICAS (Seguimiento longitudinal)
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
        # TABLA 3: COMENTARIOS (Solo texto, likes, fecha e IA - Sin usuarios)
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
            "\n🎉 ¡Esquema relacional MariaDB implementado con éxito! Listo para ingesta masiva."
        )

    except pymysql.MySQLError as e:
        print(f"\n❌ Error de MariaDB: {e}")
    finally:
        if "conexion" in locals() and conexion.open:
            cursor.close()
            conexion.close()
            print("🔌 Conexión cerrada.")


if __name__ == "__main__":
    inicializar_base_de_datos()
