# Automatic certificate lifecycle management with EST (RTsec prototype)

A small Mininet lab for the AAPM RTsec group. It shows how radiotherapy devices
can get certificates automatically and use them to protect DICOM traffic.

The lab does the following:

1. A facility certificate authority (CA) is started.
2. An EST server (RFC 7030) accepts certificate requests from devices and gets
   the certificates from the CA using ACME (RFC 8555).
3. Two treatment delivery devices enroll and receive their certificates.
4. The devices exchange a DICOM C-ECHO over mutual TLS. A device without a
   certificate, or with one from another CA, is refused.

Certificate management (steps 1 to 3) is kept separate from certificate use
(step 4). Automatic renewal and revocation are not demonstrated yet; enrolling
again replaces a certificate. This is a teaching prototype, not for production or
real patient data.

## Mininet

[Mininet](https://mininet.org/) creates a virtual network of hosts, switches and
links on a single Linux machine. Each host has its own network interface and IP
address but runs ordinary Linux programs, so real software can be tested without
extra hardware. In this project, Mininet plays the role of a small hospital
network: the CA, the EST server and the two DICOM devices each run on their own
host and talk over one switch, where the traffic can be captured with Wireshark.
The network is defined in
[`mininet-lab/topology.py`](mininet-lab/topology.py). Mininet separates the
network, not the file system, which all hosts share.

## Hosts and services

| Host | Address | Role | Software | Port |
|---|---|---|---|---|
| h1 | 10.0.0.1 | Facility CA | step-ca | 9000 |
| h2 | 10.0.0.2 | EST server | certificate-orchestrator-proxy | 8443 |
| h3 | 10.0.0.3 | DICOM client (SCU) | tdwii_plus_examples `storescu` | |
| h4 | 10.0.0.4 | DICOM server (SCP) | tdwii_plus_examples `echoscp` | 2763 (TLS), 11112 (no TLS) |

## Network

```text
      +------------------------+          +------------------------+
      | h1   10.0.0.1          |          | h2   10.0.0.2          |
      | Facility CA (step-ca)  |          | EST server (proxy)     |
      +-----------+------------+          +-----------+------------+
                  |                                   |
                  +-----------------+-----------------+
                                    |
                           +--------+--------+
                           |  s1             |
                           |  Open vSwitch   |
                           +--------+--------+
                                    |
                  +-----------------+-----------------+
                  |                                   |
      +-----------+------------+          +-----------+------------+
      | h3   10.0.0.3          |          | h4   10.0.0.4          |
      | DICOM SCU              |          | DICOM SCP              |
      +------------------------+          +------------------------+

  Enrollment:   h3, h4  --- EST --->  h2  --- ACME --->  h1
  Domain check:                       h1  --- HTTP (port 80) --->  h2
  DICOM:        h3  ------------ mutual TLS (or plain) ------------>  h4
```

## Projects used

| Project | Used for |
|---|---|
| [smallstep/certificates](https://github.com/smallstep/certificates) (step-ca 0.31.0) and [smallstep/cli](https://github.com/smallstep/cli) (step 0.31.1) | The CA. Release binaries are downloaded by a setup script. |
| [sjswerdloff/certificate-orchestrator-proxy](https://github.com/sjswerdloff/certificate-orchestrator-proxy) (MIT) | The EST server. A copy is in `mininet-lab/nodes/h2/`. |
| [sjswerdloff/tdwii_plus_examples](https://github.com/sjswerdloff/tdwii_plus_examples) (Apache 2.0) | IHE-RO TDW-II sample applications, used here for the DICOM SCU and SCP. Tested at commit `ab92d94`. |

## Installation

Mininet needs Linux, preferably Ubuntu. On Windows, use a recent WSL2 with
Ubuntu 24.04.

### 1. WSL (Windows only)

If you already have Ubuntu running under WSL 2, skip the installation command
below. Otherwise, run PowerShell as administrator:

```powershell
wsl --install -d Ubuntu-24.04
```

You can also update WSL itself:

```powershell
wsl --update
```

All other installation commands are typed in an Ubuntu terminal.

### 2. Mininet and tools

This installs Mininet together with Terminator and Wireshark:

```bash
sudo apt update
sudo apt install -y mininet iproute2 iputils-ping bridge-utils iperf iperf3 net-tools tcpdump terminator wireshark
```

Then check the Mininet installation:

```bash
mn --version
```

Tested with Mininet 2.3.0, Open vSwitch 3.3.9, OpenSSL 3.0.13 and Python 3.12.3.

### 3. Flask and Poetry

```bash
sudo apt install -y python3-flask python3-poetry git curl
```

### 4. Get the code

Clone from the Ubuntu terminal, not with Git for Windows, so that the shell
scripts keep Linux line endings.

```bash
git clone --recurse-submodules https://github.com/Mohammad-b0/rtsec-lab.git
cd rtsec-lab
chmod +x mininet-lab/*.sh
```

The TDW-II examples must be in a folder next to `mininet-lab`. Skip the clone if
the folder is already there.

```bash
git clone https://github.com/sjswerdloff/tdwii_plus_examples.git
cd tdwii_plus_examples
git checkout ab92d94
poetry install
poetry env info --path
cd ..
```

The last Poetry command prints the Python environment path. It is called
`<TDWII_VENV>` below.

### 5. CA and EST server

```bash
sh mininet-lab/nodes/h1/ca/setup-step-ca.sh
sh mininet-lab/nodes/h2/install-proxy.sh
```

Both are needed only once and need internet access (Mininet hosts have none).
The first downloads step-ca and creates the CA. The second creates the Python
environment of the EST server in `~/.venvs/est-proxy`.

Notes on the second script:

* It uses [uv](https://docs.astral.sh/uv/), and installs it if missing, because
  Ubuntu in WSL may not have `python3-venv`.
* It installs `oscrypto` from GitHub, because release 1.3.0 fails with
  OpenSSL 3.0.13.

## Run with the web page

```bash
sudo pkill step-ca      # stops a CA left from an earlier run, if any
cd mininet-lab
sudo python3 topology.py --web
```

Open <http://localhost:5000> in the browser (on Windows, the Windows browser
works). Each button runs one command on a Mininet host. The result appears in the
black box when the command finishes, and the dots show which servers are
running. The `mininet>` prompt stays usable, and `exit` stops everything.

If the TDW-II environment is not found, start with
`sudo TDWII_VENV=<TDWII_VENV> python3 topology.py --web`.

### Open Wireshark on h3

At the `mininet>` prompt:

```text
h3 terminator --no-dbus --title=h3 &
```

In the new terminal, start Wireshark:

```bash
wireshark
```

Capture on the interface `h3-eth0`. The terminal and Wireshark run in the network
namespace of h3, so they show only the traffic of that host.

### First: DICOM without TLS

This needs no certificates. Under **DICOM without TLS (h3 to h4)**, click:

1. **Start SCP without TLS**
2. **C-ECHO without TLS**

In Wireshark, use the filter `tcp.port == 11112`. The association request, the AE
titles and the C-ECHO can be read in clear text. If the packets are not decoded
as DICOM, right-click one, choose *Decode As...* and set port 11112 to DICOM.

Then click **Stop SCP without TLS**.

### Then: the certificate steps

Click from top to bottom.

| Section on the page | Button | Expected result |
|---|---|---|
| 1. Certificate authority (h1) | **Start CA (step-ca)** | The CA dot turns green |
| | **Check the CA (from h3)** | `All CA checks passed.` |
| 2. EST proxy (h2) | **Set up the proxy** | `Proxy ready` |
| | **Start EST proxy** | The proxy dot turns green |
| | **Check the proxy (from h3)** | HTTP `200` and `401` |
| 3. Enroll the devices | **Enroll SCP (h4)** | Certificate for `tdwii-scp.lab` |
| | **Enroll SCU (h3)** | Certificate for `tdwii-scu.lab` |
| 4. DICOM with mutual TLS (h3 to h4) | **Start SCP with mutual TLS** | The SCP dot turns green |
| | **C-ECHO with mutual TLS** | C-ECHO successful |
| | **Test: no client certificate (must fail)** | Refused, shown as OK |
| | **Test: certificate from another CA (must fail)** | Refused, shown as OK |

In Wireshark:

* During enrollment, `tcp.port == 8443` shows the EST connection from h3. It is
  encrypted.
* During the C-ECHO, `tcp.port == 2763` shows the TLS handshake and then only
  encrypted data. The filter `tls.handshake.type == 11` shows the certificates of
  both devices.

The certificates are visible because the lab limits TLS to version 1.2. TLS 1.3
encrypts them; to allow it, add `--tls13` when starting `topology.py`.

The buttons **Start capture on h4** and **Stop capture** under **Tools** save the
DICOM traffic to `/tmp/dicom.pcap` without opening Wireshark.

## Run with commands (Should be equivalent to the above web running)

Start the lab from the `mininet-lab` folder. The paths below are relative to it.

```bash
sudo pkill step-ca
cd mininet-lab
sudo python3 topology.py
```

Type the following at the `mininet>` prompt, one line at a time. Replace
`<TDWII_VENV>` with the path from the installation.

**CA**

```text
h1 sh with-log.sh h1 step-ca sh nodes/h1/ca/start-step-ca.sh > /dev/null &
h3 sh with-log.sh h3 verify-step-ca sh nodes/h1/ca/verify-step-ca.sh 10.0.0.1
```

**EST server**

```text
h2 sh with-log.sh h2 setup-proxy sh nodes/h2/setup-proxy.sh
h2 sh with-log.sh h2 proxy sh nodes/h2/start-proxy.sh > /dev/null &
h3 sh with-log.sh h3 verify-proxy sh nodes/h2/verify-proxy.sh 10.0.0.2
```

**Enrollment**

```text
h4 sh with-log.sh h4 enroll sh nodes/h2/enroll-device.sh tdwii-scp.lab nodes/h4/est
h3 sh with-log.sh h3 enroll sh nodes/h2/enroll-device.sh tdwii-scu.lab nodes/h3/est
```

**DICOM with mutual TLS**

```text
h4 sh with-log.sh h4 echoscp <TDWII_VENV>/bin/python -m tdwii_plus_examples.cli.echoscp -a ECHOSCP -b 10.0.0.4 -p 2763 -v --mtls --tls-cert nodes/h4/est/tdwii-scp.lab.crt --tls-key nodes/h4/est/tdwii-scp.lab.key --tls-ca nodes/h4/est/root_ca.crt > /dev/null &
h4 ss -ltn | grep 2763
h3 sh with-log.sh h3 storescu sh with-hosts.sh nodes/h3/hosts <TDWII_VENV>/bin/python -m tdwii_plus_examples.cli.storescu --echo -aec ECHOSCP -v --mtls --tls-ca nodes/h3/est/root_ca.crt --tls-cert nodes/h3/est/tdwii-scu.lab.crt --tls-key nodes/h3/est/tdwii-scu.lab.key tdwii-scp.lab 2763
```

Send the C-ECHO only after the second line shows that the SCP is listening. The
SCU connects to the name `tdwii-scp.lab`, not the IP address, because the
certificate holds only the name.

**DICOM without TLS**

```text
h4 sh with-log.sh h4 echoscp-plain <TDWII_VENV>/bin/python -m tdwii_plus_examples.cli.echoscp -a ECHOSCP -b 10.0.0.4 -p 11112 -v > /dev/null &
h3 sh with-log.sh h3 storescu-plain <TDWII_VENV>/bin/python -m tdwii_plus_examples.cli.storescu --echo -aec ECHOSCP -v 10.0.0.4 11112
```

Type `exit` to stop the lab. The two refusal tests are described in
[mininet-lab/README.md](mininet-lab/README.md) (steps 4.8 and 4.9).

## Good to know

* Certificates are valid for 24 hours. Enroll again in each session.
* Mininet hosts share one file system, so every host can read every key. The
  host folders only organize the files.
* The CA password and the enrollment settings are lab values. Do not use them, or
  any real credentials or patient data, outside a test setup.
* Keys, certificates, logs and the CA data are excluded from Git. Each user
  creates their own with the setup scripts.
* Logs are saved in `mininet-lab/nodes/<host>/logs/`.
* If the CA does not start and its log says "Cannot acquire directory lock", run
  `sudo pkill step-ca`.
* If Mininet did not stop cleanly, run `sudo mn -c`.

## More detail

* [mininet-lab/README.md](mininet-lab/README.md): full step-by-step runbook
* [mininet-lab/PROJECT_GUIDE.md](mininet-lab/PROJECT_GUIDE.md): concepts, standards and code explained
