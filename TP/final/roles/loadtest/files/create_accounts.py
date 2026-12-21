"""
Cria antecipadamente as contas usadas pelo locustfile.py (lt<processo>-<n>), para que o
registo (bcrypt, pesado em CPU) não entre na medição dos níveis de carga.
Uso: create_accounts.py <url base> <n.º de utilizadores> <n.º de processos do Locust>
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import requests

base, users, procs = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
password = os.environ.get("LT_PASSWORD", "LoadTest1234")


def register(name):
    code = None
    for _ in range(3):           # repete erros transitórios (p.ex. 500 com a BD ocupada)
        try:
            code = requests.post(f"{base}/api/auth/register", timeout=120, json={
                "username": name, "email": f"{name}@loadtest.local", "password": password}).status_code
        except requests.RequestException:
            code = -1
        if code in (201, 409):
            break
    return code


names = [f"lt{w}-{n:04d}" for w in range(procs) for n in range(users)]
with ThreadPoolExecutor(max_workers=4) as pool:
    codes = list(pool.map(register, names))
print({c: codes.count(c) for c in set(codes)})
sys.exit(0 if all(c in (201, 409) for c in codes) else 1)
