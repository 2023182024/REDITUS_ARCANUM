[app]
title = REDITUS ARCANUM
package.name = reditusarcanum
package.domain = org.osm04
source.dir = .
source.include_exts = py,png,jpg,jpeg,mp3,wav,ogg,ttf
source.exclude_dirs = .git,.buildozer,.venv,.android-signing,.android-tools,dist,build,windows,runtime,papers,tools,save,prototype/tests,prototype/__pycache__
version = 0.1.4
requirements = python3,pysdl2==0.9.17,pico2d,android
orientation = landscape
fullscreen = 1
p4a.bootstrap = sdl2
p4a.local_recipes = android/recipes
android.archs = arm64-v8a
android.api = 36
android.minapi = 24
android.ndk_api = 24
android.accept_sdk_license = True
android.activity_class_name = org.osm04.reditus.ReditusActivity
android.entrypoint = org.osm04.reditus.ReditusActivity
android.add_src = android/java
android.extra_manifest_application_arguments = android/back_button_manifest.xml
android.release_artifact = apk
presplash.filename = images/start_screen.png

[buildozer]
log_level = 2
warn_on_root = 1
