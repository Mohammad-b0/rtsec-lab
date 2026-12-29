"""Ask the EST proxy for a certificate.

Usage: enroll-device.py NAME OUTDIR
Creates OUTDIR/NAME.key, OUTDIR/NAME.crt and OUTDIR/root_ca.crt.
"""
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization

from est_adapter.client.est_client import ESTClient

name, outdir = sys.argv[1], Path(sys.argv[2])
lab = Path(__file__).resolve().parents[2]
root = lab / "nodes/h1/ca/step-ca/certs/root_ca.crt"
intermediate = root.with_name("intermediate_ca.crt")
outdir.mkdir(parents=True, exist_ok=True)

with ESTClient("https://10.0.0.2:8443", username="device", password="labpass",
               ca_bundle=str(root)) as client:
    # The CN must equal the DNS name: the proxy orders exactly that name from step-ca.
    result = client.enroll(common_name=name, san_dns_names=[name])
    chain = client.get_ca_certs()

result.save_private_key_pem(outdir / f"{name}.key")
# The proxy returns only the leaf, so add the intermediate: peers then get the full chain.
leaf = result.certificate.public_bytes(serialization.Encoding.PEM)
(outdir / f"{name}.crt").write_bytes(leaf + intermediate.read_bytes())
(outdir / "root_ca.crt").write_bytes(
    b"".join(c.public_bytes(serialization.Encoding.PEM) for c in chain))
print(f"Saved {name}.key, {name}.crt, root_ca.crt in {outdir}")
