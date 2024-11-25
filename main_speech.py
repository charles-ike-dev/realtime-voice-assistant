from openai import OpenAI
import os
from flask import Flask, jsonify, render_template
from flask_socketio import SocketIO, emit
from dotenv import load_dotenv
import base64
import tempfile

load_dotenv()

# Initialize Flask and SocketIO
app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")

# Initialize OpenAI client
client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))

# Initialize variables
transcription = ""
use_case = ""
transcription_language = ""

# Language mapping dictionary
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
}

def convert_language(input_string):
    input_string = input_string.lower().strip()
    return language_mapping.get(input_string, 'en')

@socketio.on('language_changed')
def handle_language(language):
    global transcription_language
    transcription_language = language
    
@socketio.on('prompt_changed')
def handle_prompt(prompt):
    global use_case
    use_case = prompt

def text_to_speech(text, voice="alloy"):
    """Convert text to speech using OpenAI's TTS API"""
    try:
        response = client.audio.speech.create(
            model="tts-1",
            voice=voice,
            input=text
        )
        
        # Save the audio to a temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as tmp_file:
            response.stream_to_file(tmp_file.name)
            
        # Read the file and encode to base64
        with open(tmp_file.name, 'rb') as audio_file:
            audio_base64 = base64.b64encode(audio_file.read()).decode('utf-8')
            
        # Clean up the temporary file
        os.unlink(tmp_file.name)
        return audio_base64
        
    except Exception as e:
        print(f"Error in text_to_speech: {str(e)}")
        return None

@socketio.on('audio_data')
def handle_audio_data(data):
    global transcription
    
    # Save the received audio data to a file
    audio_file_path = "client_audio.wav"
    with open(audio_file_path, 'wb') as f:
        f.write(data)
    
    # Transcribe the audio using Whisper
    new_transcription = transcribe_audio(audio_file_path)
    
    if new_transcription:
        # Send transcription to GPT-4 and get response
        gpt_response = send_to_gpt4(new_transcription)
        
        # Convert GPT response to speech
        audio_base64 = text_to_speech(gpt_response)
        
        if audio_base64:
            # Emit both text and audio response
            socketio.emit('gpt_response', {
                'text': gpt_response,
                'audio': audio_base64
            })
        else:
            socketio.emit('gpt_response', {
                'text': gpt_response,
                'audio': None
            })

def transcribe_audio(file_path):
    language_code = convert_language(transcription_language)
    try:
        with open(file_path, 'rb') as audio_file:
            response = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                prompt="",
                response_format="verbose_json",
                language=language_code
            )
            
            response_dict = response.to_dict()
            if 'segments' in response_dict and response_dict['segments']:
                no_speech_prob = response_dict['segments'][0]['no_speech_prob']
                if no_speech_prob < 0.30:
                    return response_dict['text']
    except Exception as e:
        print(f"Error in transcribe_audio: {str(e)}")
    return ""

def read_prompt_from_file(file_path):
    if os.path.exists(file_path):
        with open(file_path, 'r', encoding='utf-8') as file:
            return file.read()
    return "Default prompt: Please respond naturally to the user's input."

def send_to_gpt4(segment):
    file_path = './prompts/' + use_case + '.txt'
    prompt_from_file = read_prompt_from_file(file_path)
    prompt = prompt_from_file + "\n\nUser Input: " + segment
    
    try:
        response = client.chat.completions.create(
            model="gpt-4",
            messages=[{"role": "system", "content": prompt}]
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"Error in send_to_gpt4: {str(e)}")
        return "I apologize, but I encountered an error processing your request."

@app.route('/')
def index():
    return render_template('index.html')
    
@app.route('/get_prompts')
def get_prompts():
    prompt_dir = './prompts'
    prompt_files = [f for f in os.listdir(prompt_dir) if f.endswith('.txt')]
    return jsonify(prompt_files)

if __name__ == "__main__":
    socketio.run(app, debug=True)