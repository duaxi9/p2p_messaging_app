
import socket
import struct
import time
import random

RTP_VERSION = 2
PAYLOAD_TYPE = 96
HEADER_FORMAT = "!BBHII"
HEADER_SIZE = 12
def build_rtp_packet(message, sequence):
    first_byte = RTP_VERSION << 6
    second_byte = PAYLOAD_TYPE

    timestamp = int(time.time() * 1000) & 0xFFFFFFFF
    ssrc = random.getrandbits(32)

    header = struct.pack(
        HEADER_FORMAT,
        first_byte,
        second_byte,
        sequence & 0xFFFF,
        timestamp,
        ssrc
    )

    payload = message.encode("utf-8")

    return header + payload


def parse_rtp_packet(packet):
    if len(packet) < HEADER_SIZE:
        raise ValueError("Invalid RTP packet.")

    header = packet[:HEADER_SIZE]

    first, second, sequence, timestamp, ssrc = struct.unpack(
        HEADER_FORMAT, header
    )

    version = first >> 6

    if version != RTP_VERSION:
        raise ValueError("Unsupported RTP version.")

    message = packet[HEADER_SIZE:].decode("utf-8", errors="replace")

    return {
        "sequence": sequence,
        "timestamp": timestamp,
        "ssrc": ssrc,
        "payload_type": second & 0x7F,
        "message": message
    }


def send_rtp_message(sock, address, message, sequence):
    packet = build_rtp_packet(message, sequence)
    sock.sendto(packet, address)


def receive_rtp_message(sock):
    packet, sender = sock.recvfrom(65535)

    message_info = parse_rtp_packet(packet)

    return message_info, sender