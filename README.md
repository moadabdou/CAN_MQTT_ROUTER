# Passerelle CAN → MQTT

Sur le bus CAN, la vitesse du véhicule tient dans deux octets, `13 88`. Un abonné MQTT peut les lire à distance sur `can/100/data` et en déduire **50 km/h**. Cette passerelle en C11 réalise le transfert sous Linux, même si le bus et le courtier avancent à des rythmes différents.

Le dépôt comprend la passerelle, un simulateur de véhicule, un décodeur Python et deux tableaux de bord Grafana. La démonstration fonctionne sur un bus virtuel, sans matériel CAN.

[Installation](#installation) · [Supervision](#supervision) · [Messages](#messages-mqtt) · [Pannes](#gestion-des-pannes) · [Diagnostic](#diagnostic) · [Performances](#performances) · [Article](docs/paper/router.pdf) · [English](README.en.md)

## Architecture

<picture>
  <source media="(max-width: 620px)" srcset="docs/assets/architecture-fr-mobile.svg">
  <img src="docs/assets/architecture-fr.svg" width="100%" alt="SocketCAN alimente la file de réception. Le fil principal publie vers Mosquitto. Le fil réseau traite les acquittements. Le journal et Prometheus lisent les mêmes compteurs.">
</picture>

1. **Réception.** Le [récepteur SocketCAN](gateway/src/can_receiver.c) lit les trames CAN classiques. Il distingue les données des requêtes distantes (RTR), des erreurs et des trames invalides. La passerelle ne prend pas en charge CAN FD.
2. **Mise en file.** Le fil de réception dépose les données dans une [file circulaire](gateway/src/buffer.c) de **1 024 places**. Le fil principal retire une trame et libère le verrou avant d’appeler MQTT. La lecture du bus peut donc continuer pendant l’envoi.
3. **Publication.** La [boucle principale](gateway/src/main.c) confie les messages à libmosquitto, dans la limite de **32 publications en cours**, statut compris. Un fil réseau traite les acquittements et rétablit la connexion.

Le [journal](gateway/src/logger.c) et le [serveur de métriques](gateway/src/metrics_http.c) travaillent séparément. Une sortie de terminal bloquée ou un client HTTP lent laisse ainsi le fil de réception disponible.

## Installation

La démonstration utilise `vcan0` et fonctionne sans adaptateur CAN. Elle nécessite Linux avec SocketCAN et le module `vcan`, Git, Make, Python 3, iproute2, kmod et Docker Engine avec Compose.

```sh
git clone https://github.com/moadabdou/CAN_MQTT_ROUTER.git
cd CAN_MQTT_ROUTER
make check
make up
```

`make check` utilise `sudo` pour tester une interface temporaire, puis la supprime. `make up` démarre le bus virtuel, Mosquitto et la passerelle. Le courtier accepte les connexions anonymes sur le réseau privé de la démo. Compose ne publie pas le port 1883 sur l’hôte.

### Rejouer cinq trames

**Terminal 1.** Abonnez-vous aux sujets CAN depuis le conteneur du courtier.

```sh
docker compose exec broker \
  mosquitto_sub -h localhost \
  -t 'can/#' -q 2 -v
```

Attendez `can/gateway/status online`.

**Terminal 2.** Depuis le même répertoire, rejouez les cinq trames de la [trace fournie](simulator/traces/demo.jsonl).

```sh
docker compose --profile demo \
  run --rm simulator replay \
  --trace simulator/traces/demo.jsonl
```

Voici le premier message de données et le dernier, dont l’identifiant est étendu.

```text
can/100/data {"id":"100","extended":false,"dlc":2,"data":"1388"}
can/001ABCDE/data {"id":"001ABCDE","extended":true,"dlc":8,"data":"00010203040506FF"}
```

Pour observer un trafic continu pendant une minute, lancez `make demo`. Quittez l’abonné avec Ctrl+C. Vous pouvez poursuivre avec Grafana ou arrêter la démo et supprimer ses volumes avec `make down`.

## Supervision

Lancez la supervision, puis injectez 30 000 trames en une trentaine de secondes.

```sh
make monitor-up
make simulator-run \
  SIMULATOR_COUNT=30000 \
  SIMULATOR_RATE=1000
```

Dans [Grafana](http://localhost:13000), ouvrez **Overview**. Suivez d’abord le débit par niveau de QoS, puis l’occupation de la file. Tant que le courtier suit le rythme du bus, la file reste proche de zéro. [Prometheus](http://localhost:19090) donne accès aux séries de mesures. Les deux interfaces sont locales.

### Suivre la reconnexion

La capture ci-dessous provient d’un essai avec interruption de Mosquitto. Dans **Queue occupancy**, à gauche, la file monte jusqu’à sa limite, puis se vide. Au même moment, le débit de publication remonte.

![Grafana Overview après reconnexion. La passerelle est en ligne, la file est vide et la perte cumulée atteint 52,2 %.](docs/assets/grafana-overview-recovered.png)

**Pourquoi 52,2 % de pertes alors que le statut indique ONLINE ?** Le statut décrit la connexion actuelle. Le taux de perte porte sur tout l’essai. Sur environ 26 400 trames reçues, 12 600 publications ont abouti. La reconnexion permet de vider la file, sans récupérer les trames déjà refusées.

<details>
<summary>Voir le tableau Resilience pendant cette panne</summary>

![Grafana Resilience pendant la panne. La file atteint environ 1 024 trames et le noyau ne signale aucune perte.](docs/assets/grafana-resilience-outage.png)

La file atteint sa capacité de 1 024 trames. **Observed kernel losses** reste à zéro, tandis que **FIFO overflow and abandonment** augmente. Les pertes observées se situent donc dans la passerelle. **CONSISTENT** indique que les compteurs concordent, y compris pour les trames perdues.

</details>

Sans paramètres, `make simulator-run` génère dix minutes de trafic. Pour l’interrompre, utilisez `make simulator-stop`. La commande `make monitor-down` supprime la pile de supervision, la démo et leurs volumes.

## Messages MQTT

La passerelle publie les données de chaque trame sur `can/{id}/data`. L’identifiant s’écrit sur trois chiffres hexadécimaux en format standard et huit en format étendu. Le champ `dlc` indique le nombre d’octets utiles, de 0 à 8.

Pour la trame `100`, le [décodeur](simulator/consumer.py) lit `13 88` comme l’entier 5 000. Le facteur 0,01 du [fichier DBC](simulator/dbc/vehicle.dbc) donne **50 km/h**. La passerelle transmet les octets bruts et laisse le choix des unités à l’abonné.

| ID | Octets | Signal |
| --- | --- | --- |
| `100` | `13 88` | Vitesse de 50 km/h |
| `200` | `09 C4` | Température de 25 °C |
| `300` | `30 D4` | Tension de 12,5 V |
| `010` | `01` | Alarme active |
| `001ABCDE` | `00 01 02 03 04 05 06 FF` | Trame étendue sans signal DBC |

### Priorité et qualité de service

La [configuration](gateway/src/config.c) associe une classe à chaque plage d’identifiants. Elle détermine le niveau de qualité de service MQTT (QoS) et donc le moment où la passerelle considère la publication comme terminée.

| Classe et identifiant | QoS | Fin de la mesure de latence |
| --- | ---: | --- |
| Critique · `000–0FF` | 2 | Réception de PUBCOMP |
| Importante · `100–3FF` | 1 | Réception de PUBACK |
| Normale · au-delà de `3FF` | 0 | Fin de l’envoi local |

La mesure commence à la lecture de la trame. Elle ne couvre pas le traitement chez l’abonné. La QoS 1 autorise les doublons. Seul le dernier statut sur `can/gateway/status` est conservé pour les nouveaux abonnés.

## Gestion des pannes

### Courtier hors ligne

Pour suivre chaque trame, cet essai réduit la file de 1 024 à huit places. La passerelle publie cinq trames avant l’arrêt de Mosquitto. Le simulateur en émet douze de plus pendant la panne. La file en refuse quatre. Après reconnexion, le compteur des publications terminées passe de 5 à 13.

![Enregistrement du terminal. Pendant la panne, la file atteint huit trames. Elle se vide après reconnexion et le compteur de pertes reste à quatre.](docs/assets/recovery.gif)

[Enregistrement brut](docs/assets/recovery.cast) · [Script de démonstration](scripts/demo-recovery.py)

Pour reproduire l’essai, lancez ces commandes à la racine du dépôt. Le script crée un projet Compose isolé et le supprime à la fin.

```sh
docker compose --profile demo build
python3 scripts/demo-recovery.py
```

### Courtier connecté, mais bloqué

Un [second essai](tests/integration/test_gateway.py) suspend Mosquitto sans fermer la connexion. La passerelle envoie encore des messages QoS 1 jusqu’à épuisement des places réservées aux publications en cours. Sur 200 trames, **32 attendent un acquittement, 8 restent dans la file et 160 sont refusées**. À la reprise, le test vérifie que l’abonné reçoit les 40 premières dans l’ordre.

### Choix des trames à conserver

Par défaut, une file pleine refuse toute nouvelle trame. Avec `OVERFLOW_POLICY=priority make up`, une alarme peut évincer la plus ancienne trame de la classe la moins prioritaire. Les trames restantes gardent leur ordre.

![La trame critique 04 évince 01 et rejoint la file après 02 et 03. La trame normale 05 est refusée.](docs/assets/priority-fr.gif)

Les numéros représentent les valeurs de séquence. Le [test de priorité](tests/integration/test_priority.py) vérifie que l’abonné reçoit 02, 03 et 04.

La file réside en mémoire vive. Sur arrêt normal, la passerelle dispose de cinq secondes par défaut pour terminer les publications et confirmer `offline`. En cas de rupture imprévue, le courtier publie le testament MQTT `offline`.

## Diagnostic

Exécutez `docker compose logs -f gateway` pour lire les compteurs JSON émis chaque seconde. La passerelle vérifie cette égalité pour les trames de données à chaque relevé.

```text
received = completed + dropped
         + queue + local_pending
         + inflight
```

Dans l’enregistrement, juste avant la reconnexion, **17 = 5 + 4 + 8 + 0 + 0**. Une fois la file vide, **17 = 13 + 4 + 0 + 0 + 0**. Le champ `local_pending` représente la trame sortie de la file en attente de remise à libmosquitto. Dans le journal JSON, `inflight` exclut les messages de statut.

- Si `kernel_dropped` augmente, le noyau signale des pertes avant la lecture par la passerelle. Comparez aussi le nombre de trames injectées à `received`.
- Si `fifo_dropped` augmente, la file est pleine. Le compteur `priority_evicted` précise combien de trames ont cédé leur place.
- Si `log_dropped` augmente, le journal a perdu des enregistrements. Sa file de 64 places est indépendante de la file CAN.

<details>
<summary>Adapter les limites de la passerelle avec Docker Compose</summary>

- `BUFFER_CAPACITY=1024` — Places dans la file en mémoire
- `MAX_INFLIGHT=32` — Publications simultanées, de 1 à 32
- `OVERFLOW_POLICY=drop-newest` — Refus de la nouvelle trame ou éviction avec `priority`
- `DRAIN_TIMEOUT_MS=5000` — Délai maximal à l’arrêt en millisecondes

À 1 000 trames/s, une file vide de 1 024 places absorbe environ une seconde de trafic si la publication s’arrête complètement. Pour essayer une file plus petite avec priorité, lancez la commande suivante.

```sh
BUFFER_CAPACITY=64 \
  OVERFLOW_POLICY=priority make up
```

</details>

## Performances

Les deux premiers essais vérifient la livraison et le comportement sous quotas de ressources. Les deux derniers montrent la variabilité des pertes à forte charge.

| Essai sur CAN virtuel | Résultat |
| --- | --- |
| 1 000 trames/s avec abonné | 10 000 séquences distinctes reçues |
| 9 profils CPU et mémoire à 1 000 trames/s | 90 000 publications terminées, aucune perte |
| 80 000 trames/s sans abonné | 5 essais sans perte et 1 essai à 2,48 % de pertes |
| 100 000 trames/s sans abonné | 0,79 à 11,29 % de pertes sur 6 essais |

Les essais sans abonné font partie d’une campagne de 42 mesures de quatre secondes sur un hôte x86-64 partagé. Ces mesures ne permettent pas de garantir un débit soutenu sur un bus physique. Les [données et scripts](docs/paper/) permettent de reproduire les calculs.

Les [neuf profils](docs/validation/2026-12-10-v2.md) combinent 0,25, 0,5 ou 1 CPU avec 32, 64 ou 128 Mio de mémoire. La latence moyenne en QoS 2 varie de 0,201 à 0,260 ms selon le profil. Ces moyennes ne donnent pas de borne pour une trame individuelle.

## Tests

Après la [préparation de l’environnement](docs/CONTRIBUTING.md), lancez `make test` pour la suite complète ou choisissez un scénario.

- `make resilience` — pannes et reconnexions
- `make benchmark` — 10 000 trames à 1 000 trames/s
- `make resource-profiles` — neuf combinaisons de quotas CPU et mémoire
- `make monitor-test` — collecte Prometheus et vérification des tableaux Grafana dans Chromium

## Documentation

- [Configuration, compilation native et dépannage](docs/OPERATIONS.md)
- [Concurrence et compteurs](docs/adr/001-concurrency-and-accounting.md) · [Isolation réseau](docs/adr/002-container-network-and-dependencies.md) · [Livraison MQTT](docs/adr/003-mqtt-delivery-and-shutdown.md)
- [Cahier des charges](docs/CAN_MQTT_Exigences_et_Conception_v2.pdf) · [Exigences et tests](docs/VALIDATION.md) · [Résultats détaillés](docs/validation/2026-12-10-v2.md)
- [Article scientifique](docs/paper/router.pdf) · [Source LaTeX](docs/paper/router.tex) · [Intégration continue](https://github.com/moadabdou/CAN_MQTT_ROUTER/actions/workflows/ci.yml)

## Équipe

<img src="docs/assets/institutions.png" width="210" alt="Université Abdelmalek Essaâdi et ENSA Al Hoceïma">

**Ayoub EL HILALI, Ibrahim El Bouabdellaoui et Moad El Abdellaoui**<br>
Mini-projet 06 de Systèmes embarqués et temps réel, sous la direction du Pr Nabil Kannouf.<br>
ENSA Al Hoceïma · Université Abdelmalek Essaâdi · GI-GL S5 · 2026–2027
