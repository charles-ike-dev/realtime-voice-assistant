document.addEventListener('DOMContentLoaded', (event) => {
    const toggleMicBtn = document.getElementById('toggleMic');
    const clearTranscriptionBtn = document.getElementById('clearTranscription');
    const sendToGPTBtn = document.getElementById('sendToGPT');
    const transcriptionText = document.getElementById('transcript_text');
    const gptResponseText = document.getElementById('gpt_text');
    const languageSelect = document.getElementById('languageSelect');

    let isListening = false;
    let selectedLanguage = languageSelect.value;

    var socket = io();

    // Aggiorna la trascrizione in tempo reale
    socket.on('transcription', function(data) {
        transcriptionText.innerText = data;
    });

    // Aggiorna la risposta di GPT-4 in tempo reale
    socket.on('gpt_response', function(data) {
		if (promptSelect.value.includes("html")) {
			console.log(data.replace(/```html|```/g, ''));
			gptResponseText.innerHTML = data.replace(/```html|```/g, '');
		} else {
			gptResponseText.innerText = data;
		}
    });

    // Variabili per l'elaborazione audio e il rilevamento del silenzio
    var mediaRecorder;
    var audioContext;
    var analyser;
    var dataArray;
    var silenceChecker;
    var silenceStartedAt = null;
    var minSilenceDuration = 1000; // millisecondi di silenzio per attivare l'elaborazione
    var silenceThreshold = 5; // Regola questa soglia in base ai test
    var hadSound = false; // Indica se è stato rilevato suono durante la registrazione
    var audioStream;

    toggleMicBtn.addEventListener('click', () => {
		socket.emit('prompt_changed', promptSelect.value);
		socket.emit('language_changed', languageSelect.value);
        isListening = !isListening;
        if (isListening) {
            toggleMicBtn.textContent = 'Disabilita Microfono';
            toggleMicBtn.classList.add('active');
            transcriptionText.textContent = 'In ascolto...';
            startRecording();
        } else {
            toggleMicBtn.textContent = 'Abilita Microfono';
            toggleMicBtn.classList.remove('active');
            transcriptionText.textContent = 'Microfono disabilitato.';
            stopRecording();
        }
    });

    clearTranscriptionBtn.addEventListener('click', () => {
        transcriptionText.textContent = 'Trascrizione cancellata.';
    });

    // Popola il menu a discesa con i nomi dei file di prompt
    fetch('/get_prompts')
        .then(response => response.json())
        .then(data => {
            data.forEach(prompt => {
                const option = document.createElement('option');
                option.value = prompt;
                option.text = prompt.replace('.txt', ''); // Rimuovi l'estensione .txt per visualizzazione
                promptSelect.appendChild(option);
            });
        });
	
    promptSelect.addEventListener('change', () => {
        selectedPrompt = promptSelect.value;
		console.log('Prompt selezionato:', selectedPrompt);
		socket.emit('prompt_changed', selectedPrompt);
    });
	
    sendToGPTBtn.addEventListener('click', () => {
        gptResponseText.textContent = 'Invio della trascrizione a GPT-4...';
        
        // Simula una risposta dopo 2 secondi
        setTimeout(() => {
            // Usa il prompt selezionato per inviare a GPT
            socket.emit('send_to_gpt', { prompt: selectedPrompt });
        }, 2000);
    });

	languageSelect.addEventListener('change', () => {
		selectedLanguage = languageSelect.value;
		// Aggiorna la lingua per la trascrizione
		console.log('Lingua selezionata:', selectedLanguage);
		socket.emit('language_changed', selectedLanguage);
	});

    function startRecording() {
        navigator.mediaDevices.getUserMedia({ audio: true })
        .then(function(stream) {
            audioStream = stream;
            audioContext = new (window.AudioContext || window.webkitAudioContext)();
            var source = audioContext.createMediaStreamSource(stream);
            analyser = audioContext.createAnalyser();
            analyser.fftSize = 2048;
            source.connect(analyser);
            dataArray = new Uint8Array(analyser.fftSize);

            mediaRecorder = new MediaRecorder(stream);
            mediaRecorder.start();

            mediaRecorder.ondataavailable = function(event) {
                // Invia i dati audio solo se è stato rilevato suono
                if (hadSound) {
                    socket.emit('audio_data', event.data);
                } else {
                    console.log('Audio silenzioso rilevato, non inviato per la trascrizione.');
                }
            };

            mediaRecorder.onstop = function() {
                console.log('Registrazione interrotta a causa del silenzio.');
                // Riavvia la registrazione dopo l'elaborazione se l'ascolto è ancora attivo
                if (isListening && mediaRecorder.state === 'inactive') {
                    hadSound = false; // Reimposta il rilevamento del suono
                    mediaRecorder.start();
                    silenceStartedAt = null;
                    silenceChecker = setInterval(checkSilence, 200);
                }
            };

            function checkSilence() {
                analyser.getByteTimeDomainData(dataArray);

                var sum = 0;
                for (var i = 0; i < dataArray.length; i++) {
                    var value = dataArray[i] - 128;
                    sum += Math.abs(value);
                }
                var average = sum / dataArray.length;

                if (average < silenceThreshold) {
                    // Silenzio rilevato
                    if (!silenceStartedAt) {
                        silenceStartedAt = Date.now();
                    } else {
                        if (Date.now() - silenceStartedAt > minSilenceDuration) {
                            // Abbastanza silenzio, interrompe la registrazione
                            mediaRecorder.stop();
                            clearInterval(silenceChecker);
                        }
                    }
                } else {
                    // Suono rilevato
                    hadSound = true;
                    silenceStartedAt = null;
                }
            }

            silenceChecker = setInterval(checkSilence, 200);

        })
        .catch(function(err) {
            console.error('Errore nell\'accesso al microfono: ' + err);
            transcriptionText.textContent = 'Errore nell\'accesso al microfono: ' + err;
        });
    }

    function stopRecording() {
        if (mediaRecorder && mediaRecorder.state !== 'inactive') {
            mediaRecorder.stop();
        }
        if (audioStream) {
            audioStream.getTracks().forEach(track => track.stop());
        }
        if (silenceChecker) {
            clearInterval(silenceChecker);
        }
        if (audioContext) {
            audioContext.close();
        }
    }
});
