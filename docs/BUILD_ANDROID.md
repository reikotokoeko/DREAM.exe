# Сборка APK
1. Godot 4.5.1 + Export Templates той же версии.
2. JDK 17+, Android SDK (build-tools с apksigner, platform-tools); указать пути в Editor Settings → Export → Android.
3. Ключ подписи:
   `keytool -genkeypair -keystore dream.keystore -alias androiddebugkey -storepass android -keypass android -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=DREAM.exe"`
4. Переменные GODOT_ANDROID_KEYSTORE_RELEASE_PATH / _USER / _PASSWORD.
5. `godot --headless --path . --export-release "Android" build/DREAM_exe.apk`

Чтобы новые версии ставились поверх старой и сохраняли прогресс, используйте тот же keystore.
