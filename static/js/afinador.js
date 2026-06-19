/* ========================================== */
/* --------------- AFINADOR ----------------- */
/* ========================================== */

const TunerApp = {
    audioContext: null,
    analyser: null,
    isTuning: false,
    animationId: null,
    referenceFrequency: 440,

    async toggle() {
        const btn = document.getElementById('btn-toggle-tuner');
        if (!this.isTuning) {
            try {
                this.audioContext = new (window.AudioContext || window.webkitAudioContext)();
                const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
                const source = this.audioContext.createMediaStreamSource(stream);

                this.analyser = this.audioContext.createAnalyser();
                this.analyser.fftSize = 2048;
                source.connect(this.analyser);
                this.isTuning = true;

                if (btn) {
                    btn.innerHTML = "Detener Afinador";
                    btn.style.backgroundColor = "#e74c3c";
                }
                this.update();
            } catch (err) {
                alert("Para afinar necesito escuchar. Por favor, activa el permiso del micrófono.");
            }
        } else {
            this.stop();
        }
    },

    stop() {
        if (this.audioContext) {
            this.audioContext.close();
            this.audioContext = null;
        }
        this.isTuning = false;
        if (this.animationId) cancelAnimationFrame(this.animationId);

        const btn = document.getElementById('btn-toggle-tuner');
        if (btn) {
            btn.innerHTML = "Iniciar Afinador";
            btn.style.backgroundColor = "var(--color-principal)";
        }

        this.resetUI();
    },

    update() {
        if (!this.isTuning) return;

        const buffer = new Float32Array(this.analyser.fftSize);
        this.analyser.getFloatTimeDomainData(buffer);

        const freq = this.autoCorrelate(buffer, this.audioContext.sampleRate);

        if (freq !== -1) {
            const noteData = this.getNote(freq);

            const noteElem = document.getElementById('note-letter');
            const freqElem = document.getElementById('frequency-value');
            const needle = document.getElementById('gauge-needle');
            const card = document.querySelector('.tuner-display-card');

            if (noteElem) noteElem.innerText = noteData.name;
            if (freqElem) freqElem.innerText = freq.toFixed(1);

            let visualCents = Math.max(-50, Math.min(50, noteData.cents));
            if (needle) needle.style.left = `calc(50% + ${visualCents}%)`;

            if (card) {
                Math.abs(noteData.cents) < 5 ? card.classList.add('tuned') : card.classList.remove('tuned');
            }
        } else {
            this.resetUI();
        }

        this.animationId = requestAnimationFrame(() => this.update());
    },

    resetUI() {
        const noteElem = document.getElementById('note-letter');
        const freqElem = document.getElementById('frequency-value');
        const needle = document.getElementById('gauge-needle');
        const card = document.querySelector('.tuner-display-card');

        if (noteElem) noteElem.innerText = "-";
        if (freqElem) freqElem.innerText = "000.0";
        if (needle) needle.style.left = "50%";
        if (card) card.classList.remove('tuned');
    },

    changeReferenceFreq(amount) {
        this.referenceFrequency += amount;
        if (this.referenceFrequency < 430) this.referenceFrequency = 430;
        if (this.referenceFrequency > 450) this.referenceFrequency = 450;

        const freqElem = document.getElementById('reference-freq-value');
        if (freqElem) freqElem.innerText = this.referenceFrequency + " Hz";
    },

    autoCorrelate(buf, sampleRate) {
        let SIZE = buf.length;
        let rms = 0;

        for (let i = 0; i < SIZE; i++) {
            rms += buf[i] * buf[i];
        }
        rms = Math.sqrt(rms / SIZE);
        if (rms < 0.003) return -1;

        let r1 = 0, r2 = SIZE - 1, thres = 0.05;
        for (let i = 0; i < SIZE / 2; i++) if (Math.abs(buf[i]) > thres) { r1 = i; break; }
        for (let i = 1; i < SIZE / 2; i++) if (Math.abs(buf[SIZE - i]) > thres) { r2 = SIZE - i; break; }

        buf = buf.slice(r1, r2);
        SIZE = buf.length;

        let c = new Array(SIZE).fill(0);
        for (let i = 0; i < SIZE; i++) {
            for (let j = 0; j < SIZE - i; j++) {
                c[i] = c[i] + buf[j] * buf[j + i];
            }
        }

        let d = 0; while (c[d] > c[d + 1]) d++;
        let maxval = -1, maxpos = -1;
        for (let i = d; i < SIZE; i++) {
            if (c[i] > maxval) {
                maxval = c[i];
                maxpos = i;
            }
        }
        let T0 = maxpos;

        let x1 = c[T0 - 1], x2 = c[T0], x3 = c[T0 + 1];
        let a = (x1 + x3 - 2 * x2) / 2;
        let b = (x3 - x1) / 2;
        if (a) T0 = T0 - b / (2 * a);

        return sampleRate / T0;
    },

    getNote(freq) {
        const notes = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];

        const j = Math.round(12 * Math.log2(freq / this.referenceFrequency));
        const expectedFreq = this.referenceFrequency * Math.pow(2, j / 12);
        const cents = Math.round(1200 * Math.log2(freq / expectedFreq));

        let index = (j + 9) % 12;
        if (index < 0) index += 12;

        return { name: notes[index], cents: cents };
    }
};