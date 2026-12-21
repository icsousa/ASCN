"""
Carga típica de um utilizador do Warracker (Tarefa 2).

Cada utilizador virtual entra com a sua conta (regista-a na primeira vez) e
depois alterna entre as ações mais comuns da interface:
  - abrir a página principal (ficheiros estáticos servidos pelo Nginx);
  - listar as garantias e ver o painel de estatísticas (leituras na BD);
  - criar garantias, algumas com fatura em PDF (escrita na BD e no disco de uploads);
  - descarregar uma fatura (leitura do disco de uploads);
  - apagar garantias antigas (mantém o volume de dados estável entre testes);
  - voltar a fazer login (bcrypt: a operação mais pesada em CPU).
Os pesos dão uma mistura dominada por leituras, como numa utilização real.
"""
import itertools
import os
import random
import threading
from datetime import date, timedelta

from locust import HttpUser, between, task

PASSWORD = os.environ.get("LT_PASSWORD", "LoadTest1234")
POOL = int(os.environ.get("LT_ACCOUNTS", "500"))   # contas reutilizadas entre testes
MAX_OWN = 5                                         # garantias guardadas por utilizador

_counter = itertools.count()
_lock = threading.Lock()

# PDF mínimo (~300 bytes) usado como fatura
PDF = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
       b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
       b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>>endobj\n"
       b"trailer<</Root 1 0 R>>\n%%EOF\n")


class WarrackerUser(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        with _lock:
            n = next(_counter) % POOL
        # com --processes cada processo tem o seu índice: nomes distintos entre processos
        runner = self.environment.runner
        wi = getattr(runner, "worker_index", 0) if runner else 0
        self.username = f"lt{wi}-{n:04d}"
        self.headers = {}
        self.own = []          # ids das garantias criadas por este utilizador
        self.files = {}        # id da garantia -> nome da fatura no disco
        if not self._login():
            with self.client.post("/api/auth/register", name="/api/auth/register", json={
                    "username": self.username, "email": f"{self.username}@loadtest.local",
                    "password": PASSWORD}, catch_response=True) as r:
                if r.status_code == 409:
                    r.success()    # já registada (corrida entre utilizadores virtuais)
            self._login()

    def _login(self):
        with self.client.post("/api/auth/login", name="/api/auth/login",
                              json={"username": self.username, "password": PASSWORD},
                              catch_response=True) as r:
            if r.status_code == 200 and "token" in r.json():
                self.headers = {"Authorization": f"Bearer {r.json()['token']}"}
                return True
            if r.status_code == 401:
                r.success()    # conta ainda não existe: não conta como erro
            return False

    # ---------- leituras ----------
    @task(4)
    def frontend(self):
        self.client.get("/index.html", name="/ (estático)")
        self.client.get("/style.css", name="/ (estático)")
        self.client.get("/script.js", name="/ (estático)")

    @task(8)
    def list_warranties(self):
        self.client.get("/api/warranties", headers=self.headers, name="/api/warranties [GET]")

    @task(4)
    def statistics(self):
        self.client.get("/api/statistics", headers=self.headers, name="/api/statistics")

    @task(2)
    def tags(self):
        self.client.get("/api/tags", headers=self.headers, name="/api/tags")

    @task(2)
    def download_invoice(self):
        if self.files:
            self.client.get(f"/api/secure-file/{random.choice(list(self.files.values()))}",
                            headers=self.headers, name="/api/secure-file [GET]")

    # ---------- escritas ----------
    @task(3)
    def create_warranty(self):
        with_invoice = random.random() < 0.5
        data = {
            "product_name": f"Produto {random.randint(1, 10**6)}",
            "purchase_date": (date.today() - timedelta(days=random.randint(0, 900))).isoformat(),
            "warranty_duration_years": str(random.choice([1, 2, 3])),
            "vendor": random.choice(["Worten", "FNAC", "Amazon", "Radio Popular"]),
            "purchase_price": f"{random.uniform(10, 2000):.2f}",
        }
        files = {"invoice": ("fatura.pdf", PDF, "application/pdf")} if with_invoice else None
        name = "/api/warranties [POST+pdf]" if with_invoice else "/api/warranties [POST]"
        r = self.client.post("/api/warranties", data=data, files=files,
                             headers=self.headers, name=name)
        if r.status_code == 201:
            wid = r.json().get("id")
            if wid:
                self.own.append(wid)
                if with_invoice:
                    self._remember_invoice(wid)
        while len(self.own) > MAX_OWN:
            old = self.own.pop(0)
            self.files.pop(old, None)      # a fatura é apagada com a garantia
            self.client.delete(f"/api/warranties/{old}",
                               headers=self.headers, name="/api/warranties/<id> [DELETE]")

    def _remember_invoice(self, wid):
        r = self.client.get("/api/warranties", headers=self.headers,
                            name="/api/warranties [GET]")
        if r.status_code == 200:
            for w in r.json():
                if w.get("id") == wid and w.get("invoice_path"):
                    self.files[wid] = os.path.basename(w["invoice_path"])

    @task(1)
    def relogin(self):
        self._login()
