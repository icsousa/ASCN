# Checkpoint 2 — Warracker no GKE (Grupo 48)

Esta pasta tem a estrutura exigida em *Requisitos de Desenvolvimento* (discussion #10 do ASCN-UM)
e é o conteúdo que deve ficar na **raiz** do repositório do grupo (`ASCN-UM/2627-g048-s1`).
A pasta `vagrant/` é só para correr tudo localmente e pode ficar de fora.

```
gke-cluster-create.yml    # fornecido pelos docentes (não alterar)
gke-cluster-destroy.yml   # fornecido pelos docentes (não alterar)
warracker-deploy.yml      # instala o Warracker (instalação nova ou retoma com dados)
warracker-undeploy.yml    # pára o Warracker; -e delete_data=true apaga também os dados
test-all.yml              # fornecido pelos docentes (não alterar)
inventory/gcp.yml         # variáveis gcp_* e de teste; app_ip/app_port escritos pelo deploy
group_vars/all.yml        # variáveis da aplicação (imagens, portas, tamanhos dos discos)
roles/
  gke_cluster_create/  gke_cluster_destroy/  test_warracker/   # dos docentes (não alterar)
  storage/     # StorageClass própria (warracker-sc, disco pd-balanced)
  postgres/    # Secret (password da BD + SECRET_KEY), PVC, Deployment e Service ClusterIP
  warracker/   # PVC dos uploads, Deployment, Service LoadBalancer e escrita de app_ip/app_port
vagrant/Vagrantfile       # VM de controlo com Ansible, gcloud e kubectl
```

## Como funciona

- **Pods separados:** PostgreSQL (`warrackerdb-deployment`) e Warracker (`warracker-deployment`, Nginx + Gunicorn na imagem oficial `ghcr.io/sassanix/warracker/main:1.0.7`). O código da aplicação não é alterado (discussion #13).
- **Acesso externo:** Service `LoadBalancer` na porta 80. O deploy espera pelo IP público, grava `app_ip` e `app_port` em `inventory/gcp.yml` (com `lineinfile`, como é obrigatório) e confirma `GET /api/health = 200`.
- **Persistência:** a BD e os uploads ficam em PVCs. O Secret com a password da BD e a `SECRET_KEY` dos JWT só é criado se ainda não existir. Assim, um undeploy sem `delete_data` mantém os dados e os tokens (teste 4), e um undeploy com `delete_data=true` apaga PVCs, Secret e StorageClass, o que torna o token antigo inválido (teste 5, 401).
- **StorageClass própria:** o `checkpoint.sh` corre `kubectl delete sc --all` antes dos testes, por isso o deploy cria a sua própria StorageClass em vez de depender da do GKE.
- **Undeploy:** apaga Services e Deployments com `propagationPolicy: Foreground` (espera que os pods terminem e larguem os discos). Sem o Service, o IP deixa de responder (teste 3, `-1`).

## 1. Google Cloud (uma vez)

No projeto `ascn-514915` (ou noutro; muda `gcp_project` em `inventory/gcp.yml`):

1. Faturação ligada ao cupão.
2. APIs ativas: **Kubernetes Engine API** e **Compute Engine API**.
3. Credenciais, uma de duas:
   - **Chave da conta de serviço** (se a organização deixar criar): guarda o JSON em
     `~/.ascn-gcp/key.json` **no teu PC** (fora do repositório). A VM monta essa pasta em `/home/vagrant/gcp`.
   - **Sem chave** (a política `iam.disableServiceAccountKeyCreation` da UMinho bloqueia as chaves):
     não faças nada aqui; usas o teu login do gcloud dentro da VM (passo 3).

## 2. Levantar a VM

```bash
cd checkpoint_2/vagrant
vagrant up
vagrant ssh
```

A VM usa a box `00/ubuntu-24.04-amd.box`, instala o Ansible 9.2.0 com o venv `/home/vagrant/.checkpoints`
(igual à VM dos docentes), o gcloud, o kubectl e o `gke-gcloud-auth-plugin`, e copia o `checkpoint.sh` e a
codebase original para `~`. Este projeto aparece em `~/tp` e o que mudares de um lado vê-se do outro.

Se criares `~/.ascn-gcp` depois do primeiro `vagrant up`, faz `vagrant reload`.

## 3. Autenticar o gcloud (dentro da VM)

```bash
gcloud auth login --no-launch-browser
gcloud config set project ascn-514915
```

**Sem chave JSON**, também:

```bash
gcloud auth application-default login --no-launch-browser
gcloud auth application-default set-quota-project ascn-514915
```

O atalho `tp-play` deteta que `/home/vagrant/gcp/key.json` não existe e acrescenta
`-e gcp_auth_kind=application` sozinho. O inventário fica com `serviceaccount`, como os docentes pedem.

## 4. Criar o cluster, fazer o deploy e testar

```bash
tp-play gke-cluster-create.yml        # ~5-10 min
kubectl get nodes                     # nós em Ready

tp-play warracker-deploy.yml          # no fim mostra http://<IP>:80
kubectl get pods,svc,pvc
```

`tp-play X.yml` é o mesmo que `cd ~/tp && ansible-playbook -i inventory/gcp.yml X.yml -e ansible_python_interpreter=/home/vagrant/.checkpoints/bin/python3`.

Testes do Checkpoint 2 (tarefas 1-3), tal como os docentes os correm:

```bash
tp-play warracker-undeploy.yml -e delete_data=true   # começar limpo (o teste regista o adminX)
tp-play test-all.yml --skip-tags test4,test5
```

Teste completo (tarefas 1-5, entrega final) com o script dos docentes:

```bash
cd ~ && ./checkpoint.sh -i /home/vagrant/tp -o /home/vagrant/results -c 3
cat ~/results/checkpoint3.log
```

O `checkpoint.sh` apaga tudo o que houver no cluster (exceto namespaces do sistema) antes e depois dos testes.
Com `-c 2` corre só as tarefas 1-3.

## 5. No fim de cada sessão (poupar créditos)

```bash
tp-play warracker-undeploy.yml -e delete_data=true
tp-play gke-cluster-destroy.yml
```

Confirma na consola que não ficaram discos (Compute Engine → Discos) nem balanceadores de carga.

## Notas

- Os testes escrevem `app_admin_token` e `app_warranty_id` no `inventory/gcp.yml`; é esperado.
- Não há Ansible Vault. Se vier a ser usado, a password tem de ser `ascn2627`.
- Na avaliação os docentes usam o cluster e as credenciais deles (discussion #14). Não é preciso a flag `-a`.
