let ws = null;
let currentRoom = null;
let reconnectAttempts = 0;
const MAX_RECONNECT_ATTEMPTS = 5;

// WebSocket URL - construct based on current host
// Connect directly to the gateway on port 8765
function getWebSocketURL() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const hostname = window.location.hostname;
    return `${protocol}//${hostname}:8765`;
}

function joinRoom() {
    const roomNameInput = document.getElementById('roomNameInput');
    const roomName = roomNameInput.value.trim();

    if (!roomName) {
        alert('Please enter a room name');
        return;
    }

    currentRoom = roomName;
    document.getElementById('currentRoomName').textContent = `Room: ${roomName}`;
    
    // Hide room section, show chat section
    document.getElementById('roomSection').style.display = 'none';
    document.getElementById('chatSection').style.display = 'flex';

    // Connect directly to gateway
    connectWebSocket();
}

function connectWebSocket() {
    if (ws && ws.readyState === WebSocket.OPEN) {
        return;
    }

    try {
        const wsUrl = getWebSocketURL();
        console.log('Connecting to WebSocket Gateway:', wsUrl, 'for room:', currentRoom);
        
        ws = new WebSocket(wsUrl);

        ws.onopen = function() {
            console.log('WebSocket connected to gateway');
            updateConnectionStatus(true);
            reconnectAttempts = 0;
            
            // Send join room message immediately (gateway expects this)
            const joinMessage = {
                room: currentRoom,
                message: 'joined the room',
                type: 'join'
            };
            ws.send(JSON.stringify(joinMessage));
        };

        ws.onmessage = function(event) {
            try {
                const data = JSON.parse(event.data);
                
                // Handle conversation history
                if (data.type === 'history' && Array.isArray(data.messages)) {
                    console.log('Received conversation history:', data.messages.length, 'messages');
                    // Clear existing messages
                    document.getElementById('messagesContainer').innerHTML = '';
                    // Render all history messages
                    data.messages.forEach(msg => {
                        const isSent = msg.sender === 'You';
                        addMessage(msg.message, msg.sender, msg.timestamp, isSent);
                    });
                    addSystemMessage(`Loaded ${data.messages.length} previous messages`);
                    return;
                }
                
                // Handle connection confirmation
                if (data.type === 'connected') {
                    addSystemMessage(`Connected to room: ${data.room}`);
                    if (data.instance) {
                        console.log('Assigned to instance:', data.instance);
                    }
                    return;
                }
                
                // Handle error messages
                if (data.error) {
                    alert(`Error: ${data.error}`);
                    updateConnectionStatus(false);
                    disconnect();
                    return;
                }
                
                // Handle regular chat messages
                if (data.message) {
                    const sender = data.instance || data.sender || 'System';
                    addMessage(data.message, sender, data.timestamp, false);
                } else {
                    // Fallback for non-JSON messages
                    addMessage(event.data, 'System', null, false);
                }
            } catch (e) {
                // If not JSON, treat as plain text
                addMessage(event.data, 'System', null, false);
            }
        };

        ws.onerror = function(error) {
            console.error('WebSocket error:', error);
            updateConnectionStatus(false);
            addSystemMessage('Connection error occurred');
        };

        ws.onclose = function() {
            console.log('WebSocket disconnected');
            updateConnectionStatus(false);
            addSystemMessage('Disconnected from server');
            
            // Attempt to reconnect if not manually disconnected
            if (currentRoom && reconnectAttempts < MAX_RECONNECT_ATTEMPTS) {
                reconnectAttempts++;
                setTimeout(() => {
                    console.log(`Reconnection attempt ${reconnectAttempts}...`);
                    connectWebSocket();
                }, 2000 * reconnectAttempts);
            }
        };

    } catch (error) {
        console.error('Failed to create WebSocket connection:', error);
        alert('Failed to connect to WebSocket server. Please check if the server is running.');
        updateConnectionStatus(false);
    }
}

function disconnect() {
    if (ws) {
        if (ws.readyState === WebSocket.OPEN) {
            const leaveMessage = {
                room: currentRoom,
                message: 'left the room',
                type: 'leave'
            };
            ws.send(JSON.stringify(leaveMessage));
        }
        ws.close();
        ws = null;
    }

    // Gateway handles instance release automatically
    currentRoom = null;
    reconnectAttempts = MAX_RECONNECT_ATTEMPTS; // Prevent auto-reconnect

    // Clear messages
    document.getElementById('messagesContainer').innerHTML = '';

    // Show room section, hide chat section
    document.getElementById('roomSection').style.display = 'flex';
    document.getElementById('chatSection').style.display = 'none';
    document.getElementById('roomNameInput').value = '';
}

function sendMessage() {
    const messageInput = document.getElementById('messageInput');
    const message = messageInput.value.trim();

    if (!message) {
        return;
    }

    if (!ws || ws.readyState !== WebSocket.OPEN) {
        alert('Not connected to WebSocket. Please connect first.');
        return;
    }

    if (!currentRoom) {
        alert('No room selected');
        return;
    }

    // Send message as JSON
    const messageData = {
        room: currentRoom,
        message: message,
        sender: 'You',
        type: 'chat'
    };

    ws.send(JSON.stringify(messageData));

    // Display sent message immediately (will also be echoed back from server)
    addMessage(message, 'You', new Date().toISOString(), true);

    // Clear input
    messageInput.value = '';
}

function handleKeyPress(event) {
    if (event.key === 'Enter') {
        sendMessage();
    }
}

function addMessage(content, sender, timestamp, isSent) {
    const messagesContainer = document.getElementById('messagesContainer');
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${isSent ? 'sent' : 'received'}`;

    const headerDiv = document.createElement('div');
    headerDiv.className = 'message-header';
    
    let timeStr = '';
    if (timestamp) {
        try {
            const date = new Date(timestamp);
            timeStr = date.toLocaleTimeString();
        } catch (e) {
            timeStr = timestamp;
        }
    } else {
        timeStr = new Date().toLocaleTimeString();
    }
    
    headerDiv.textContent = `${sender} • ${timeStr}`;

    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    contentDiv.textContent = content;

    messageDiv.appendChild(headerDiv);
    messageDiv.appendChild(contentDiv);
    messagesContainer.appendChild(messageDiv);

    // Scroll to bottom
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

function addSystemMessage(content) {
    addMessage(content, 'System', new Date().toISOString(), false);
}

function updateConnectionStatus(connected) {
    const statusElement = document.getElementById('connectionStatus');
    if (connected) {
        statusElement.textContent = 'Connected';
        statusElement.className = 'connection-status connected';
    } else {
        statusElement.textContent = 'Disconnected';
        statusElement.className = 'connection-status disconnected';
    }

    // Enable/disable message input
    const messageInput = document.getElementById('messageInput');
    const sendBtn = document.getElementById('sendBtn');
    messageInput.disabled = !connected;
    sendBtn.disabled = !connected;
}

// Initialize connection status
updateConnectionStatus(false);
