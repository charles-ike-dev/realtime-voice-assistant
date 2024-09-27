from openai import OpenAI
import os
import requests  # Importa il modulo requests per effettuare chiamate HTTP
from flask import Flask, render_template
from flask_socketio import SocketIO, emit
from dotenv import load_dotenv

load_dotenv()

# Initialize Flask and SocketIO
app = Flask(__name__)
socketio = SocketIO(app)

# Initialize OpenAI client
client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))

# Carica la chiave API di ElevenLabs
ELEVENLABS_API_KEY = os.getenv('ELEVENLABS_API_KEY')
# ID della voce da utilizzare (puoi sostituirlo con l'ID della voce che preferisci)
VOICE_ID = os.getenv('ELEVENLABS_VOICE_ID', '21m00Tcm4TlvDq8ikWAM')

# Initialize variables
transcription = ""

# Function to handle audio data sent from the client
@socketio.on('audio_data')
def handle_audio_data(data):
    global transcription
    # Save the received audio data to a file
    audio_file_path = "client_audio.wav"
    with open(audio_file_path, 'wb') as f:
        f.write(data)
    
    # Transcribe the audio using Whisper
    new_transcription = transcribe_audio(audio_file_path)
    
    # Accumulate transcription
    transcription += " " + new_transcription
    transcription = transcription.strip()
    
    # Check if the transcription contains a complete sentence
    if is_sentence_complete(transcription):
        socketio.emit('transcription', transcription)  # Send transcription to front-end
        # Send the transcription to GPT-4
        send_to_gpt4(transcription)
        # Reset transcription after sending
        transcription = ""

# Function to transcribe audio using Whisper API
def transcribe_audio(file_path):
    with open(file_path, 'rb') as audio_file:
        response = client.audio.transcriptions.create(model="whisper-1", file=audio_file)
    return response.text

# Function to check if a sentence is complete
def is_sentence_complete(text):
    # Check if the transcription ends with a punctuation that signifies a complete sentence
    complete_sentence_endings = ['.', '!', '?']
    return any(text.endswith(punctuation) for punctuation in complete_sentence_endings)

# Funzione per leggere il contenuto di un file
def read_prompt_from_file(file_path):
    if os.path.exists(file_path):
        with open(file_path, 'r', encoding='utf-8') as file:
            return file.read()
    else:
        return "Il file prompt.txt non è stato trovato."

# Funzione per inviare la trascrizione a GPT-4 e utilizzare ElevenLabs per il TTS
def send_to_gpt4(segment):
    file_path = "prompt.txt"  # Percorso del file
    prompt_from_file = read_prompt_from_file(file_path)
    
    # Crea il prompt unendo il testo del file con il segmento fornito
    prompt = prompt_from_file + ": " + segment
    
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "system", "content": prompt}]
    )
    
    gpt_output = response.choices[0].message.content
    
    # Emissione del risultato al front-end
    socketio.emit('gpt_response', gpt_output)
    
    # Utilizza l'API di ElevenLabs per convertire il testo in parlato
    if not ELEVENLABS_API_KEY:
        print("ELEVENLABS_API_KEY non è stata impostata.")
        return

    tts_url = f'https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}'
    headers = {
        'xi-api-key': ELEVENLABS_API_KEY,
        'Content-Type': 'application/json'
    }
    data = {
        'text': gpt_output,
        'voice_settings': {
            'stability': 0.75,
            'similarity_boost': 0.75
        }
    }
    
    response_tts = requests.post(tts_url, headers=headers, json=data)
    
    if response_tts.status_code == 200:
        # Il contenuto della risposta è il file audio
        audio_data = response_tts.content
        # Invia i dati audio al front-end
        socketio.emit('audio_response', audio_data)
    else:
        print(f"Errore nel TTS: {response_tts.status_code}, {response_tts.text}")

# Front-end HTML
@app.route('/')
def index():
    return render_template('index.html')

if __name__ == "__main__":
    socketio.run(app, debug=True)
