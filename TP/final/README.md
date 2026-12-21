# 2627-g048-s1

Instalação, configuração, monitorização e avaliação automáticas do [Warracker](https://github.com/sassanix/warracker)
no Google Kubernetes Engine (GKE) com Ansible.

## Estrutura

```
checkpoint_1/                # relatório do Checkpoint 1
relatorio/                   # relatório final (LaTeX) e figuras dos testes
gke-cluster-create.yml       # cria o cluster GKE (fornecido pelos docentes)
gke-cluster-destroy.yml      # elimina o cluster GKE (fornecido pelos docentes)
warracker-deploy.yml         # instala o Warracker (base, ou otimizada com -e warracker_ha=true)
warracker-undeploy.yml       # pára o Warracker; com -e delete_data=true apaga também os dados
warracker-monitoring.yml     # Tarefa 2: dashboard no Cloud Monitoring + uptime check
warracker-loadtest.yml       # Tarefa 2: testes de carga (Locust) com vários números de clientes
warracker-failover.yml       # Tarefa 2: teste de resiliência (falha de uma réplica sob carga)
test-all.yml                 # testes automáticos (fornecido pelos docentes)
inventory/gcp.yml            # variáveis do GCP e dos testes; app_ip/app_port são escritos pelo deploy
group_vars/all.yml           # variáveis da aplicação, da otimização, da monitorização
roles/
  gke_cluster_create/  gke_cluster_destroy/  test_warracker/   # fornecidos pelos docentes
  storage/                   # StorageClass própria (warracker-sc, disco pd-balanced)
  postgres/                  # Secret, PVC, Deployment e Service (ClusterIP) da base de dados
  warracker/                 # PVC dos uploads, Deployment, Service (LoadBalancer); no modo HA:
                             #   servidor NFS, PV/PVC ReadWriteMany, HPA e PodDisruptionBudget
  monitoring/                # dashboard (API do Cloud Monitoring) e uptime check ao /api/health
  loadtest/                  # locustfile, amostragem do cluster, gráficos e tabela-resumo
results/                     # resultados dos testes (CSV, HTML do Locust, PNG, summary.md)
vagrant/Vagrantfile          # VM de controlo opcional (Ansible, gcloud, kubectl)
```

## Arquitetura no Kubernetes

| Componente | Instalação base | Instalação otimizada (`warracker_ha=true`) |
|---|---|---|
| PostgreSQL 15 | Deployment (1), Service `ClusterIP`, PVC 10Gi | igual |
| Warracker 1.0.7 (Nginx + Gunicorn) | Deployment com 1 réplica, `Recreate` | 2 a 5 réplicas (HPA, 70% do CPU pedido), `RollingUpdate`, antiafinidade entre nós, PDB `minAvailable: 1` |
| Uploads | PVC 10Gi RWO montado no pod do Warracker | o mesmo disco, exportado por um servidor NFS no cluster e montado por todas as réplicas (PV/PVC RWX) |
| Acesso externo | Service `LoadBalancer` :80 | igual (balanceia entre as réplicas) |
| Segredos | Secret `warracker-secrets` (password da BD e `SECRET_KEY`) | igual: todas as réplicas validam os mesmos JWT |

- O deploy só cria o Secret se ele ainda não existir. Depois de um undeploy sem `delete_data`, a base de dados, os uploads e os tokens continuam válidos, nos dois modos.
- No fim do deploy, o IP público e a porta são gravados em `inventory/gcp.yml` (`app_ip`, `app_port`).
- No modo HA, o Deployment nasce com 1 réplica (só ela aplica as migrações da BD) e é o HPA que a seguir sobe para 2 ou mais.
- Mudar de modo: `warracker-undeploy.yml` (sem `delete_data`, os dados mantêm-se) e depois `warracker-deploy.yml` no outro modo.

## Utilização

Requisitos: Ansible 9.2.0, Google Cloud CLI com `kubectl` e `gke-gcloud-auth-plugin`, e um venv Python com `kubernetes`, `requests` e `google-auth`.
Os testes de carga instalam sozinhos o Locust e o matplotlib num venv (`~/.venvs/locust`); precisam de `python3-venv`.
Em `inventory/gcp.yml`, preencher `gcp_project` e `gcp_cred_file`. A chave JSON da conta de serviço **não** deve ser colocada no repositório.

```bash
ansible-playbook -i inventory/gcp.yml gke-cluster-create.yml
ansible-playbook -i inventory/gcp.yml warracker-deploy.yml                     # instalação base
ansible-playbook -i inventory/gcp.yml warracker-deploy.yml -e warracker_ha=true   # instalação otimizada
ansible-playbook -i inventory/gcp.yml warracker-monitoring.yml
ansible-playbook -i inventory/gcp.yml test-all.yml
ansible-playbook -i inventory/gcp.yml warracker-undeploy.yml                     # mantém os dados
ansible-playbook -i inventory/gcp.yml warracker-undeploy.yml -e delete_data=true # apaga os dados
ansible-playbook -i inventory/gcp.yml gke-cluster-destroy.yml
```

Na VM de testes dos docentes, acrescentar `-e ansible_python_interpreter=/home/vagrant/.checkpoints/bin/python3`.

Sem chave de conta de serviço (por exemplo, quando a organização bloqueia a criação de chaves), é possível autenticar com
`gcloud auth application-default login` e acrescentar `-e gcp_auth_kind=application -e '{"gcp_cred_file": null}'` aos comandos do cluster.

### Tarefa 2: avaliação experimental

```bash
# 1. Instalação base
ansible-playbook -i inventory/gcp.yml warracker-deploy.yml
ansible-playbook -i inventory/gcp.yml warracker-loadtest.yml          # results/loadtest/base/
ansible-playbook -i inventory/gcp.yml warracker-failover.yml          # results/failover/base_*

# 2. Instalação otimizada (os dados mantêm-se)
ansible-playbook -i inventory/gcp.yml warracker-undeploy.yml
ansible-playbook -i inventory/gcp.yml warracker-deploy.yml -e warracker_ha=true
ansible-playbook -i inventory/gcp.yml warracker-loadtest.yml -e warracker_ha=true
ansible-playbook -i inventory/gcp.yml warracker-failover.yml -e warracker_ha=true
```

- Cada nível de carga (por omissão 10, 25, 50, 100 e 150 utilizadores, 3 minutos cada) guarda os CSV e o relatório HTML do Locust e uma amostra do CPU/memória dos pods (`kubectl top`) a cada 10 s.
- No fim, `results/loadtest/` fica com os gráficos (débito, latência p50/p95, falhas, CPU da aplicação e da BD) com todos os cenários sobrepostos, e com um `summary.md`.
- Opções úteis: `-e '{"loadtest_users": [10, 50]}'`, `-e loadtest_duration=120`, `-e loadtest_label=base-performance -e warracker_memory_mode=performance` (comparar com 4 workers por pod).
- O utilizador típico (`roles/loadtest/files/locustfile.py`) abre a página, lista garantias, vê estatísticas e tags, cria garantias (metade com fatura em PDF), descarrega faturas, apaga as garantias antigas e volta a fazer login. As contas são criadas antes das medições.
- A monitorização fica no dashboard "Warracker - Grupo 48" do Cloud Monitoring: CPU por réplica e face ao pedido, número de réplicas, memória por pod, CPU do PostgreSQL, rede, CPU dos nós, I/O de disco, reinícios e latência do uptime check.

Não é usado Ansible Vault.
