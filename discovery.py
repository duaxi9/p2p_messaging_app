import socket

from registration import authenticate
from messaging import parse_sip, build_sip

HOST = "127.0.0.1"
PORT = 5060

def extract_email(value):
    return (
        value.replace("<sip:", "")
        .replace(">", "")
        .strip()
        .lower()
    )

class SIPProxyServer:

    def __init__(self):
        self.server = socket.socket(
            socket.AF_INET,
            socket.SOCK_DGRAM
        )

        self.server.setsockopt(
            socket.SOL_SOCKET,
            socket.SO_REUSEADDR,
            1
        )

        self.server.bind((HOST, PORT))

        self.online_users = {}

        self.sessions = {}

        self.busy_users = {}

    def response_headers(self, headers):
        return {
            "Via": headers.get("via", ""),
            "From": headers.get("from", ""),
            "To": headers.get("to", ""),
            "Call-ID": headers.get("call-id", ""),
            "CSeq": headers.get("cseq", "")
        }

    def send_response(self, address, status, headers, body=""):
        packet = build_sip(
            status,
            headers,
            body
        )

        self.server.sendto(packet, address)

    def end_session(self, call_id):
        session = self.sessions.pop(call_id, None)

        if session:
            caller = session["caller"]
            callee = session["callee"]

            self.busy_users.pop(caller, None)
            self.busy_users.pop(callee, None)

            print(f"Session ended: {call_id}")

    def handle_message(self, data, address):
        start, headers, body = parse_sip(data)

        method = start.split()[0] if start else ""

        sender = extract_email(
            headers.get("from", "")
        )

        response = self.response_headers(headers)

        print("\nReceived:", start)

        if method == "REGISTER":

            action = headers.get("action", "register")
            password = headers.get("password", "")

            success, message = authenticate(
                sender,
                password,
                action
            )

            if success:
                self.online_users[sender] = address

                self.send_response(
                    address,
                    "SIP/2.0 200 OK",
                    response,
                    message
                )

                print("Authentication successful:", sender)
                print("Online users:", list(self.online_users.keys()))

            else:
                self.send_response(
                    address,
                    "SIP/2.0 401 Unauthorized",
                    response,
                    message
                )

                print("Authentication failed:", sender)

            return

        if start.startswith("SIP/2.0"):

            call_id = headers.get("call-id")

            session = self.sessions.get(call_id)

            if not session:
                return

            if (
                start.startswith("SIP/2.0 200")
                and headers.get("cseq", "").endswith("INVITE")
            ):
                self.server.sendto(
                    data,
                    session["caller_address"]
                )

                print("200 OK forwarded to caller.")

            elif start.startswith("SIP/2.0 4"):

                self.server.sendto(
                    data,
                    session["caller_address"]
                )

                self.end_session(call_id)

            return

        if method == "INVITE":

            target = (
                start.split()[1]
                .replace("sip:", "")
                .lower()
            )

            call_id = headers.get("call-id")

            if target not in self.online_users:

                self.send_response(
                    address,
                    "SIP/2.0 404 Not Found",
                    response,
                    "User is not online."
                )

                return

            if sender in self.busy_users or target in self.busy_users:

                self.send_response(
                    address,
                    "SIP/2.0 486 Busy Here",
                    response,
                    "One of the users is already in a call."
                )

                return

            target_address = self.online_users[target]

            self.sessions[call_id] = {
                "caller": sender,
                "callee": target,
                "caller_address": address,
                "callee_address": target_address
            }

            self.busy_users[sender] = call_id
            self.busy_users[target] = call_id

            self.send_response(
                address,
                "SIP/2.0 100 Trying",
                response
            )

            self.server.sendto(
                data,
                target_address
            )

            print(f"INVITE forwarded: {sender} -> {target}")

            return

        if method == "ACK":

            call_id = headers.get("call-id")
            session = self.sessions.get(call_id)

            if not session:
                return

            if sender == session["caller"]:
                destination = session["callee_address"]

            elif sender == session["callee"]:
                destination = session["caller_address"]

            else:
                return

            self.server.sendto(data, destination)

            print("ACK forwarded. Session established.")

            return

        if method == "BYE":

            call_id = headers.get("call-id")
            session = self.sessions.get(call_id)

            if not session:
                self.send_response(
                    address,
                    "SIP/2.0 481 Call Does Not Exist",
                    response
                )

                return

            if sender == session["caller"]:
                destination = session["callee_address"]

            elif sender == session["callee"]:
                destination = session["caller_address"]

            else:
                return
            self.server.sendto(data, destination)

            self.send_response(
                address,
                "SIP/2.0 200 OK",
                response
            )

            self.end_session(call_id)

            print("BYE forwarded. Call terminated.")

            return

        self.send_response(
            address,
            "SIP/2.0 501 Not Implemented",
            response
        )

    def start(self):
        print("================================")
        print("       SIP PROXY SERVER")
        print("================================")
        print(f"Listening on {HOST}:{PORT}")
        print("Waiting for clients...\n")

        try:
            while True:
                data, address = self.server.recvfrom(65535)

                try:
                    self.handle_message(data, address)

                except Exception as error:
                    print("Server error:", error)

        except KeyboardInterrupt:
            print("\nServer stopped.")

        finally:
            self.server.close()
if __name__ == "__main__":
    server = SIPProxyServer()
    server.start()