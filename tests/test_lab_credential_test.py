"""Ejecutor local RF06/RF08: orquestación probada sin red ni captura."""

import json
from hashlib import pbkdf2_hmac, sha256

import pytest

from motor_wifi.credential_test import Handshake, pairwise_mic
from scripts.lab_credential_test import LabError, load_dictionary, load_handshake, main, run_credential_test


SSID = "lab-ssid-propia"
PASSPHRASE = "ClaveSegura12"


def write_handshake(path, passphrase=PASSPHRASE, version=2):
    ap = bytes.fromhex("02000000aa01")
    client = bytes.fromhex("02000000bb02")
    anonce = bytes(range(32))
    snonce = bytes(range(32, 64))
    eapol = bytes(range(99))
    base = Handshake(SSID, ap, client, anonce, snonce, eapol, b"\x00" * 16, version)
    mic = pairwise_mic(pbkdf2_hmac("sha1", passphrase.encode(), SSID.encode(), 4096, 32), base)
    path.write_text(json.dumps({
        "ssid": SSID, "apMac": ap.hex(), "clientMac": client.hex(),
        "anonce": anonce.hex(), "snonce": snonce.hex(), "eapolFrame": eapol.hex(),
        "mic": mic.hex(), "keyVersion": version,
    }), encoding="utf-8")
    return path


def test_load_handshake_roundtrips(tmp_path):
    handshake = load_handshake(write_handshake(tmp_path / "hs.json"))
    assert handshake.ssid == SSID and handshake.key_version == 2


def test_load_handshake_rejects_malformed(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text('{"ssid": "x"}', encoding="utf-8")
    with pytest.raises(LabError):
        load_handshake(bad)


def test_run_credential_test_recovers_from_local_dictionary(tmp_path):
    handshake = load_handshake(write_handshake(tmp_path / "hs.json"))
    dictionary = tmp_path / "words.txt"
    dictionary.write_bytes(f"malaClave1\n{PASSPHRASE}\n".encode("utf-8"))
    entries, metadata = load_dictionary(dictionary)
    assert metadata.entry_count == 2
    outcome = run_credential_test(handshake, entries, timeout=30)
    assert outcome.status == "completed" and outcome.recovered is True
    assert outcome.secret_ref == sha256(PASSPHRASE.encode()).hexdigest()


def test_default_run_validates_without_executing(tmp_path, capsys):
    handshake = write_handshake(tmp_path / "hs.json")
    dictionary = tmp_path / "words.txt"
    dictionary.write_bytes(f"{PASSPHRASE}\n".encode("utf-8"))
    assert main(["--capture", str(handshake), "--dictionary", str(dictionary)]) == 0
    assert "no se ejecutó la prueba" in capsys.readouterr().out


def test_invalid_dictionary_stops_the_run(tmp_path):
    handshake = write_handshake(tmp_path / "hs.json")
    empty = tmp_path / "empty.txt"
    empty.write_bytes(b"")
    assert main(["--capture", str(handshake), "--dictionary", str(empty)]) == 2
