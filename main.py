from openai import OpenAI
import os
from flask import Flask, jsonify, render_template
from flask_socketio import SocketIO, emit
from dotenv import load_dotenv

load_dotenv()

# Initialize Flask and SocketIO
app = Flask(__name__)
socketio = SocketIO(app)

# Initialize OpenAI client
client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))

# Initialize variables
transcription = ""
use_case = ""
transcription_language = ""

# Dizionario di mappatura delle lingue ai codici ISO 639-1
language_mapping = {
    'italiano': 'it',
    'italian': 'it',
    'inglese': 'en',
    'english': 'en',
    'spagnolo': 'es',
    'spanish': 'es',
    'tedesco': 'de',
    'german': 'de',
    'francese': 'fr',
    'french': 'fr',
    'portoghese': 'pt',
    'portuguese': 'pt',
    'russo': 'ru',
    'russian': 'ru',
    'cinese': 'zh',
    'chinese': 'zh',
    'giapponese': 'ja',
    'japanese': 'ja',
    'arabo': 'ar',
    'arabic': 'ar',
    # Aggiungi altre lingue se necessario
}

def convert_language(input_string):
    # Converti la stringa in minuscolo e rimuovi spazi
    input_string = input_string.lower().strip()
    # Ottieni il codice ISO 639-1 dal dizionario
    return language_mapping.get(input_string, 'codice non trovato')

# Uso variabili globali, ma funzionano per tutti gli utenti. Da considerare l'uso di variabili di sessione, per utente
@socketio.on('language_changed')
def handle_language(language):
    global transcription_language
    transcription_language = language
    
@socketio.on('prompt_changed')
def handle_prompt(prompt):
    global use_case
    use_case = prompt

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
    language_code = convert_language(transcription_language)
    with open(file_path, 'rb') as audio_file:
        response = client.audio.transcriptions.create(model="whisper-1", file=audio_file, prompt="", response_format="verbose_json", language=language_code)
        # Converte l'oggetto response in un dizionario
        response_dict = response.to_dict()
        # Verifica se 'segments' esiste nel dizionario
        if 'segments' in response_dict and response_dict['segments']:
            no_speech_prob = response_dict['segments'][0]['no_speech_prob']
            # Controlla il valore di no_speech_prob per eliminare le allucinazioni
            if no_speech_prob < 0.30:
                return response_dict['text']
            else:
                return ""
        else:
            return ""

# Function to check if a sentence is complete
def is_sentence_complete(text):
    # Check if the transcription ends with a punctuation that signifies a complete sentence
    #complete_sentence_endings = ['.', '!', '?']
    #return any(text.endswith(punctuation) for punctuation in complete_sentence_endings)
    return True

# Funzione per leggere il contenuto di un file
def read_prompt_from_file(file_path):
    if os.path.exists(file_path):
        with open(file_path, 'r', encoding='utf-8') as file:
            return file.read()
    else:
        return "Il file prompt.txt non è stato trovato."

# Funzione per inviare la trascrizione a GPT-4
def send_to_gpt4(segment):
    #file_path = "prompt.txt"  # Percorso del file
    file_path = './prompts/' + use_case + '.txt'
    prompt_from_file = read_prompt_from_file(file_path)
    
    # Crea il prompt unendo il testo del file con il segmento fornito
    prompt = prompt_from_file + "\n\nTesto: " + segment
    
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "system", "content": prompt}]
    )
    
    gpt_output = response.choices[0].message.content
    
    # Emissione del risultato al front-end
    socketio.emit('gpt_response', gpt_output)

# Front-end HTML
@app.route('/')
def index():
    return render_template('index.html')
    
@app.route('/get_prompts')
def get_prompts():
    prompt_dir = './prompts'
    prompt_files = [f for f in os.listdir(prompt_dir) if f.endswith('.txt')]
    return jsonify(prompt_files)
    
@app.route('/send_to_gpt', methods=['POST'])
def send_to_gpt():
    data = request.json
    prompt_file = data.get('prompt')
    if prompt_file:
        with open(f'./prompts/{prompt_file}', 'r') as file:
            prompt_content = file.read()
        # Qui mandi il prompt a GPT-4 con l'API
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "system", "content": prompt_content}]
        )
        gpt_output = response.choices[0].message.content
    
        # Emissione del risultato al front-end
        socketio.emit('gpt_response', gpt_output)
        return jsonify({'response': 'Risposta di test da GPT-4 con il prompt: ' + prompt_file})
    return jsonify({'error': 'Nessun prompt selezionato'}), 400

if __name__ == "__main__":
    socketio.run(app, debug=True)
