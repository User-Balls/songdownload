import os
import threading
import requests
import yt_dlp
from mutagen.easyid3 import EasyID3
from mutagen.id3 import ID3, APIC
import vlc  # pip install python-vlc

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.clock import Clock


# --------------------
# Original download logic
# --------------------

def sanitize_filename(name):
    return "".join(c if c.isalnum() or c in " ._-()" else "_" for c in name)


def embed_metadata(file_path, metadata):
    try:
        audio = EasyID3(file_path)
    except Exception:
        audio = EasyID3(file_path)

    audio["title"] = metadata.get("title", "Unknown Title")
    audio["artist"] = metadata.get("uploader", "Unknown Artist")
    audio["album"] = metadata.get("album", "SoundCloud")
    if "genre" in metadata:
        audio["genre"] = metadata["genre"]
    audio.save()

    if "thumbnail" in metadata:
        try:
            img_data = requests.get(metadata["thumbnail"]).content
            audio = ID3(file_path)
            audio.add(
                APIC(
                    encoding=3,
                    mime="image/jpeg",
                    type=3,
                    desc="Cover",
                    data=img_data,
                )
            )
            audio.save()
        except Exception as e:
            print("⚠️ Could not embed thumbnail:", e)


def download_audio_high_quality(url):
    print(f"🎵 Fetching info from: {url}")

    ydl_opts = {
        'quiet': True,
        'extract_flat': False,
        'dump_single_json': True,
        'force_generic_extractor': False,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)

    entries = info.get('entries', [info])  # Playlist or single video

    print(f"🔎 Found {len(entries)} item(s). Starting download...\n")

    last_file = None
    for entry in entries:
        print(f"🎶 Downloading: {entry['title']} by {entry.get('uploader', 'Unknown')}")
        ydl_opts = {
            'format': 'bestaudio/best',
            'quiet': False,
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '320',
            }],
            'postprocessor_args': ['-b:a', '320k'],
            'outtmpl': 'temp_audio.%(ext)s',
            'noplaylist': True  # Already handled manually
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([entry['webpage_url']])

        title = entry.get('title', 'Unknown Title')
        artist = entry.get('uploader', 'Unknown Artist')
        final_name = sanitize_filename(f"{artist} - {title}.mp3")

        if os.path.exists("temp_audio.mp3"):
            os.rename("temp_audio.mp3", final_name)
            embed_metadata(final_name, entry)
            print(f"✅ Saved: {final_name}")
            print(f"📁 Location: {os.path.abspath(final_name)}\n")
            last_file = final_name
        else:
            print(f"⚠️ Could not find output for: {title}")
    return last_file


# --------------------
# GUI Layer
# --------------------

class DownloaderGUI(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", **kwargs)

        self.url_input = TextInput(hint_text="Enter YouTube/SoundCloud URL")
        self.add_widget(self.url_input)

        self.log_label = Label(text="Ready")
        self.add_widget(self.log_label)

        self.download_button = Button(text="Download & Play")
        self.download_button.bind(on_press=self.start_download)
        self.add_widget(self.download_button)

        self.delete_button = Button(text="Delete Last File", disabled=True)
        self.delete_button.bind(on_press=self.delete_last_file)
        self.add_widget(self.delete_button)

        self.last_file = None
        self.player = None

    def log(self, msg):
        Clock.schedule_once(lambda dt: setattr(self.log_label, "text", msg))

    def start_download(self, instance):
        url = self.url_input.text.strip()
        if not url:
            self.log("⚠️ Please enter a URL")
            return
        threading.Thread(target=self.download_and_play, args=(url,)).start()

    def download_and_play(self, url):
        self.log("⬇️ Downloading...")
        last_file = download_audio_high_quality(url)
        if not last_file:
            self.log("❌ Download failed")
            return

        self.last_file = last_file
        self.log(f"▶️ Playing {self.last_file}")

        self.player = vlc.MediaPlayer(self.last_file)
        self.player.play()

        self.delete_button.disabled = False

    def delete_last_file(self, instance):
        if self.last_file and os.path.exists(self.last_file):
            os.remove(self.last_file)
            self.log(f"🗑️ Deleted {self.last_file}")
            self.last_file = None
            self.delete_button.disabled = True


class DownloaderApp(App):
    def build(self):
        return DownloaderGUI()


if __name__ == "__main__":
    DownloaderApp().run()
