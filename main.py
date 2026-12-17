import sys

from discovery import SIPProxyServer
from gui import launch_gui


def main():
    if len(sys.argv) < 2:

        print("P2P MESSAGING PLATFORM")
        print("----------------------")
        print("1. Start SIP Proxy Server")
        print("2. Start Client")

        choice = input("Choose an option: ")

        if choice == "1":
            SIPProxyServer().start()

        elif choice == "2":
            launch_gui()

        else:
            print("Invalid choice.")

    else:

        mode = sys.argv[1].lower()

        if mode == "server":
            SIPProxyServer().start()

        elif mode == "client":
            launch_gui()

        else:
            print("Usage:")
            print("python main.py server")
            print("python main.py client")


if __name__ == "__main__":
    main()