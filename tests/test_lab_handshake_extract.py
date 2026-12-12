"""Extractor de handshake RF06: ensamblado y parseo probados sin red ni captura."""

from hashlib import pbkdf2_hmac

import pytest

from motor_wifi.credential_test import Handshake, pairwise_mic, passphrase_matches
from scripts.lab_handshake_extract import ExtractError, build_handshake, parse_packets


SSID = "lab-ssid-propia"
PASSPHRASE = "ClaveSegura12"
AP = bytes.fromhex("02000000aa01")
CLIENT = bytes.fromhex("02000000bb02")
ANONCE = bytes(range(32))
SNONCE = bytes(range(32, 64))
MIC_OFFSET = 81


def _real_handshake(version=2):
    """Construye una trama M2 con un MIC válido para PASSPHRASE y SSID."""
    eapol_zeroed = bytes(MIC_OFFSET) + bytes(16) + bytes(20)  # MIC a ceros en [81:97]
    pmk = pbkdf2_hmac("sha1", PASSPHRASE.encode(), SSID.encode(), 4096, 32)
    mic = pairwise_mic(pmk, Handshake(SSID, AP, CLIENT, ANONCE, SNONCE, eapol_zeroed, b"\x00" * 16, version))
    eapol_real = eapol_zeroed[:MIC_OFFSET] + mic + eapol_zeroed[MIC_OFFSET + 16:]
    key_info_m2 = 0x0108 | version  # MIC(0x100) + pairwise(0x08) + versión; ACK(0x80) en 0
    key_info_m1 = 0x0088 | version  # ACK(0x80) + pairwise(0x08) + versión; sin MIC
    m1 = {"ta": AP.hex(), "ra": CLIENT.hex(), "key_info": key_info_m1,
          "nonce": ANONCE.hex(), "mic": "00" * 16, "eapol": "0203", "mic_offset": 0}
    m2 = {"ta": CLIENT.hex(), "ra": AP.hex(), "key_info": key_info_m2,
          "nonce": SNONCE.hex(), "mic": mic.hex(), "eapol": eapol_real.hex(), "mic_offset": MIC_OFFSET}
    return eapol_zeroed, mic, m1, m2


def test_build_handshake_feeds_the_recovery_engine():
    eapol_zeroed, mic, m1, m2 = _real_handshake()
    out = build_handshake([m1, m2], SSID)
    assert out["apMac"] == AP.hex() and out["clientMac"] == CLIENT.hex()
    assert out["anonce"] == ANONCE.hex() and out["snonce"] == SNONCE.hex()
    assert out["eapolFrame"] == eapol_zeroed.hex()  # MIC quedó en ceros
    assert out["mic"] == mic.hex() and out["keyVersion"] == 2
    hs = Handshake(out["ssid"], bytes.fromhex(out["apMac"]), bytes.fromhex(out["clientMac"]),
                   bytes.fromhex(out["anonce"]), bytes.fromhex(out["snonce"]),
                   bytes.fromhex(out["eapolFrame"]), bytes.fromhex(out["mic"]), out["keyVersion"])
    assert passphrase_matches(hs, PASSPHRASE) is True
    assert passphrase_matches(hs, "otraClave99") is False


def test_build_handshake_requires_message_two():
    _, _, m1, _ = _real_handshake()
    with pytest.raises(ExtractError, match="mensaje 2"):
        build_handshake([m1], SSID)


def test_parse_packets_computes_mic_offset_from_raw_positions():
    _, mic, _, m2 = _real_handshake()
    eapol_hex = m2["eapol"]
    eapol_pos, mic_pos = 36, 36 + MIC_OFFSET
    packet = {"_source": {"layers": {
        "wlan": {"wlan.ta": "02:00:00:00:bb:02", "wlan.ra": "02:00:00:00:aa:01"},
        "eapol_raw": [eapol_hex, eapol_pos, len(eapol_hex) // 2, 0, 0],
        "wlan_rsna_eapol": {
            "wlan_rsna_eapol.keydes.key_info_raw": ["010a", 40, 2, 0, 0],
            "wlan_rsna_eapol.keydes.nonce_raw": [SNONCE.hex(), 49, 32, 0, 0],
            "wlan_rsna_eapol.keydes.mic_raw": [mic.hex(), mic_pos, 16, 0, 0],
        },
    }}}
    [parsed] = parse_packets([packet])
    assert parsed["ta"] == CLIENT.hex() and parsed["ra"] == AP.hex()
    assert parsed["key_info"] == 0x010A
    assert parsed["mic_offset"] == MIC_OFFSET
    assert parsed["mic"] == mic.hex() and parsed["nonce"] == SNONCE.hex()


def test_parse_packets_reads_ethernet_managed_capture():
    _, mic, _, m2 = _real_handshake()
    eapol_hex = m2["eapol"]
    eapol_pos, mic_pos = 14, 14 + MIC_OFFSET  # trama Ethernet: EAPOL tras los 14 bytes de cabecera
    packet = {"_source": {"layers": {
        "eth": {"eth.src": "02:00:00:00:bb:02", "eth.dst": "02:00:00:00:aa:01"},
        "eapol_raw": [eapol_hex, eapol_pos, len(eapol_hex) // 2, 0, 0],
        "wlan_rsna_eapol": {
            "wlan_rsna_eapol.keydes.key_info_raw": ["010a", 18, 2, 0, 0],
            "wlan_rsna_eapol.keydes.nonce_raw": [SNONCE.hex(), 27, 32, 0, 0],
            "wlan_rsna_eapol.keydes.mic_raw": [mic.hex(), mic_pos, 16, 0, 0],
        },
    }}}
    [parsed] = parse_packets([packet])
    assert parsed["ta"] == CLIENT.hex() and parsed["ra"] == AP.hex()
    assert parsed["mic_offset"] == MIC_OFFSET and parsed["mic"] == mic.hex()


def test_parse_packets_reads_raw_addresses_as_in_real_jsonraw():
    # tshark -T jsonraw entrega direcciones solo en *_raw (hex), sin el valor normal.
    _, mic, _, m2 = _real_handshake()
    eapol_hex = m2["eapol"]
    eapol_pos, mic_pos = 36, 36 + MIC_OFFSET
    packet = {"_source": {"layers": {
        "wlan": {"wlan.ta_raw": [CLIENT.hex(), 10, 6, 0, 0], "wlan.ra_raw": [AP.hex(), 16, 6, 0, 0]},
        "eapol_raw": [eapol_hex, eapol_pos, len(eapol_hex) // 2, 0, 0],
        "wlan_rsna_eapol": {
            "wlan_rsna_eapol.keydes.key_info_raw": ["010a", 40, 2, 0, 0],
            "wlan_rsna_eapol.keydes.nonce_raw": [SNONCE.hex(), 49, 32, 0, 0],
            "wlan_rsna_eapol.keydes.mic_raw": [mic.hex(), mic_pos, 16, 0, 0],
        },
    }}}
    [parsed] = parse_packets([packet])
    assert parsed["ta"] == CLIENT.hex() and parsed["ra"] == AP.hex()
    assert parsed["mic_offset"] == MIC_OFFSET and parsed["mic"] == mic.hex()


def test_parse_packets_falls_back_to_content_search_for_mic_offset():
    _, mic, _, m2 = _real_handshake()
    eapol_hex = m2["eapol"]
    packet = {"_source": {"layers": {
        "wlan": {"wlan.ta_raw": [CLIENT.hex(), 10, 6, 0, 0], "wlan.ra_raw": [AP.hex(), 16, 6, 0, 0]},
        "eapol_raw": [eapol_hex, 36, len(eapol_hex) // 2, 0, 0],
        "wlan_rsna_eapol": {
            "wlan_rsna_eapol.keydes.key_info_raw": ["010a", 40, 2, 0, 0],
            "wlan_rsna_eapol.keydes.nonce_raw": [SNONCE.hex(), 49, 32, 0, 0],
            "wlan_rsna_eapol.keydes.mic_raw": [mic.hex(), 999999, 16, 0, 0],  # posición incoherente
        },
    }}}
    [parsed] = parse_packets([packet])
    assert parsed["mic_offset"] == MIC_OFFSET  # ubicado por contenido pese a la posición mala


def test_parse_packets_skips_non_handshake_frames():
    assert parse_packets([{"_source": {"layers": {"wlan": {"wlan.ta": "02:00:00:00:bb:02"}}}}]) == []
