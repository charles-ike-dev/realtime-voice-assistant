import base64
import os

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from flask_socketio import SocketIO
from openai import OpenAI

load_dotenv()

# Initialize Flask and SocketIO
app = Flask(__name__)
socketio = SocketIO(app)

# Initialize OpenAI client
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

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
    if not input_string:
        return None
    input_string = input_string.lower().strip()
    return language_mapping.get(input_string)

def extract_output_text(response):
    if hasattr(response, "output_text") and response.output_text:
        return response.output_text.strip()

    response_payload = {}
    if hasattr(response, "model_dump"):
        response_payload = response.model_dump()
    elif hasattr(response, "to_dict"):
        response_payload = response.to_dict()

    texts = []
    for item in response_payload.get("output") or []:
        for content in item.get("content", []):
            content_type = content.get("type")
            if content_type in {"output_text", "text"} and content.get("text"):
                texts.append(content["text"])
    return " ".join(texts).strip()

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

    # Transcribe the audio using gpt-4o-transcribe
    new_transcription = transcribe_audio(audio_file_path)

    # Accumulate transcription
    if new_transcription:
        transcription += " " + new_transcription
        transcription = transcription.strip()

    # Check if the transcription contains a complete sentence
    if transcription and is_sentence_complete(transcription):
        socketio.emit('transcription', transcription)  # Send transcription to front-end
        # Send the transcription to GPT-4o mini
        send_to_gpt4(transcription)
        # Reset transcription after sending
        transcription = ""

# Function to transcribe audio using gpt-4o-transcribe
def transcribe_audio(file_path):
    language_code = convert_language(transcription_language)

    with open(file_path, 'rb') as audio_file:
        audio_bytes = audio_file.read()

    audio_base64 = base64.b64encode(audio_bytes).decode('utf-8')

    user_content = []
    if language_code:
        user_content.append({
            "type": "input_text",
            "text": f"Language hint: {language_code}"
        })

    user_content.append({
        "type": "input_audio",
        "audio": {
            "data": audio_base64,
            "format": "wav"
        }
    })

    response = client.responses.create(
        model="gpt-4o-transcribe",
        modalities=["text"],
        input=[{
            "role": "user",
            "content": user_content
        }]
    )

    return extract_output_text(response)

# Function to check if a sentence is complete
def is_sentence_complete(text):
    # TODO: valutare la gestione della punteggiatura per definire le frasi complete
    return True

# Funzione per leggere il contenuto di un file
def read_prompt_from_file(file_path):
    if os.path.exists(file_path):
        with open(file_path, 'r', encoding='utf-8') as file:
            return file.read()
    else:
        return "Il file prompt.txt non e stato trovato."

# Funzione per inviare la trascrizione a GPT-4
def send_to_gpt4(segment):
    file_path = './prompts/' + use_case + '.txt'
    prompt_from_file = read_prompt_from_file(file_path)

    response = client.responses.create(
        model="gpt-4o-mini",
        input=[
            {"role": "system", "content": prompt_from_file},
            {"role": "user", "content": segment}
        ]
    )

    gpt_output = extract_output_text(response)

    if gpt_output:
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
        with open(f'./prompts/{prompt_file}', 'r', encoding='utf-8') as file:
            prompt_content = file.read()
        response = client.responses.create(
            model="gpt-4o",
            input=[
                {"role": "system", "content": prompt_content}
            ]
        )
        gpt_output = extract_output_text(response)

        if gpt_output:
            socketio.emit('gpt_response', gpt_output)
        return jsonify({'response': 'Risposta di test da GPT-4o con il prompt: ' + prompt_file})
    return jsonify({'error': 'Nessun prompt selezionato'}), 400

if __name__ == "__main__":
    socketio.run(app, debug=True)


