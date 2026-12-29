#!/usr/bin/env python3
"""Four-host, one-switch topology for the RTsec certificate lifecycle prototype."""

import argparse
import os
from pathlib import Path

from mininet.cli import CLI
from mininet.log import setLogLevel
from mininet.net import Mininet
from mininet.node import OVSSwitch
from mininet.topo import Topo


class RTsecTopology(Topo):
    """Connect the CA, EST adapter, SCU, and SCP to one switch."""

    def build(self) -> None:
        switch = self.addSwitch("s1", failMode="standalone")
        hosts = (
            ("h1", "10.0.0.1/24"),
            ("h2", "10.0.0.2/24"),
            ("h3", "10.0.0.3/24"),
            ("h4", "10.0.0.4/24"),
        )

        for name, address in hosts:
            host = self.addHost(name, ip=address)
            self.addLink(host, switch)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tls13",
        action="store_true",
        help="allow TLS 1.3 (default: cap TLS at 1.2 so Wireshark can show certificates)",
    )
    parser.add_argument(
        "--web",
        action="store_true",
        help="also serve a web page with buttons for the lab commands (needs python3-flask)",
    )
    args = parser.parse_args()
    if args.web:
        import webapp
    if not args.tls13:
        # Mininet hosts inherit this environment, so every host process is capped at TLS 1.2.
        os.environ["OPENSSL_CONF"] = str(Path(__file__).resolve().parent / "openssl-tls12.cnf")

    setLogLevel("info")
    network = Mininet(
        topo=RTsecTopology(),
        switch=OVSSwitch,
        controller=None,
        autoSetMacs=True,
        autoStaticArp=True,
    )
    network.start()
    try:
        print("Topology ready. Run 'pingall' to verify host connectivity.")
        if args.web:
            webapp.start(network)
        CLI(network)
    finally:
        if args.web:
            webapp.stop_all()
        # A step-ca left running would keep its database locked for the next run.
        network.get("h1").cmd("pkill -x step-ca")
        network.get("h2").cmd("pkill -f est_adapter.main")
        network.stop()


if __name__ == "__main__":
    main()
