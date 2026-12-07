# Inventario de partidas (versión sanitizada; original solo local)

Las grabaciones viven en la carpeta `savegame` de tu instalación de AoE2 DE (ruta y SteamID64 son datos personales: van solo en `config.local.toml`, que Git ignora).

## Hallazgos verificados (sobre una instalación real, 2026-12-06)
- 95 archivos `.aoe2record`, 443,1 MB en total, en `savegame\`. Tamaños típicos 2–8 MB; atípicos: una partida de un jugador de 51 MB y un `rec.aoe2record` de 1,1 MB (autoguardado).
- Versión de juego en el nombre: `v101.103.57257.0`; cabecera interna `VER 9.4`, save 68.9.
- La cabecera es un bloque deflate crudo (8 bytes de longitudes + deflate) legible con `zlib` de la biblioteca estándar. Contiene nombres de jugador y tablas de datos.
- Otros archivos del directorio (`mods`, `resources`, `.smx/.sld`, `.aoe2spgame`) no son partidas.

## Cómo identificar tus partidas
El nombre propio y los IDs de perfil se configuran en `config.local.toml` (`my_profile_ids`); ver README. Sin ellos, "tú/rival" y el resultado propio quedan desconocidos.
