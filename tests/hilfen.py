# Test-Helfer (seit 0.72.3): gemeinsame Funktionen der Testdateien – bis 0.72.2 standen sie in test_kern.py.
import os


def secrets_pub():
    import player as PL, secrets
    return pow(2, secrets.randbits(320), PL.DH_P)


def _fremdes_zertifikat(ordner):
    import subprocess
    z, s = os.path.join(ordner, "fremd.pem"), os.path.join(ordner, "fremd.key")
    subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-days", "1",
                    "-subj", "/CN=fremd", "-keyout", s, "-out", z], check=True, capture_output=True)
    with open(z) as f:
        return f.read()


BASIS_TEST = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def lies(*teile):
    return open(os.path.join(BASIS_TEST, *teile), encoding="utf-8").read()
