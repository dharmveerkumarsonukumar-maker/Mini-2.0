[app]
title = Jarvis AI
package.name = jarvisai
package.domain = org.jarvis
source.dir = .
source.include_exts = py,png,jpg,kv,atlas
version = 0.1
requirements = python3,kivy,groq,pyjnius,requests,certifi,urllib3,idna,charset-normalizer,pydantic,typing-extensions,anyio,sniffio,httpx,httpcore,h11,distro
orientation = portrait
android.permissions = INTERNET, RECORD_AUDIO, CAMERA, CALL_PHONE, ANSWER_PHONE_CALLS, MODIFY_AUDIO_SETTINGS, READ_PHONE_STATE
android.api = 33
android.minapi = 21
android.archs = arm64-v8a

[buildozer]
log_level = 2
warn_on_root = 1
