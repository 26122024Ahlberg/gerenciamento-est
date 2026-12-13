"""Inicia o Vértice ERP:  .venv/bin/python app.py   →   http://127.0.0.1:5050

Antes de subir, verifica a porta (padrão 5050, ou a variável PORTA):
  - livre: usa a porta;
  - ocupada por uma versão anterior DESTE projeto (mesmo app.py, mesma pasta): encerra a versão
    antiga e assume a porta. Assim o navegador nunca fica falando com código desatualizado;
  - ocupada por outro programa: não mexe nele e usa a próxima porta livre, mostrando a URL.
"""
import json
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request

from backend import create_app

PASTA = os.path.realpath(os.path.dirname(os.path.abspath(__file__)))
HOST = "127.0.0.1"
# Portas que os navegadores bloqueiam (ex.: 5060/5061 = SIP): nunca são escolhidas.
BLOQUEADAS_NAVEGADOR = {5060, 5061, 6000, 6566, 6665, 6666, 6667, 6668, 6669, 6697}


def porta_livre(porta):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((HOST, porta))
            return True
        except OSError:
            return False


def _executar(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def processos_na_porta(porta):
    return [int(p) for p in _executar(["lsof", "-t", f"-iTCP:{porta}", "-sTCP:LISTEN"]).split() if p.isdigit()]


def eh_versao_antiga_deste_projeto(pid):
    """Processo Python rodando app.py a partir desta mesma pasta (e que não é este processo)."""
    if pid == os.getpid():
        return False
    comando = _executar(["ps", "-o", "command=", "-p", str(pid)])
    pasta = next((l[1:] for l in _executar(["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"]).splitlines()
                  if l.startswith("n")), "")
    return "python" in comando.lower() and "app.py" in comando and os.path.realpath(pasta) == PASTA


def responde_como_vertice(porta):
    try:
        with urllib.request.urlopen(f"http://{HOST}:{porta}/api/saude", timeout=2) as r:
            return json.loads(r.read() or b"{}")
    except Exception:
        return None


def escolher_porta(preferida):
    if porta_livre(preferida):
        return preferida
    pids = processos_na_porta(preferida)
    antigos = [p for p in pids if eh_versao_antiga_deste_projeto(p)]
    if pids and antigos == pids:
        saude = responde_como_vertice(preferida) or {}
        situacao = "sem login no servidor" if not saude.get("autenticacao") else "possivelmente desatualizada"
        print(f"  Porta {preferida} ocupada por uma versão anterior do Vértice ERP ({situacao}), "
              f"PID {', '.join(map(str, antigos))}. Encerrando e substituindo...")
        for pid in antigos:
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        for _ in range(50):
            if porta_livre(preferida):
                return preferida
            time.sleep(0.1)
        print(f"  A versão anterior não liberou a porta {preferida} a tempo.")
    else:
        print(f"  Porta {preferida} ocupada por outro programa (não foi alterado).")
    for porta in range(preferida + 1, preferida + 50):
        if porta not in BLOQUEADAS_NAVEGADOR and porta_livre(porta):
            return porta
    sys.exit(f"  Nenhuma porta livre entre {preferida} e {preferida + 49}. Defina outra: PORTA=8000 .venv/bin/python app.py")


app = create_app()

if __name__ == "__main__":
    # Porta 5050: no macOS a 5000 costuma estar ocupada pelo AirPlay Receiver.
    porta = escolher_porta(int(os.environ.get("PORTA", "5050")))
    print(f"\n  Vértice ERP rodando em  http://{HOST}:{porta}\n  Banco: {app.config['DATABASE']}\n"
          f"  Para parar: Ctrl+C\n")
    app.run(host=HOST, port=porta, debug=False)
