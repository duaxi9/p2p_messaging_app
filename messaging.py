import socket
import threading
import queue
import uuid

from rtp import send_rtp_message, receive_rtp_message

PROXY_HOST = "127.0.0.1"
PROXY_PORT = 5060


def build_sip(start_line, headers=None, body=""):
    headers = headers or {}

    lines = [start_line]

    for key, value in headers.items():
        lines.append(f"{key}: {value}")

    body_bytes = body.encode("utf-8")
    lines.append(f"Content-Length: {len(body_bytes)}")

    message = "\r\n".join(lines) + "\r\n\r\n" + body

    return message.encode("utf-8")


def parse_sip(data):
    text = data.decode("utf-8", errors="replace")

    head, separator, body = text.partition("\r\n\r\n")

    lines = head.split("\r\n")
    start_line = lines[0]

    headers = {}

    for line in lines[1:]:
        if ":" in line:
            key, value = line.split(":", 1)
            headers[key.strip().lower()] = value.strip()

    return start_line, headers, body if separator else ""


def make_sdp(ip, port):
    return (
        "v=0\r\n"
        "o=- 1 1 IN IP4 " + ip + "\r\n"
        "s=P2P Text Chat\r\n"
        "c=IN IP4 " + ip + "\r\n"
        "t=0 0\r\n"
        "m=message " + str(port) + " RTP/AVP 96\r\n"
        "a=rtpmap:96 UTF8/1000\r\n"
        "a=sendrecv\r\n"
    )


def parse_sdp(body):
    ip = None
    port = None

    for line in body.splitlines():
        if line.startswith("c=IN IP4 "):
            ip = line.split()[-1]

        elif line.startswith("m=message "):
            port = int(line.split()[1])

    if not ip or not port:
        raise ValueError("Invalid SDP information.")

    return ip, port


class MessagingClient:

    def __init__(self, email):
        self.email = email.strip().lower()

        self.proxy = (PROXY_HOST, PROXY_PORT)

        self.events = queue.Queue()
        self.sip_socket = socket.socket(
            socket.AF_INET,
            socket.SOCK_DGRAM
        )

        self.sip_socket.bind(("0.0.0.0", 0))
        self.sip_socket.settimeout(0.5)

        self.rtp_socket = socket.socket(
            socket.AF_INET,
            socket.SOCK_DGRAM
        )

        self.rtp_socket.bind(("0.0.0.0", 0))
        self.rtp_socket.settimeout(0.5)

        self.rtp_port = self.rtp_socket.getsockname()[1]

        self.call_id = None
        self.peer_email = None
        self.peer_rtp = None

        self.sequence = 0
        self.running = True

        threading.Thread(
            target=self.sip_listener,
            daemon=True
        ).start()

        threading.Thread(
            target=self.rtp_listener,
            daemon=True
        ).start()

    def create_headers(self, receiver, call_id=None, cseq="1"):
        return {
            "Via": f"SIP/2.0/UDP 127.0.0.1:{self.sip_socket.getsockname()[1]}",
            "From": f"<sip:{self.email}>",
            "To": f"<sip:{receiver}>",
            "Call-ID": call_id or str(uuid.uuid4()),
            "CSeq": cseq
        }

    def register(self, password, action):
        headers = self.create_headers(self.email)

        headers["CSeq"] = "1 REGISTER"
        headers["Action"] = action
        headers["Password"] = password

        packet = build_sip(
            "REGISTER sip:proxy SIP/2.0",
            headers
        )

        self.sip_socket.sendto(packet, self.proxy)

    def invite(self, peer_email):
        peer_email = peer_email.strip().lower()

        self.call_id = str(uuid.uuid4())
        self.peer_email = peer_email

        headers = self.create_headers(
            peer_email,
            self.call_id,
            "1 INVITE"
        )

        body = make_sdp(
            "127.0.0.1",
            self.rtp_port
        )

        packet = build_sip(
            f"INVITE sip:{peer_email} SIP/2.0",
            headers,
            body
        )

        self.sip_socket.sendto(packet, self.proxy)

        self.events.put((
            "info",
            f"INVITE sent to {peer_email}. Waiting for response."
        ))

    def accept_call(self, call_id, caller_email):
        self.call_id = call_id
        self.peer_email = caller_email

        headers = self.create_headers(
            caller_email,
            call_id,
            "1 INVITE"
        )

        body = make_sdp(
            "127.0.0.1",
            self.rtp_port
        )

        packet = build_sip(
            "SIP/2.0 200 OK",
            headers,
            body
        )

        self.sip_socket.sendto(packet, self.proxy)

        self.events.put((
            "info",
            f"Call accepted from {caller_email}."
        ))

    def reject_call(self, call_id, caller_email):
        headers = self.create_headers(
            caller_email,
            call_id,
            "1 INVITE"
        )

        packet = build_sip(
            "SIP/2.0 486 Busy Here",
            headers
        )

        self.sip_socket.sendto(packet, self.proxy)
    def send_ack(self):
        if not self.peer_email or not self.call_id:
            return

        headers = self.create_headers(
            self.peer_email,
            self.call_id,
            "2 ACK"
        )

        packet = build_sip(
            f"ACK sip:{self.peer_email} SIP/2.0",
            headers
        )

        self.sip_socket.sendto(packet, self.proxy)

        self.events.put((
            "info",
            "ACK sent. SIP session established."
        ))

    def send_message(self, message):
        if not self.peer_rtp:
            self.events.put((
                "error",
                "No active session. Establish a call first."
            ))
            return

        self.sequence += 1

        try:
            send_rtp_message(
                self.rtp_socket,
                self.peer_rtp,
                message,
                self.sequence
            )

            self.events.put(("sent", message))

        except OSError as error:
            self.events.put(("error", str(error)))

    def hangup(self):
        if self.call_id and self.peer_email:
            headers = self.create_headers(
                self.peer_email,
                self.call_id,
                "3 BYE"
            )

            packet = build_sip(
                f"BYE sip:{self.peer_email} SIP/2.0",
                headers
            )

            self.sip_socket.sendto(packet, self.proxy)

        self.clear_call()

        self.events.put(("info", "Call ended."))

    def clear_call(self):
        self.call_id = None
        self.peer_email = None
        self.peer_rtp = None
    def sip_listener(self):
        while self.running:
            try:
                data, address = self.sip_socket.recvfrom(65535)

            except socket.timeout:
                continue

            except OSError:
                break

            start, headers, body = parse_sip(data)

            call_id = headers.get("call-id")

            if start.startswith("SIP/2.0"):

                self.events.put(("sip", start))

                if (
                    start.startswith("SIP/2.0 200")
                    and headers.get("cseq", "").endswith("REGISTER")
                ):
                    self.events.put(("registered", start))

                elif (
                    start.startswith("SIP/2.0 200")
                    and headers.get("cseq", "").endswith("INVITE")
                ):
                    try:
                        self.peer_rtp = parse_sdp(body)
                        self.send_ack()

                    except ValueError as error:
                        self.events.put(("error", str(error)))

                elif start.startswith("SIP/2.0 4"):
                    self.events.put(("error", start))

                continue

            if start.startswith("INVITE "):

                caller = (
                    headers.get("from", "")
                    .replace("<sip:", "")
                    .replace(">", "")
                )

                try:
                    peer_address = parse_sdp(body)

                except ValueError:
                    self.events.put((
                        "error",
                        "Invalid SDP received."
                    ))
                    continue

                self.events.put((
                    "incoming",
                    call_id,
                    caller,
                    peer_address
                ))

            elif start.startswith("ACK "):

                self.events.put((
                    "info",
                    "ACK received. Session established."
                ))

            elif start.startswith("BYE "):

                self.events.put((
                    "info",
                    "The other user ended the conversation."
                ))

                self.clear_call()

    def rtp_listener(self):
        while self.running:
            try:
                message_info, sender = receive_rtp_message(
                    self.rtp_socket
                )

            except socket.timeout:
                continue

            except OSError:
                break

            except ValueError as error:
                self.events.put(("error", str(error)))
                continue

            self.events.put((
                "received",
                message_info["message"],
                message_info["sequence"],
                sender
            ))

    def close(self):
        self.running = False

        self.sip_socket.close()
        self.rtp_socket.close()