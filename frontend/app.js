/**
 * Voice Recruiter - Frontend WebRTC Client
 * Uses SmallWebRTC for real-time audio communication with Pipecat backend
 */

class VoiceInterviewClient {
    constructor() {
        this.pc = null;  // RTCPeerConnection
        this.sessionId = null;
        this.isConnected = false;
        this.startTime = null;
        this.durationInterval = null;
        this.audioStream = null;
        
        // UI Elements
        this.elements = {
            startBtn: document.getElementById('startBtn'),
            stopBtn: document.getElementById('stopBtn'),
            statusText: document.getElementById('statusText'),
            statusDescription: document.getElementById('statusDescription'),
            connectionStatus: document.getElementById('connectionStatus'),
            micIcon: document.getElementById('micIcon'),
            liveStats: document.getElementById('liveStats'),
            transcript: document.getElementById('transcript'),
            transcriptPanel: document.getElementById('transcriptPanel'),
            duration: document.getElementById('duration'),
            questionCount: document.getElementById('questionCount'),
            interviewStatus: document.getElementById('interviewStatus')
        };
        
        this.initializeEventListeners();
        console.log('VoiceInterviewClient initialized');
    }
    
    initializeEventListeners() {
        this.elements.startBtn.addEventListener('click', () => this.startInterview());
        this.elements.stopBtn.addEventListener('click', () => this.stopInterview());
    }
    
    async startInterview() {
        try {
            this.updateStatus('Initializing...', 'Setting up your interview', 'connecting');
            this.elements.startBtn.disabled = true;
            
            // Step 1: Request microphone permission
            console.log('Requesting microphone access...');
            this.audioStream = await navigator.mediaDevices.getUserMedia({ 
                audio: {
                    echoCancellation: true,
                    noiseSuppression: true,
                    autoGainControl: true,
                    sampleRate: 16000
                } 
            });
            console.log('Microphone access granted');
            
            // Step 2: Create interview session
            console.log('Creating interview session...');
            const sessionResponse = await fetch('/api/interview/start', {
                method: 'POST'
            });
            
            if (!sessionResponse.ok) {
                throw new Error('Failed to create interview session');
            }
            
            const sessionData = await sessionResponse.json();
            this.sessionId = sessionData.session_id;
            console.log('Session created:', this.sessionId);
            
            // Step 3: Setup WebRTC connection
            await this.setupWebRTC();
            
            // Update UI
            this.updateStatus('Interview Active', 'Speak naturally - the AI interviewer is listening...', 'recording');
            this.elements.stopBtn.disabled = false;
            this.elements.liveStats.classList.remove('hidden');
            this.elements.transcriptPanel.classList.remove('hidden');
            
            // Start duration timer
            this.startTime = Date.now();
            this.durationInterval = setInterval(() => this.updateDuration(), 1000);
            
        } catch (error) {
            console.error('Failed to start interview:', error);
            this.updateStatus('Error', error.message, 'error');
            this.elements.startBtn.disabled = false;
            this.cleanup();
        }
    }
    
    async setupWebRTC() {
        console.log('Setting up WebRTC connection...');
        
        // Create RTCPeerConnection with STUN servers
        const config = {
            iceServers: [
                { urls: 'stun:stun.l.google.com:19302' },
                { urls: 'stun:stun1.l.google.com:19302' }
            ]
        };
        
        this.pc = new RTCPeerConnection(config);
        
        // Add audio track from microphone
        const audioTracks = this.audioStream.getAudioTracks();
        if (audioTracks.length > 0) {
            this.pc.addTrack(audioTracks[0], this.audioStream);
            console.log('Added audio track to peer connection');
        }
        
        // Handle incoming audio from server
        this.pc.ontrack = (event) => {
            console.log('Received remote track:', event.track.kind);
            if (event.track.kind === 'audio') {
                const audio = new Audio();
                audio.srcObject = event.streams[0];
                audio.autoplay = true;
                audio.volume = 1.0;
                console.log('Playing remote audio');
            }
        };
        
        // Handle ICE connection state changes
        this.pc.oniceconnectionstatechange = () => {
            console.log('ICE connection state:', this.pc.iceConnectionState);
            
            switch (this.pc.iceConnectionState) {
                case 'connected':
                case 'completed':
                    this.isConnected = true;
                    this.updateConnectionStatus(true);
                    break;
                case 'disconnected':
                case 'failed':
                case 'closed':
                    this.isConnected = false;
                    this.updateConnectionStatus(false);
                    break;
            }
        };
        
        // Handle connection state changes
        this.pc.onconnectionstatechange = () => {
            console.log('Connection state:', this.pc.connectionState);
        };
        
        // Create offer
        const offer = await this.pc.createOffer({
            offerToReceiveAudio: true,
            offerToReceiveVideo: false
        });
        
        await this.pc.setLocalDescription(offer);
        console.log('Local description set');
        
        // Wait for ICE gathering to complete
        await this.waitForIceGathering();
        
        // Send offer to server and get answer
        console.log('Sending SDP offer to server...');
        const rtcResponse = await fetch('/api/rtc-connect', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                session_id: this.sessionId,
                sdp: this.pc.localDescription.sdp,
                type: this.pc.localDescription.type
            })
        });
        
        if (!rtcResponse.ok) {
            const errorText = await rtcResponse.text();
            throw new Error(`WebRTC connection failed: ${errorText}`);
        }
        
        const rtcData = await rtcResponse.json();
        console.log('Received SDP answer from server');
        
        // Set remote description (server's answer)
        await this.pc.setRemoteDescription({
            type: rtcData.type,
            sdp: rtcData.sdp
        });
        
        console.log('WebRTC setup complete');
    }
    
    async waitForIceGathering() {
        return new Promise((resolve) => {
            if (this.pc.iceGatheringState === 'complete') {
                resolve();
                return;
            }
            
            const checkState = () => {
                if (this.pc.iceGatheringState === 'complete') {
                    this.pc.removeEventListener('icegatheringstatechange', checkState);
                    resolve();
                }
            };
            
            this.pc.addEventListener('icegatheringstatechange', checkState);
            
            // Timeout after 5 seconds
            setTimeout(() => {
                this.pc.removeEventListener('icegatheringstatechange', checkState);
                resolve();
            }, 5000);
        });
    }
    
    async stopInterview() {
        try {
            this.updateStatus('Stopping...', 'Ending interview session', 'connecting');
            this.elements.stopBtn.disabled = true;
            
            // Stop interview on server
            if (this.sessionId) {
                await fetch(`/api/interview/${this.sessionId}/stop`, {
                    method: 'POST'
                });
            }
            
            // Update UI
            this.updateStatus('Interview Complete', 'Thank you for your time!', 'complete');
            
            // Cleanup
            this.cleanup();
            
            setTimeout(() => {
                this.elements.startBtn.disabled = false;
                this.updateStatus('Ready to Start', 'Click "Start Interview" to begin a new interview', 'idle');
            }, 3000);
            
        } catch (error) {
            console.error('Failed to stop interview:', error);
            this.cleanup();
        }
    }
    
    updateStatus(title, description, state) {
        this.elements.statusText.textContent = title;
        this.elements.statusDescription.textContent = description;
        
        // Update icon animation
        const icon = this.elements.micIcon;
        icon.classList.remove('pulse', 'recording');
        
        if (state === 'recording') {
            icon.classList.add('recording');
        } else if (state === 'connecting') {
            icon.classList.add('pulse');
        }
    }
    
    updateConnectionStatus(connected) {
        const statusDiv = this.elements.connectionStatus;
        const dot = statusDiv.querySelector('div');
        const text = statusDiv.querySelector('span');
        
        if (connected) {
            dot.className = 'w-3 h-3 rounded-full bg-green-500 animate-pulse';
            text.textContent = 'Connected';
            text.className = 'text-sm font-medium text-green-600';
        } else {
            dot.className = 'w-3 h-3 rounded-full bg-gray-400';
            text.textContent = 'Not Connected';
            text.className = 'text-sm font-medium text-gray-600';
        }
    }
    
    updateDuration() {
        if (!this.startTime) return;
        
        const elapsed = Math.floor((Date.now() - this.startTime) / 1000);
        const minutes = Math.floor(elapsed / 60);
        const seconds = elapsed % 60;
        
        this.elements.duration.textContent = `${minutes}:${seconds.toString().padStart(2, '0')}`;
    }
    
    addTranscriptMessage(speaker, text) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `p-3 rounded-lg ${
            speaker === 'interviewer' 
                ? 'bg-blue-50 border-l-4 border-blue-500' 
                : 'bg-gray-50 border-l-4 border-gray-500'
        }`;
        
        messageDiv.innerHTML = `
            <div class="flex items-start gap-2">
                <span class="font-semibold text-sm ${
                    speaker === 'interviewer' ? 'text-blue-700' : 'text-gray-700'
                }">
                    ${speaker === 'interviewer' ? '🤖 AI Interviewer' : '👤 You'}
                </span>
            </div>
            <p class="text-gray-800 mt-1">${text}</p>
            <span class="text-xs text-gray-500 mt-1">${new Date().toLocaleTimeString()}</span>
        `;
        
        this.elements.transcript.appendChild(messageDiv);
        this.elements.transcript.scrollTop = this.elements.transcript.scrollHeight;
    }
    
    cleanup() {
        // Clear duration interval
        if (this.durationInterval) {
            clearInterval(this.durationInterval);
            this.durationInterval = null;
        }
        
        // Close peer connection
        if (this.pc) {
            this.pc.close();
            this.pc = null;
        }
        
        // Stop audio stream
        if (this.audioStream) {
            this.audioStream.getTracks().forEach(track => track.stop());
            this.audioStream = null;
        }
        
        this.isConnected = false;
        this.sessionId = null;
        this.startTime = null;
        
        console.log('Cleanup complete');
    }
}

// Initialize client when page loads
let client;
document.addEventListener('DOMContentLoaded', () => {
    client = new VoiceInterviewClient();
});