
import tkinter as tk
from tkinter import messagebox, scrolledtext

from messaging import MessagingClient


class P2PChatGUI:

    def __init__(self, root):
        self.root = root

        self.root.title("P2P Messaging Platform")
        self.root.geometry("650x520")

        self.client = None

        self.login_screen()

        self.root.protocol(
            "WM_DELETE_WINDOW",
            self.close
        )

    def login_screen(self):

        for widget in self.root.winfo_children():
            widget.destroy()

        frame = tk.Frame(
            self.root,
            padx=30,
            pady=30
        )

        frame.pack(expand=True)

        tk.Label(
            frame,
            text="P2P MESSAGING PLATFORM",
            font=("Arial", 18, "bold")
        ).pack(pady=15)

        tk.Label(frame, text="Email address").pack()

        self.email_entry = tk.Entry(
            frame,
            width=35
        )

        self.email_entry.pack(pady=5)

        tk.Label(frame, text="Password").pack()

        self.password_entry = tk.Entry(
            frame,
            width=35,
            show="*"
        )

        self.password_entry.pack(pady=5)

        buttons = tk.Frame(frame)
        buttons.pack(pady=15)

        tk.Button(
            buttons,
            text="Register",
            width=14,
            command=lambda: self.authenticate("register")
        ).pack(side="left", padx=5)

        tk.Button(
            buttons,
            text="Login",
            width=14,
            command=lambda: self.authenticate("login")
        ).pack(side="left", padx=5)

        tk.Label(
            frame,
            text="Start the SIP Proxy Server before connecting.",
            fg="gray"
        ).pack(pady=10)

    def authenticate(self, action):

        email = self.email_entry.get().strip()
        password = self.password_entry.get()

        if not email or not password:
            messagebox.showwarning(
                "Missing information",
                "Enter your email and password."
            )
            return

        if self.client:
            self.client.close()

        self.client = MessagingClient(email)

        self.client.register(
            password,
            action
        )

        self.wait_for_authentication()

    def wait_for_authentication(self):

        if not self.client:
            return

        try:
            while True:
                event = self.client.events.get_nowait()

                if event[0] == "registered":

                    messagebox.showinfo(
                        "SIP Proxy",
                        "Authentication successful. You are online!"
                    )

                    self.chat_screen()
                    return

                elif event[0] == "error":

                    messagebox.showerror(
                        "Authentication failed",
                        event[1]
                    )

                    self.client.close()
                    self.client = None
                    return

        except Exception:
            pass

        self.root.after(
            100,
            self.wait_for_authentication
        )

    def chat_screen(self):

        for widget in self.root.winfo_children():
            widget.destroy()

        top = tk.Frame(
            self.root,
            padx=10,
            pady=10
        )

        top.pack(fill="x")

        tk.Label(
            top,
            text=f"Connected as: {self.client.email}",
            font=("Arial", 10, "bold")
        ).pack(side="left")

        tk.Button(
            top,
            text="Logout",
            command=self.close
        ).pack(side="right")

        # Peer selection
        call_frame = tk.Frame(
            self.root,
            padx=10,
            pady=5
        )

        call_frame.pack(fill="x")

        tk.Label(
            call_frame,
            text="Peer email:"
        ).pack(side="left")

        self.peer_entry = tk.Entry(
            call_frame,
            width=30
        )

        self.peer_entry.pack(
            side="left",
            padx=5
        )

        tk.Button(
            call_frame,
            text="Call / Invite",
            command=self.invite
        ).pack(side="left", padx=3)

        tk.Button(
            call_frame,
            text="Hang up",
            command=self.hangup
        ).pack(side="left", padx=3)

        # Chat messages
        self.chat = scrolledtext.ScrolledText(
            self.root,
            state="disabled",
            wrap="word"
        )

        self.chat.pack(
            fill="both",
            expand=True,
            padx=10,
            pady=10
        )

        # Message input
        send_frame = tk.Frame(
            self.root,
            padx=10,
            pady=10
        )

        send_frame.pack(fill="x")

        self.message_entry = tk.Entry(send_frame)

        self.message_entry.pack(
            side="left",
            fill="x",
            expand=True,
            padx=5
        )

        self.message_entry.bind(
            "<Return>",
            lambda event: self.send_message()
        )

        tk.Button(
            send_frame,
            text="Send",
            width=10,
            command=self.send_message
        ).pack(side="right")

        self.append_message(
            "System",
            "You are online. Enter the other user's email and invite them."
        )

        self.poll_events()

    # ---------------- DISPLAY MESSAGES ----------------
    def append_message(self, sender, message):

        self.chat.configure(state="normal")

        self.chat.insert(
            "end",
            f"{sender}: {message}\n"
        )

        self.chat.configure(state="disabled")

        self.chat.see("end")

    def invite(self):

        peer = self.peer_entry.get().strip()

        if not peer:
            messagebox.showwarning(
                "Peer required",
                "Enter the other user's email."
            )
            return

        self.client.invite(peer)

    def send_message(self):

        message = self.message_entry.get().strip()

        if not message:
            return

        self.client.send_message(message)

        self.message_entry.delete(0, "end")

    def hangup(self):

        if self.client:
            self.client.hangup()

    def poll_events(self):

        if not self.client:
            return

        try:
            while True:

                event = self.client.events.get_nowait()

                kind = event[0]

                if kind == "incoming":

                    _, call_id, caller, peer_address = event

                    answer = messagebox.askyesno(
                        "Incoming call",
                        f"{caller} wants to chat. Accept?"
                    )

                    if answer:

                        self.client.peer_rtp = peer_address

                        self.client.accept_call(
                            call_id,
                            caller
                        )

                        self.append_message(
                            "System",
                            f"Accepted invitation from {caller}."
                        )

                    else:

                        self.client.reject_call(
                            call_id,
                            caller
                        )

                        self.append_message(
                            "System",
                            f"Rejected invitation from {caller}."
                        )

                elif kind == "received":

                    self.append_message(
                        "Peer",
                        event[1]
                    )

                elif kind == "sent":

                    self.append_message(
                        "Me",
                        event[1]
                    )

                elif kind == "info":

                    self.append_message(
                        "System",
                        event[1]
                    )

                elif kind == "sip":

                    self.append_message(
                        "SIP",
                        event[1]
                    )

                elif kind == "error":

                    self.append_message(
                        "Error",
                        event[1]
                    )

        except Exception:
            pass

        self.root.after(
            100,
            self.poll_events
        )

    def close(self):

        if self.client:

            try:
                self.client.hangup()
                self.client.close()

            except Exception:
                pass

            self.client = None

        self.root.destroy()


def launch_gui():

    root = tk.Tk()

    P2PChatGUI(root)

    root.mainloop()


if __name__ == "__main__":
    launch_gui()