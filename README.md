
# P2P Messaging Platform Using SIP Proxy

## Project Description

A real-time peer-to-peer text messaging application developed using Python.

The application uses a SIP Proxy Server to manage registration and communication sessions. RTP over UDP is used to exchange messages directly between clients.

## Technologies

- Python
- UDP
- SIP
- SDP
- RTP
- UTF-8
- Tkinter
- SHA-256

## Project Structure

- discovery.py: SIP Proxy Server
- gui.py: Graphical client interface
- main.py: Application entry point
- messaging.py: SIP signaling and client communication
- registration.py: User authentication
- rtp.py: RTP packet management
- users.json: Registered accounts

## How to Run

First terminal:

python main.py server

Second terminal:

python main.py client

Third terminal:

python main.py client

Register two different accounts, then invite the other user to start a conversation.

## Communication Workflow

1. REGISTER: User registration and authentication.
2. INVITE: Request to establish a session.
3. 200 OK: Acceptance of the invitation.
4. ACK: Confirmation of session establishment.
5. RTP: Direct exchange of text messages.
6. BYE: Termination of the session.
