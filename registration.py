import hashlib
import json
import os
import threading

USERS_FILE = os.path.join(os.path.dirname(__file__), "users.json")
lock = threading.Lock()


def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def load_users():
    if not os.path.exists(USERS_FILE):
        return {}

    try:
        with open(USERS_FILE, "r", encoding="utf-8") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError):
        return {}


def save_users(users):
    temporary_file = USERS_FILE + ".tmp"

    with open(temporary_file, "w", encoding="utf-8") as file:
        json.dump(users, file, indent=4)

    os.replace(temporary_file, USERS_FILE)


def authenticate(email, password, action):
    email = email.strip().lower()

    if not email or "@" not in email or not password:
        return False, "Invalid email or password."

    with lock:
        users = load_users()
        password_hash = hash_password(password)

        if action == "register":
            if email in users:
                return False, "Account already exists. Please login."

            users[email] = password_hash
            save_users(users)

            return True, "Registration successful."

        elif action == "login":
            if email not in users:
                return False, "Account does not exist."

            if users[email] != password_hash:
                return False, "Incorrect password."

            return True, "Login successful."
    return False, "Invalid action."