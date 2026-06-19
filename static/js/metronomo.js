/* ========================================== */
/* -------------- METRÓNOMO ----------------- */
/* ========================================== */

const MetronomeApp = {
    audioContext: null,
    isPlaying: false,
    bpm: 120,
    beatsPerMeasure: 4,
    currentBeat: 0,
    nextNoteTime: 0.0,
    scheduleAheadTime: 0.1,
    lookahead: 25.0,
    timerID: null,

    tapTimes: [],
    tapTimeout: null,

    init() {
        console.log("Metrónomo listo");
        this.updateDisplay();
        this.renderDots();
    },

    toggle() {
        if (this.isPlaying) {
            this.stop();
        } else {
            this.start();
        }
    },

    start() {
        if (!this.audioContext) {
            this.audioContext = new (window.AudioContext || window.webkitAudioContext)();
        }
        if (this.audioContext.state === 'suspended') {
            this.audioContext.resume();
        }

        this.isPlaying = true;
        this.currentBeat = 0;
        this.nextNoteTime = this.audioContext.currentTime + 0.05;
        this.scheduler();

        const btn = document.getElementById('btn-toggle-metronome');
        const text = document.getElementById('text-toggle-metronome');
        const icon = document.getElementById('icon-play');
        if (btn && text && icon) {
            text.innerText = "Detener";
            btn.style.backgroundColor = '#e74c3c';
            icon.innerHTML = '<rect x="6" y="4" width="4" height="16"></rect><rect x="14" y="4" width="4" height="16"></rect>';
        }
    },

    stop() {
        this.isPlaying = false;
        window.clearTimeout(this.timerID);

        const btn = document.getElementById('btn-toggle-metronome');
        const text = document.getElementById('text-toggle-metronome');
        const icon = document.getElementById('icon-play');
        if (btn && text && icon) {
            text.innerText = "Iniciar";
            btn.style.backgroundColor = 'var(--color-principal)';
            icon.innerHTML = '<path d="M8 5v14l11-7z"/>';
        }
        this.clearVisuals();
    },

    scheduler() {
        while (this.nextNoteTime < this.audioContext.currentTime + this.scheduleAheadTime ) {
            this.scheduleNote(this.currentBeat, this.nextNoteTime);
            this.nextNote();
        }
        this.timerID = window.setTimeout(() => this.scheduler(), this.lookahead);
    },

    scheduleNote(beatNumber, time) {
        const osc = this.audioContext.createOscillator();
        const envelope = this.audioContext.createGain();

        osc.connect(envelope);
        envelope.connect(this.audioContext.destination);

        if (beatNumber === 0) {
            osc.frequency.value = 1200.0;
        } else {
            osc.frequency.value = 800.0;
        }

        envelope.gain.value = 1;
        envelope.gain.exponentialRampToValueAtTime(1, time + 0.001);
        envelope.gain.exponentialRampToValueAtTime(0.001, time + 0.02);

        osc.start(time);
        osc.stop(time + 0.03);

        const timeToPlay = (time - this.audioContext.currentTime) * 1000;
        setTimeout(() => {
            if (this.isPlaying) this.drawVisuals(beatNumber);
        }, timeToPlay);
    },

    nextNote() {
        const secondsPerBeat = 60.0 / this.bpm;
        this.nextNoteTime += secondsPerBeat;
        this.currentBeat++;
        if (this.currentBeat >= this.beatsPerMeasure) {
            this.currentBeat = 0;
        }
    },

    changeBpm(amount) {
        let newBpm = this.bpm + amount;
        if (newBpm < 40) newBpm = 40;
        if (newBpm > 240) newBpm = 240;
        this.bpm = newBpm;
        this.updateDisplay();
    },

    sliderInput(val) {
        this.bpm = parseInt(val);
        this.updateDisplay();
    },

    updateDisplay() {
        const bpmValue = document.getElementById('bpm-value');
        const bpmSlider = document.getElementById('bpm-slider');
        if (bpmValue) bpmValue.innerText = this.bpm;
        if (bpmSlider) bpmSlider.value = this.bpm;
    },

    setMeasure(beats, btnElement) {
        this.beatsPerMeasure = beats;
        this.currentBeat = 0;

        document.querySelectorAll('.measure-btn').forEach(btn => btn.classList.remove('active'));
        if (btnElement) btnElement.classList.add('active');

        this.renderDots();
    },

    renderDots() {
        const container = document.getElementById('beat-indicators');
        if (!container) return;

        container.innerHTML = '';
        for(let i=0; i<this.beatsPerMeasure; i++) {
            const dot = document.createElement('div');
            dot.className = 'beat-dot';
            container.appendChild(dot);
        }
        this.clearVisuals();
    },

    drawVisuals(beatNumber) {
        const dots = document.querySelectorAll('.beat-dot');
        if (!dots.length || beatNumber >= dots.length) return;

        dots.forEach(dot => {
            dot.classList.remove('active');
            dot.classList.remove('accent');
        });

        if (beatNumber === 0) {
            dots[beatNumber].classList.add('accent');
        } else {
            dots[beatNumber].classList.add('active');
        }
    },

    clearVisuals() {
        const dots = document.querySelectorAll('.beat-dot');
        dots.forEach(dot => {
            dot.classList.remove('active');
            dot.classList.remove('accent');
        });
    },

    tapTempo() {
        const now = Date.now();
        this.tapTimes.push(now);

        if (this.tapTimes.length > 4) {
            this.tapTimes.shift();
        }

        if (this.tapTimes.length >= 2) {
            let intervals = [];
            for (let i = 1; i < this.tapTimes.length; i++) {
                intervals.push(this.tapTimes[i] - this.tapTimes[i-1]);
            }

            const averageInterval = intervals.reduce((a, b) => a + b) / intervals.length;
            let newBpm = Math.round(60000 / averageInterval);

            if (newBpm < 40) newBpm = 40;
            if (newBpm > 240) newBpm = 240;

            this.bpm = newBpm;
            this.updateDisplay();
        }

        clearTimeout(this.tapTimeout);
        this.tapTimeout = setTimeout(() => {
            this.tapTimes = [];
        }, 2000);

        const tapBtn = document.querySelector('.tap-btn-subtle');
        if(tapBtn) {
            tapBtn.style.color = 'var(--color-principal)';
            tapBtn.style.borderColor = 'var(--color-principal)';
            tapBtn.style.transform = 'scale(0.96)';

            setTimeout(() => {
                tapBtn.style.color = '';
                tapBtn.style.borderColor = '';
                tapBtn.style.transform = '';
            }, 100);
        }
    }
};