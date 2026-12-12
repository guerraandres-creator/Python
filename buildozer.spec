[app]

# Nombre visible de la aplicación en Android
title = Calculadora Cientifica HP

# Nombre técnico del paquete (solo minúsculas y sin espacios)
package.name = calculadorahp

# Dominio inverso del paquete
package.domain = org.andresguerra

# Directorio raíz donde está main.py
source.dir = .

# Extensiones de archivos que se incluirán en el APK
source.include_exts = py,png,jpg,kv,atlas,json,ttf,ogg,wav

# Versión de la aplicación
version = 1.0.0

# Dependencias de Python necesarias (ajusta según tu proyecto: ej. kivy o pygame)
requirements = python3,kivy

# Orientación de pantalla (portrait, landscape o all)
orientation = portrait

# Pantalla completa (1 = sí, 0 = mostrar barra de estado)
fullscreen = 0

# Permisos de Android (descomenta si tu app requiere internet o almacenamiento)
# android.permissions = INTERNET

# Versión de API objetivo y mínima (compatibles con Android moderno y Xiaomi HyperOS)
android.api = 34
android.minapi = 24
android.ndk = 25b

# Arquitecturas de procesador (arm64-v8a es estándar en teléfonos Xiaomi actuales)
android.archs = arm64-v8a

# Aceptar automáticamente licencias del Android SDK
android.accept_sdk_license = True

# Copiar librerías en lugar de usar enlaces simbólicos (evita errores en CI/CD)
android.copy_libs = 1

# Usar AndroidX (requerido por herramientas modernas de Gradle/Android)
android.enable_androidx = True

[buildozer]

# Nivel de detalle del log (2 = detallado para depurar errores)
log_level = 2

# Mostrar advertencia si se ejecuta como root
warn_on_root = 1