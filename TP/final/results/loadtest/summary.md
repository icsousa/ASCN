| Cenário | Utilizadores | Pedidos/s | Mediana (ms) | p95 (ms) | p99 (ms) | Falhas (%) | CPU app (m) | CPU BD (m) | Réplicas (máx.) |
|---|---|---|---|---|---|---|---|---|---|
| base | 10 | 5.9 | 270 | 510 | 1700 | 0.00 | 358 | 110 | 1 |
| base | 25 | 14.0 | 270 | 890 | 5000 | 0.00 | 353 | 300 | 1 |
| base | 50 | 25.4 | 280 | 1300 | 9000 | 0.00 | 589 | 465 | 1 |
| base | 100 | 33.1 | 550 | 5300 | 24000 | 0.41 | 772 | 402 | 1 |
| base | 150 | 25.8 | 1700 | 21000 | 31000 | 2.67 | 748 | 250 | 1 |
| ha | 10 | 6.2 | 200 | 420 | 880 | 0.00 | 485 | 74 | 3 |
| ha | 25 | 15.4 | 200 | 500 | 1300 | 0.00 | 438 | 163 | 3 |
| ha | 50 | 30.4 | 210 | 530 | 1200 | 0.00 | 622 | 340 | 3 |
| ha | 100 | 50.7 | 280 | 2000 | 4800 | 0.00 | 1155 | 733 | 3 |
| ha | 150 | 43.5 | 960 | 7200 | 12000 | 0.00 | 1175 | 759 | 3 |

## Latência p95 por endpoint (ms)


### base

| Endpoint | 10 utiliz. | 25 utiliz. | 50 utiliz. | 100 utiliz. | 150 utiliz. |
|---|---|---|---|---|---|
| DELETE /api/warranties/<id> [DELETE] | 180 | 680 | 960 | 2600 | 8000 |
| GET / (estático) | 280 | 530 | 300 | 310 | 420 |
| GET /api/secure-file [GET] | 240 | 340 | 820 | 3800 | 12000 |
| GET /api/statistics | 550 | 1000 | 1700 | 6300 | 22000 |
| GET /api/tags | 170 | 540 | 950 | 5200 | 20000 |
| GET /api/warranties [GET] | 480 | 1000 | 1400 | 5800 | 20000 |
| POST /api/auth/login | 3800 | 7500 | 14000 | 33000 | 32000 |
| POST /api/auth/register | - | - | - | 15000 | 32000 |
| POST /api/warranties [POST+pdf] | 580 | 620 | 1400 | 5700 | 15000 |
| POST /api/warranties [POST] | 220 | 730 | 1100 | 5900 | 19000 |

### ha

| Endpoint | 10 utiliz. | 25 utiliz. | 50 utiliz. | 100 utiliz. | 150 utiliz. |
|---|---|---|---|---|---|
| DELETE /api/warranties/<id> [DELETE] | 160 | 200 | 240 | 1900 | 8700 |
| GET / (estático) | 340 | 280 | 280 | 530 | 930 |
| GET /api/secure-file [GET] | 220 | 210 | 250 | 1600 | 8500 |
| GET /api/statistics | 260 | 340 | 650 | 3100 | 8500 |
| GET /api/tags | 210 | 200 | 200 | 1800 | 7000 |
| GET /api/warranties [GET] | 370 | 420 | 500 | 2500 | 8400 |
| POST /api/auth/login | 1400 | 4100 | 3400 | 5500 | 9500 |
| POST /api/warranties [POST+pdf] | 200 | 250 | 350 | 1800 | 8800 |
| POST /api/warranties [POST] | 180 | 260 | 260 | 1800 | 8200 |
