import math
import threading
import time
import urllib.parse
import webbrowser
import requests
from datetime import datetime, timedelta
from groq import Groq

from kivy.app import App
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.graphics import Color, Ellipse
from kivy.clock import Clock
from kivy.utils import platform
from kivy.core.window import Window

Window.clearcolor = (0, 0, 0, 1)

if platform == 'android':
    from jnius import autoclass, PythonJavaClass, java_method
    from android.permissions import request_permissions, Permission
    from android.runnable import run_on_ui_thread

    PythonActivity = autoclass('org.kivy.android.PythonActivity')
    Intent = autoclass('android.content.Intent')
    Uri = autoclass('android.net.Uri')
    Context = autoclass('android.content.Context')
    SettingsSecure = autoclass('android.provider.Settings$Secure')
    TextToSpeech = autoclass('android.speech.tts.TextToSpeech')
    SpeechRecognizer = autoclass('android.speech.SpeechRecognizer')
    RecognizerIntent = autoclass('android.speech.RecognizerIntent')
    Locale = autoclass('java.util.Locale')

GROQ_API_KEY = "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"
FIREBASE_DB_URL = "https://firebaseio.com"
PAYMENT_LINK_199 = "https://rzp.io"

client = Groq(api_key=GROQ_API_KEY)
chat_history = [
    {"role": "system", "content": "तुम एक स्मार्ट हिंदी AI असिस्टेंट हो। छोटे, सटीक और दोस्तों जैसे जवाब दो।"}
]
last_interrupted_response = ""

class SubscriptionManager:
    @staticmethod
    def get_device_id():
        if platform == 'android':
            context = PythonActivity.mActivity.getContentResolver()
            return SettingsSecure.getString(context, SettingsSecure.ANDROID_ID)
        return "local_test_device_01"

    @staticmethod
    def check_access():
        device_id = SubscriptionManager.get_device_id()
        url = f"{FIREBASE_DB_URL}/users/{device_id}.json"
        try:
            res = requests.get(url, timeout=6).json()
            now = datetime.now()
            if res is None:
                expiry_date = (now + timedelta(days=5)).strftime("%Y-%m-%d %H:%M:%S")
                data = {"install_date": now.strftime("%Y-%m-%d %H:%M:%S"), "expiry_date": expiry_date}
                requests.put(url, json=data, timeout=6)
                return True, "5 Days Free Trial"
            expiry = datetime.strptime(res["expiry_date"], "%Y-%m-%d %H:%M:%S")
            if now < expiry:
                days_left = (expiry - now).days + 1
                return True, f"{days_left} दिन बाकी"
            return False, "आपका 5 दिन का फ्री ट्रायल खत्म हो गया है!"
        except Exception:
            return False, "कृपया अपना इंटरनेट कनेक्शन चालू करें।"

class ParticleOrbWidget(Widget):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.angle = 0
        self.is_speaking = False
        self.num_points = 380
        Clock.schedule_interval(self.update_animation, 1.0 / 30.0)

    def update_animation(self, dt):
        self.canvas.clear()
        self.angle += 0.04 if not self.is_speaking else 0.16
        cx, cy = self.center_x, self.center_y
        base_radius = min(self.width, self.height) * 0.32
        with self.canvas:
            for i in range(self.num_points):
                phi = math.acos(1 - 2 * (i + 0.5) / self.num_points)
                theta = math.pi * (1 + 5**0.5) * i
                wave = math.sin(phi * 5 + self.angle) * (28 if self.is_speaking else 10)
                r = base_radius + wave
                x = r * math.sin(phi) * math.cos(theta + self.angle)
                y = r * math.sin(phi) * math.sin(theta + self.angle)
                z = r * math.cos(phi)
                scale = (z + base_radius * 1.5) / (base_radius * 2.5)
                alpha = max(0.15, min(1.0, scale))
                dot_size = max(2, 4.2 * scale)
                Color(1, 1, 1, alpha)
                Ellipse(pos=(cx + x - dot_size/2, cy + y - dot_size/2), size=(dot_size, dot_size))
if platform == 'android':
    class SpeechListener(PythonJavaClass):
        __javainterfaces__ = ['android/speech/RecognitionListener']
        __javacontext__ = 'app'

        def __init__(self, callback):
            super().__init__()
            self.callback = callback

        @java_method('(Landroid/os/Bundle;)V')
        def onResults(self, results):
            matches = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
            if matches and matches.size() > 0:
                self.callback(matches.get(0))

        @java_method('(I)V')
        def onError(self, error):
            Clock.schedule_once(lambda dt: App.get_running_app().start_listening(), 0.5)

        @java_method('(Landroid/os/Bundle;)V')
        def onBeginningOfSpeech(self):
            App.get_running_app().stop_speaking()

        @java_method('(Landroid/os/Bundle;)V')
        def onReadyForSpeech(self, params): pass
        @java_method('([B)V')
        def onBufferReceived(self, buffer): pass
        @java_method('()V')
        def onEndOfSpeech(self): pass
        @java_method('(F)V')
        def onRmsChanged(self, rmsdB): pass
        @java_method('(Landroid/os/Bundle;)V')
        def onPartialResults(self, partialResults): pass
        @java_method('(ILandroid/os/Bundle;)V')
        def onEvent(self, eventType, params): pass

class JarvisApp(App):
    def build(self):
        self.root_layout = FloatLayout()
        self.tts = None
        self.recognizer = None
        if platform == 'android':
            request_permissions([
                Permission.RECORD_AUDIO, Permission.CAMERA,
                Permission.CALL_PHONE, Permission.ANSWER_PHONE_CALLS,
                Permission.MODIFY_AUDIO_SETTINGS, Permission.READ_PHONE_STATE
            ])
        is_allowed, msg = SubscriptionManager.check_access()
        if is_allowed:
            self.launch_ai_ui(msg)
        else:
            self.show_payment_screen(msg)
        return self.root_layout

    def launch_ai_ui(self, status_msg):
        self.root_layout.clear_widgets()
        self.orb = ParticleOrbWidget()
        self.root_layout.add_widget(self.orb)
        status_lbl = Label(
            text=f"Plan: {status_msg} | ID: {SubscriptionManager.get_device_id()[:6]}",
            font_size='11sp', color=(0.5, 0.5, 0.5, 0.7),
            pos_hint={'center_x': 0.5, 'top': 0.98}, size_hint=(1, 0.05)
        )
        self.root_layout.add_widget(status_lbl)
        if platform == 'android':
            Clock.schedule_once(self.setup_android_audio, 1.5)

    def show_payment_screen(self, msg):
        self.root_layout.clear_widgets()
        box = BoxLayout(orientation='vertical', padding=25, spacing=18, size_hint=(0.88, 0.55), pos_hint={'center_x': 0.5, 'center_y': 0.5})
        dev_id = SubscriptionManager.get_device_id()
        title = Label(text="फ्री ट्रायल समाप्त!", font_size='24sp', bold=True, color=(1, 0.3, 0.3, 1))
        desc = Label(text=f"{msg}\n\nआगे इस्तेमाल करने के लिए ₹199 का मासिक रिचार्ज करें।\nDevice ID: {dev_id}", halign='center', font_size='15sp')
        pay_btn = Button(text="Pay ₹199 Now (UPI / Card)", size_hint=(1, 0.3), background_color=(0.1, 0.75, 0.3, 1), font_size='18sp', bold=True)
        pay_btn.bind(on_press=lambda x: webbrowser.open(PAYMENT_LINK_199))
        refresh_btn = Button(text="पेमेंट हो गया है? रिफ्रेश करें", size_hint=(1, 0.25), background_color=(0.2, 0.5, 0.85, 1))
        refresh_btn.bind(on_press=self.recheck_subscription)
        box.add_widget(title)
        box.add_widget(desc)
        box.add_widget(pay_btn)
        box.add_widget(refresh_btn)
        self.root_layout.add_widget(box)

    def recheck_subscription(self, instance):
        is_allowed, msg = SubscriptionManager.check_access()
        if is_allowed:
            self.launch_ai_ui(msg)
        else:
            self.show_payment_screen("पेमेंट अभी अपडेट नहीं हुआ है। थोड़ी देर बाद रिफ्रेश करें।")

    @run_on_ui_thread
    def setup_android_audio(self, dt):
        activity = PythonActivity.mActivity
        self.tts = TextToSpeech(activity, None)
        self.tts.setLanguage(Locale("hi", "IN"))
        self.recognizer = SpeechRecognizer.createSpeechRecognizer(activity)
        self.listener = SpeechListener(self.on_speech_recognized)
        self.recognizer.setRecognitionListener(self.listener)
        self.start_listening()

    @run_on_ui_thread
    def start_listening(self):
        if platform == 'android' and self.recognizer:
            intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "hi-IN")
            self.recognizer.startListening(intent)

    def on_speech_recognized(self, user_text):
        threading.Thread(target=self.process_command, args=(user_text,), daemon=True).start()
        Clock.schedule_once(lambda dt: self.start_listening(), 0.5)

    def speak(self, text):
        global last_interrupted_response
        last_interrupted_response = text
        self.orb.is_speaking = True
        if platform == 'android' and self.tts:
            self.tts.speak(text, TextToSpeech.QUEUE_FLUSH, None, "ai_speech")
        time.sleep(max(1.5, len(text) * 0.07))
        self.orb.is_speaking = False

    def stop_speaking(self):
        self.orb.is_speaking = False
        if platform == 'android' and self.tts:
            self.tts.stop()

    def toggle_torch(self, state):
        if platform == 'android':
            try:
                cm = PythonActivity.mActivity.getSystemService(Context.CAMERA_SERVICE)
                cam_id = cm.getCameraIdList()[0]
                cm.setTorchMode(cam_id, state)
            except Exception:
                pass

    def process_command(self, command):
        cmd = command.lower()
        if any(w in cmd for w in ["टॉर्च", "torch", "फ्लैश", "light"]):
            if any(w in cmd for w in ["बंद", "ऑफ", "off", "close"]):
                self.toggle_torch(False)
                self.speak("टॉर्च बंद कर दी है")
            else:
                self.toggle_torch(True)
                self.speak("टॉर्च चालू कर दी है")
            return

        elif "youtube" in cmd or "यूट्यूब" in cmd:
            query = cmd
            for word in ["youtube", "यूट्यूब", "खोल के", "खोलो", "चला दो", "चलाओ", "गाना", "वीडियो", "song", "video"]:
                query = query.replace(word, "")
            query = query.strip()
            self.speak(f"यूट्यूब पर {query} चला रहा हूँ")
            if platform == 'android':
                intent = Intent("android.media.action.MEDIA_PLAY_FROM_SEARCH")
                intent.putExtra("query", query)
                intent.setPackage("com.google.android.youtube")
                PythonActivity.mActivity.startActivity(intent)
            return


        elif any(w in cmd for w in ["कॉल उठाओ", "call uthao", "answer"]):
            self.speak("कॉल उठा रहा हूँ")
            if platform == 'android':
                tm = PythonActivity.mActivity.getSystemService(Context.TELECOM_SERVICE)
                tm.acceptRingingCall()
            return

        elif "स्पीकर" in cmd or "speaker" in cmd:
            self.speak("स्पीकर ऑन कर दिया है")
            if platform == 'android':
                am = PythonActivity.mActivity.getSystemService(Context.AUDIO_SERVICE)
                am.setMode(am.MODE_IN_CALL)
                am.setSpeakerphoneOn(True)
            return

        elif "खोलो" in cmd or "open" in cmd:
            app_name = cmd.replace("खोलो", "").replace("open", "").strip()
            self.speak(f"{app_name} खोल रहा हूँ")
            if platform == 'android':
                pm = PythonActivity.mActivity.getPackageManager()
                for pkg in pm.getInstalledApplications(0):
                    if app_name in pm.getApplicationLabel(pkg).toString().lower():
                        launch_intent = pm.getLaunchIntentForPackage(pkg.packageName)
                        if launch_intent:
                            PythonActivity.mActivity.startActivity(launch_intent)
                            break
            return

        if any(w in cmd for w in ["तुम बोलो", "आगे बोलो", "continue", "जारी रखो"]):
            if last_interrupted_response:
                self.speak(f"हाँ, तो मैं कह रहा था कि {last_interrupted_response}")
                return

        chat_history.append({"role": "user", "content": command})
        try:
            completion = client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=chat_history,
                max_tokens=250
            )
            reply = completion.choices[0].message.content
            chat_history.append({"role": "assistant", "content": reply})
            self.speak(reply)
        except Exception:
            self.speak("इंटरनेट कनेक्शन चेक करें।")

if __name__ == '__main__':
    JarvisApp().run()
