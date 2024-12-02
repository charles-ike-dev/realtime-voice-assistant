document.addEventListener('DOMContentLoaded', () => {
    // Elementi DOM
    const toggleMicBtn = document.getElementById('toggleMic');
    const recordBtn = document.getElementById('recordBtn');
    const recordIcon = document.getElementById('recordIcon');
    const pauseIcon = document.getElementById('pauseIcon');
    const recordLabel = document.getElementById('recordLabel');
    const clearTranscriptionBtn = document.getElementById('clearTranscription');
    const gptResponseText = document.getElementById('gpt_text');
    const controls = document.getElementById('controls');
    const gptResponse = document.getElementById('gpt_response');
    const labHeader = document.getElementById('labHeader');
    const styleOptions = document.getElementById('style_options');
    const promptSelect = document.getElementById('promptSelect');
    const promptButton = document.getElementById('promptButton');
    const micLabel = document.getElementById('micLabel');
    const micIcon = document.getElementById('micIcon');
    const languageSelectButton = document.getElementById('languageSelectButton');
    const languageDropdownMenu = document.getElementById('languageDropdownMenu');
    const selectedLanguageText = document.getElementById('selectedLanguageText');
    const fontDropdownButton = document.getElementById('fontDropdownButton');
    const fontDropdownMenu = document.getElementById('fontDropdownMenu');
    const selectedFont = document.getElementById('selectedFont');
    const sunButton = document.getElementById('sunButton');
    const moonButton = document.getElementById('moonButton');
    const gptHeading = document.getElementById('gpt_heading');
    const chatHistory = document.getElementById("chat_history");
    const waitingText = document.getElementById("waiting_text");
    const errorText = document.getElementById("error_text");

    // Variabili di stato
    let isListening = false;
    let isPlaying = false;
    let selectedLanguage = selectedLanguageText.textContent;
    const socket = io();

    // Variabili per l'audio
    let mediaRecorder, audioContext, analyser, dataArray, silenceChecker, audioStream;
    let silenceStartedAt = null;
    const minSilenceDuration = 1000;
    const silenceThreshold = 5;
    let hadSound = false;

    // Eventi socket
    socket.on('transcription', (data) => {
        addChat('transcript_text', data);
    });

    socket.on('gpt_response', (data) => {
        addChat('gpt_text', marked.parse(data));
    });

    // Gestione del microfono
    toggleMicBtn.addEventListener('mouseover', () => {
        if (!isListening) {
            micIcon.src = 'static/images/RtA_Icon_Microfono ON.png';
        }
    });

    toggleMicBtn.addEventListener('mouseout', () => {
        micIcon.src = isListening ? 'static/images/RtA_Icon_Microfono ON.png' : 'static/images/RtA_Icon_Microfono OFF.png';
    });

    toggleMicBtn.addEventListener('click', async () => {
        navigator.mediaDevices.getUserMedia({ audio: true })
        .then((stream) => {
            audioStream = stream;
            if (audioStream) {
                isListening = true;
                updateMicState();
            }
        })
        .catch((err) => {
            console.error('Errore nell\'accesso al microfono: ' + err);
            waitingText.textContent = '';
            errorText.textContent = 'Errore nell\'accesso al microfono: ' + err;
        });
    });

    function updateRecordBtnState () {
        recordIcon.classList.toggle('hidden', isPlaying)
        pauseIcon.classList.toggle('hidden', !isPlaying)
        recordLabel.textContent = isPlaying ? 'Registrazione in corso' : 'Registrazione in pausa';
    }

    function updateMicState() {
        micLabel.textContent = isListening ? 'Disabilita Microfono' : 'Abilita Microfono';
        micIcon.src = isListening ? 'static/images/RtA_Icon_Microfono ON.png' : 'static/images/RtA_Icon_Microfono OFF.png';
        toggleMicBtn.classList.add('hidden');
        recordBtn.classList.remove('hidden')
        labHeader.classList.toggle('hidden', isListening);
        gptResponse.classList.toggle('hidden', !isListening);
        styleOptions.classList.toggle('hidden', !isListening);
        controls.classList.toggle('mic-enabled', isListening);
        controls.classList.toggle('mic-disabled', !isListening);
        clearTranscriptionBtn.disabled = !isListening;
        clearTranscriptionBtn.classList.toggle('opacity-50', !isListening);
        clearTranscriptionBtn.style.backgroundColor = isListening ? '#9EB5BD' : '#ffffff';
        clearTranscriptionBtn.style.color = isListening ? '#ffffff' : '#9EB5BD';
        isListening ? startRecording() : stopRecording();
        updateRecordBtnState();
        socket.emit('prompt_changed', promptButton.textContent);
        socket.emit('language_changed', selectedLanguageText.textContent);
    }

    recordBtn.addEventListener('click', () => {
        isPlaying ? pauseRecording() : resumeRecording();
        isPlaying = !isPlaying;
        updateRecordBtnState();
    });

    // Pulsante per cancellare la trascrizione
    clearTranscriptionBtn.addEventListener('click', () => {
        chatHistory.removeChild();
    });

    // Selezione del prompt
    promptButton.addEventListener('click', () => {
        promptSelect.classList.toggle('hidden');
        if (promptSelect.children.length === 0) {
            fetch('/get_prompts')
                .then(response => response.json())
                .then(data => {
                    data.forEach(prompt => {
                        const li = document.createElement('li');
                        li.className = 'px-4 py-2 text-white hover:bg-[#e50e46] cursor-pointer';
                        li.innerText = prompt.replace('.txt', '');
                        promptSelect.appendChild(li);

                        li.addEventListener('click', () => {
                            promptButton.innerText = li.innerText;
                            socket.emit('prompt_changed', promptButton.textContent);
                            promptSelect.classList.add('hidden');
                        });
                    });
                })
                .catch(error => console.error('Errore nel recupero dei prompt:', error));
        }
    });

    // Selezione della lingua
    languageSelect.addEventListener('click', () => {
        languageDropdownMenu.classList.toggle('hidden');
		console.log('Language button cliccato')
    });

    document.addEventListener('click', (event) => {
        if (!languageSelect.contains(event.target) && !languageDropdownMenu.contains(event.target)) {
            languageDropdownMenu.classList.add('hidden');
        }
    });

    window.selectLanguage = function(language) {
        selectedLanguageText.innerText = language;
        selectedLanguage = language;
        languageDropdownMenu.classList.add('hidden');
        socket.emit('language_changed', selectedLanguage);
    };

    // Selezione del font
    fontDropdownButton.addEventListener('click', () => {
        fontDropdownMenu.classList.toggle('hidden');
    });

    window.addEventListener('click', (event) => {
        if (!fontDropdownButton.contains(event.target) && !fontDropdownMenu.contains(event.target)) {
            fontDropdownMenu.classList.add('hidden');
        }
    });

    window.selectFont = function(font) {
        selectedFont.textContent = font;
        fontDropdownMenu.classList.add('hidden');
        console.log(`Font selezionato: ${font}`);
    };

    // Cambio tema
    sunButton.addEventListener('click', () => setLightMode(true));
    moonButton.addEventListener('click', () => setLightMode(false));

    function setLightMode(isLight) {
        const textColor = isLight ? 'text-[#333333]' : 'text-white';
        const bgColor = isLight ? 'white' : 'transparent';
        gptResponse.style.backgroundColor = bgColor;
        gptHeading.classList.toggle('text-white', !isLight);
        gptHeading.classList.toggle('text-[#333333]', isLight);
        if (gptResponseText) {
            gptResponseText.classList.toggle('text-white', !isLight);
            gptResponseText.classList.toggle('text-[#333333]', isLight);
        }
    }

    // Funzioni di registrazione
    function startRecording() {
        console.log('start recording');
        if (audioStream) {
            audioContext = new (window.AudioContext || window.webkitAudioContext)();
            const source = audioContext.createMediaStreamSource(audioStream);
            analyser = audioContext.createAnalyser();
            analyser.fftSize = 2048;
            source.connect(analyser);
            dataArray = new Uint8Array(analyser.fftSize);

            mediaRecorder = new MediaRecorder(audioStream);
            mediaRecorder.start();
            isPlaying = true;

            const rect = gptResponse.getBoundingClientRect();
            const viewportHeight = window.innerHeight;
            const isCentered = rect.top >= viewportHeight * 0.3 && rect.bottom <= viewportHeight * 0.7;
    
            if (!isCentered) {
                gptResponse.scrollIntoView({ behavior: "smooth", block: "center" });
            }

            mediaRecorder.ondataavailable = (event) => {
                if (hadSound && isPlaying) {
                    socket.emit('audio_data', event.data);
                } else {
                    console.log('Audio silenzioso rilevato, non inviato per la trascrizione.');
                }
            };

            mediaRecorder.onstop = () => {
                if (isListening) {
                    hadSound = false;
                    mediaRecorder.start();
                    silenceStartedAt = null;
                    silenceChecker = setInterval(checkSilence, 200);
                }
            };

            silenceChecker = setInterval(checkSilence, 200);
        }
    }

    function pauseRecording() {
        if (mediaRecorder && mediaRecorder.state === "recording") {
            mediaRecorder.pause();
            console.log("Recording paused.");
        } else {
            console.log("Recording is not active; cannot pause.");
        }
    }
    
    function resumeRecording() {
        if (mediaRecorder && mediaRecorder.state === "paused") {
            mediaRecorder.resume();
            console.log("Recording resumed.");
        } else {
            console.log("Recording is not paused; cannot resume.");
        }
    }

    function stopRecording() {
        if (mediaRecorder && mediaRecorder.state !== 'inactive') mediaRecorder.stop();
        if (audioStream) audioStream.getTracks().forEach(track => track.stop());
        if (silenceChecker) clearInterval(silenceChecker);
        if (audioContext) audioContext.close();
    }

    function checkSilence() {
        analyser.getByteTimeDomainData(dataArray);
        const sum = dataArray.reduce((acc, val) => acc + Math.abs(val - 128), 0);
        const average = sum / dataArray.length;

        if (average < silenceThreshold) {
            if (!silenceStartedAt) {
                silenceStartedAt = Date.now();
            } else if (Date.now() - silenceStartedAt > minSilenceDuration) {
                mediaRecorder.stop();
                clearInterval(silenceChecker);
            }
        } else {
            hadSound = true;
            silenceStartedAt = null;
        }
    }

    function addChat(type, message) {
        const bubbleContainer = document.createElement("div");
        bubbleContainer.id = type === `${type}_container`;
        bubbleContainer.className = `flex w-full ${type === "transcript_text" ? 'justify-start' : 'justify-end'}`;

        const msgBubble = document.createElement("div");
        msgBubble.id = type;
        msgBubble.className = "p-3 font-dm-sans font-extralight text-base rounded-lg";
        msgBubble.style.cssText = `width: fit-content; max-width: 70%; ${type === "transcript_text" ? 'background-color: rgb(203, 213, 225)' : 'background-color: rgb(125 211 252)'};`;
        msgBubble.innerHTML = message;

        bubbleContainer.appendChild(msgBubble);
        chatHistory.appendChild(bubbleContainer);
        chatHistory.scrollTop = chatHistory.scrollHeight;
    }
});