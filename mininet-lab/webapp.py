"""Web page with one button per lab command. Started by: sudo python3 topology.py --web

The buttons run the same commands as README Step 4 on the Mininet hosts.
"""

import glob
import logging
import os
import shlex
import signal
import threading
import time
from pathlib import Path
from subprocess import DEVNULL, PIPE, STDOUT, TimeoutExpired

from flask import Flask, abort, jsonify, render_template_string, request
from werkzeug.serving import make_server

PORT = 5000
LAB = Path(__file__).resolve().parent
NODES = LAB / "nodes"

_venvs = glob.glob("/home/*/.cache/pypoetry/virtualenvs/tdwii-plus-examples-*")
TDW_VENV = os.environ.get("TDWII_VENV") or (_venvs[0] if _venvs else "")
PYTHON = f"{TDW_VENV}/bin/python"


def script(path, *args):
    return ["sh", str(LAB / path), *args]


def logged(host, name, command):
    """Same as the README: keep the output in nodes/HOST/logs/NAME.log."""
    return script("with-log.sh", host, name, *command)


def scp(port, *options):
    return [PYTHON, "-m", "tdwii_plus_examples.cli.echoscp",
            "-a", "ECHOSCP", "-b", "10.0.0.4", "-p", str(port), "-v", *options]


def scu(*options):
    return [PYTHON, "-m", "tdwii_plus_examples.cli.storescu",
            "--echo", "-aec", "ECHOSCP", "-v", *options]


def scu_tls(*options):
    """SCU on h3 with its own hosts file, so tdwii-scp.lab means h4."""
    return script("with-hosts.sh", str(NODES / "h3/hosts"),
                  *scu(*options, "tdwii-scp.lab", "2763"))


def cert_options(folder, name):
    return ["--tls-cert", f"{folder}/{name}.crt", "--tls-key", f"{folder}/{name}.key"]


def enroll(host, name):
    return logged(host, "enroll", script("nodes/h2/enroll-device.sh", name, str(NODES / host / "est")))


H3, H4 = NODES / "h3/est", NODES / "h4/est"
CA_OPTION = ["--tls-ca", f"{H3}/root_ca.crt"]
ROGUE = ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
         "-subj", "/CN=tdwii-scu.lab", "-addext", "subjectAltName=DNS:tdwii-scu.lab",
         "-keyout", f"{H3}/rogue.key", "-out", f"{H3}/rogue.crt"]

# Servers that stay running: the port they listen on and how to stop them.
SERVERS = {
    "ca": {"label": "CA (step-ca)", "host": "h1", "port": 9000, "log": "step-ca",
           "command": script("nodes/h1/ca/start-step-ca.sh"), "stop": ["pkill", "-x", "step-ca"]},
    "proxy": {"label": "EST proxy", "host": "h2", "port": 8443, "log": "proxy",
              "command": script("nodes/h2/start-proxy.sh"), "stop": ["pkill", "-f", "est_adapter.main"]},
    "scp": {"label": "SCP with mutual TLS", "host": "h4", "port": 2763, "log": "echoscp",
            "command": scp(2763, "--mtls", "--tls-ca", f"{H4}/root_ca.crt", *cert_options(H4, "tdwii-scp.lab")),
            "stop": ["pkill", "-f", "cli.echoscp .*-p 2763"]},
    "plain": {"label": "SCP without TLS", "host": "h4", "port": 11112, "log": "echoscp-plain",
              "command": scp(11112), "stop": ["pkill", "-f", "cli.echoscp .*-p 11112"]},
}

# One-off commands. "expect" is the text that means success, "needs" is a server that must run.
TASKS = {
    "verify-ca": {"label": "Check the CA (from h3)", "host": "h3", "needs": "ca",
                  "commands": [logged("h3", "verify-step-ca",
                                      script("nodes/h1/ca/verify-step-ca.sh", "10.0.0.1"))],
                  "expect": ["All CA checks passed."]},
    "setup-proxy": {"label": "Set up the proxy", "host": "h2", "needs": "ca",
                    "commands": [logged("h2", "setup-proxy", script("nodes/h2/setup-proxy.sh"))],
                    "expect": ["Proxy ready"]},
    "verify-proxy": {"label": "Check the proxy (from h3)", "host": "h3", "needs": "proxy",
                     "commands": [logged("h3", "verify-proxy", script("nodes/h2/verify-proxy.sh", "10.0.0.2"))],
                     "expect": ["HTTP 200", "HTTP 401"]},
    "enroll-scp": {"label": "Enroll SCP (h4)", "host": "h4", "needs": "proxy",
                   "commands": [enroll("h4", "tdwii-scp.lab")], "expect": ["Saved tdwii-scp.lab.key"]},
    "enroll-scu": {"label": "Enroll SCU (h3)", "host": "h3", "needs": "proxy",
                   "commands": [enroll("h3", "tdwii-scu.lab")], "expect": ["Saved tdwii-scu.lab.key"]},
    "echo-tls": {"label": "C-ECHO with mutual TLS", "host": "h3", "needs": "scp",
                 "commands": [logged("h3", "storescu", scu_tls(
                     "--mtls", *CA_OPTION, *cert_options(H3, "tdwii-scu.lab")))],
                 "expect": ["Verification (C-ECHO) successful"]},
    "echo-nocert": {"label": "Test: no client certificate (must fail)", "host": "h3", "needs": "scp",
                    "commands": [logged("h3", "storescu-nocert", scu_tls("--tls", *CA_OPTION))],
                    "expect": ["Verification (C-ECHO) failed"]},
    "echo-rogue": {"label": "Test: certificate from another CA (must fail)", "host": "h3", "needs": "scp",
                   "commands": [ROGUE, logged("h3", "storescu-rogue", scu_tls(
                       "--mtls", *CA_OPTION, *cert_options(H3, "rogue")))],
                   "expect": ["Verification (C-ECHO) failed"]},
    "echo-plain": {"label": "C-ECHO without TLS", "host": "h3", "needs": "plain",
                   "commands": [logged("h3", "storescu-plain", scu("10.0.0.4", "11112"))],
                   "expect": ["Verification (C-ECHO) successful"]},
    "ping": {"label": "Ping h1, h2 and h4 (from h3)", "host": "h3",
             "commands": [["sh", "-c", "for ip in 10.0.0.1 10.0.0.2 10.0.0.4; do "
                           "ping -c1 -W2 $ip || exit 1; done; echo All hosts reachable"]],
             "expect": ["All hosts reachable"]},
    "capture-start": {"label": "Start capture on h4", "host": "h4",
                      "commands": [["sh", "-c", "pgrep -x tcpdump >/dev/null || "
                                    "tcpdump -i h4-eth0 -s0 -U -w /tmp/dicom.pcap "
                                    "'tcp port 2763 or tcp port 11112' >/dev/null 2>&1 &"]],
                      "expect": []},
    "capture-stop": {"label": "Stop capture", "host": "h4",
                     "commands": [["pkill", "-x", "tcpdump"],
                                  ["sh", "-c", "sleep 1; echo \"$(tcpdump -nr /tmp/dicom.pcap 2>/dev/null"
                                   " | wc -l) packets in /tmp/dicom.pcap\""]],
                     "expect": ["packets in /tmp/dicom.pcap"]},
}

# Page layout, in the order to click. ("start"/"stop", server) or ("run", task).
STEPS = [
    ("1. Certificate authority (h1)", [("start", "ca"), ("run", "verify-ca"), ("stop", "ca")]),
    ("2. EST proxy (h2)", [("run", "setup-proxy"), ("start", "proxy"), ("run", "verify-proxy"),
                           ("stop", "proxy")]),
    ("3. Enroll the devices", [("run", "enroll-scp"), ("run", "enroll-scu")]),
    ("4. DICOM with mutual TLS (h3 to h4)", [("start", "scp"), ("run", "echo-tls"), ("run", "echo-nocert"),
                                             ("run", "echo-rogue"), ("stop", "scp")]),
    ("DICOM without TLS (h3 to h4)", [("start", "plain"), ("run", "echo-plain"), ("stop", "plain")]),
    ("Tools", [("run", "ping"), ("run", "capture-start"), ("run", "capture-stop")]),
]

PAGE = """<!doctype html>
<meta charset="utf-8">
<title>RTsec lab</title>
<style>
  body { font-family: sans-serif; margin: 20px; display: flex; gap: 20px; }
  .steps { width: 420px; flex: none; }
  h2 { font-size: 15px; margin: 16px 0 6px; }
  button { margin: 0 4px 6px 0; padding: 6px 10px; cursor: pointer; }
  button:disabled { cursor: wait; }
  pre { background: #111; color: #ddd; padding: 12px; margin: 0; height: 85vh; overflow: auto;
        white-space: pre-wrap; word-break: break-all; }
  .right { flex: 1; min-width: 0; }
  .up { color: green; } .down { color: #999; }
  #result { font-weight: bold; margin-bottom: 8px; min-height: 1.2em; }
</style>
<div class="steps">
  <h1>RTsec lab</h1>
  <div>{% for key, s in servers.items() %}<div id="state-{{ key }}" class="down">&#9679; {{ s.label }}</div>{% endfor %}</div>
  {% for title, buttons in steps %}
    <h2>{{ title }}</h2>
    {% for kind, key in buttons %}
      <button onclick="act('{{ kind }}', '{{ key }}')">
        {%- if kind == 'run' %}{{ tasks[key].label }}{% else %}{{ kind.title() }} {{ servers[key].label }}{% endif -%}
      </button>
    {% endfor %}
  {% endfor %}
</div>
<div class="right">
  <div id="result"></div>
  <pre id="output">Click the buttons from top to bottom.</pre>
</div>
<script>
const result = document.getElementById('result'), output = document.getElementById('output');
const buttons = document.querySelectorAll('button');

async function status() {
  const up = await (await fetch('/status')).json();
  for (const key in up) document.getElementById('state-' + key).className = up[key] ? 'up' : 'down';
}

async function act(kind, key) {
  buttons.forEach(b => b.disabled = true);
  result.textContent = 'Running...';
  result.style.color = 'black';
  try {
    const reply = await (await fetch(`/${kind}/${key}`, {method: 'POST', headers: {'X-Lab': '1'}})).json();
    result.textContent = reply.ok ? 'OK' : 'FAILED';
    result.style.color = reply.ok ? 'green' : 'red';
    output.textContent = reply.output;
    await status();
  } catch (error) {
    result.textContent = 'No answer from the lab: ' + error;
    result.style.color = 'red';
  } finally {
    buttons.forEach(b => b.disabled = false);
  }
}
status();
</script>
"""

app = Flask(__name__)
net = None
busy = threading.Lock()  # one command at a time


def run(host, command, timeout=120):
    # popen starts a separate process on the host, so the mininet> prompt stays usable.
    process = net.get(host).popen(command, stdin=DEVNULL, stdout=PIPE, stderr=STDOUT, text=True)
    try:
        return process.communicate(timeout=timeout)[0]
    except TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        return process.communicate()[0] + "\nTimed out."


def listening(key):
    server = SERVERS[key]
    return f":{server['port']} " in run(server["host"], ["ss", "-Hltn"])


def shown(host, command):
    return f"{host}$ {shlex.join(command).replace(str(LAB) + '/', '')}\n"


@app.before_request
def local_page_only():
    # The lab runs as root: refuse other host names and requests sent by other web sites.
    if request.host not in (f"localhost:{PORT}", f"127.0.0.1:{PORT}"):
        abort(403)
    if request.method == "POST" and request.headers.get("X-Lab") != "1":
        abort(403)


@app.get("/")
def index():
    return render_template_string(PAGE, steps=STEPS, servers=SERVERS, tasks=TASKS)


@app.get("/status")
def status():
    return jsonify({key: listening(key) for key in SERVERS})


@app.post("/start/<key>")
def start_server(key):
    server = SERVERS.get(key) or abort(404)
    host = server["host"]
    command = logged(host, server["log"], server["command"])
    with busy:
        if listening(key):
            return jsonify(ok=True, output=f"{server['label']} is already running.")
        process = net.get(host).popen(command, stdin=DEVNULL, stdout=DEVNULL, stderr=DEVNULL)
        for _ in range(40):
            time.sleep(0.5)
            if listening(key) or process.poll() is not None:
                break
        ok = listening(key)
        log = NODES / host / "logs" / f"{server['log']}.log"
        tail = log.read_text(errors="replace").splitlines()[-20:] if log.exists() else []
    return jsonify(ok=ok, output=shown(host, command) + "\n".join(tail))


@app.post("/stop/<key>")
def stop_server(key):
    server = SERVERS.get(key) or abort(404)
    with busy:
        run(server["host"], server["stop"])
        time.sleep(1)
        ok = not listening(key)
    return jsonify(ok=ok, output=f"{server['label']} {'stopped' if ok else 'is still running'}.")


@app.post("/run/<key>")
def run_task(key):
    task = TASKS.get(key) or abort(404)
    with busy:
        needs = task.get("needs")
        if needs and not listening(needs):
            return jsonify(ok=False, output=f"Start the {SERVERS[needs]['label']} first.")
        output = "".join(shown(task["host"], c) + run(task["host"], c) + "\n" for c in task["commands"])
    # Look only at what the commands printed, not at the command lines themselves.
    printed = "\n".join(line for line in output.splitlines() if not line.startswith(f"{task['host']}$ "))
    return jsonify(ok=all(text in printed for text in task["expect"]), output=output)


def start(network):
    global net
    net = network
    logging.getLogger("werkzeug").setLevel(logging.ERROR)  # keep the mininet> prompt clean
    server = make_server("127.0.0.1", PORT, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"Web page: http://localhost:{PORT}")


def stop_all():
    """topology.py stops the CA and the proxy; stop what else the page can start."""
    for command in (SERVERS["scp"]["stop"], SERVERS["plain"]["stop"], ["pkill", "-x", "tcpdump"]):
        net.get("h4").cmd(shlex.join(command))
