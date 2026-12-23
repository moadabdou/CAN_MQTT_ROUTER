# Passerelle CAN → MQTT

Cette passerelle écrite en C11 lit les trames d’un bus CAN classique sous Linux et les publie sur un courtier MQTT. Une file circulaire absorbe les interruptions courtes. Si elle se remplit, la passerelle compte les trames perdues.

[Installation](#installation) · [Documentation](#documentation) · [Article scientifique](docs/paper/router.pdf) · [English](README.en.md)

## Architecture

<picture>
  <source media="(max-width: 620px)" srcset="docs/assets/architecture-fr-mobile.svg">
  <img src="docs/assets/architecture-fr.svg" width="100%" alt="SocketCAN alimente la file de réception. Le fil principal publie vers Mosquitto. Le fil réseau traite les acquittements. Le journal et Prometheus lisent les mêmes compteurs.">
</picture>

Le fil de réception continue à lire le bus pendant que le fil principal publie. Par défaut, la file contient **1 024 trames** et la passerelle suit **32 publications simultanées**, statut compris. Le fil réseau gère les acquittements et les reconnexions.

## Installation

La démonstration utilise `vcan0` et fonctionne sans adaptateur CAN. Elle nécessite Linux avec SocketCAN et le module `vcan`, Git, Make, Python 3, iproute2, kmod et Docker Engine avec Compose.

```sh
git clone https://github.com/moadabdou/CAN_MQTT_ROUTER.git
cd CAN_MQTT_ROUTER
make check
make up
```

`make check` utilise `sudo` pour tester une interface temporaire, puis la supprime. `make up` démarre le bus virtuel, Mosquitto et la passerelle. Le courtier accepte les connexions anonymes sur le réseau privé de la démo. Compose ne publie pas le port 1883 sur l’hôte.

## Utilisation

Dans un premier terminal, abonnez-vous aux sujets CAN depuis le conteneur du courtier.

```sh
docker compose exec broker \
  mosquitto_sub -h localhost \
  -t 'can/#' -q 2 -v
```

Attendez `can/gateway/status online`. Dans un second terminal, depuis le même répertoire, rejouez les cinq trames de la [trace fournie](simulator/traces/demo.jsonl).

```sh
docker compose --profile demo \
  run --rm simulator replay \
  --trace simulator/traces/demo.jsonl
```

Le premier terminal affiche notamment cette ligne.

```text
can/100/data {"id":"100","extended":false,"dlc":2,"data":"1388"}
```

Pour générer une minute de trafic, lancez `make demo`. Pour arrêter la démonstration, quittez l’abonné avec Ctrl+C, puis lancez `make down`. Cette commande supprime aussi les volumes de la démo.

## Format des messages

Chaque trame produit un message sur `can/{id}/data`. L’identifiant s’écrit sur trois chiffres hexadécimaux en format standard et huit en format étendu. Le champ `dlc` indique le nombre d’octets utiles, de 0 à 8.

Dans l’exemple, le [décodeur](simulator/consumer.py) lit `13 88` comme l’entier 5 000. Le facteur 0,01 du [fichier DBC](simulator/dbc/vehicle.dbc) donne **50 km/h**. La passerelle transmet les octets bruts et laisse le choix des unités à l’abonné.

| Classe et identifiant | QoS | Fin de la mesure de latence |
| --- | ---: | --- |
| Critique · `000–0FF` | 2 | Réception de PUBCOMP |
| Importante · `100–3FF` | 1 | Réception de PUBACK |
| Normale · au-delà de `3FF` | 0 | Fin de l’envoi local |

La mesure commence à la lecture de la trame. Elle ne couvre pas le traitement chez l’abonné. La QoS 1 autorise les doublons. Seul le dernier statut sur `can/gateway/status` est conservé pour les nouveaux abonnés.

## Gestion des pannes

La passerelle publie cinq trames avant l’arrêt de Mosquitto. Le simulateur en émet douze de plus pendant la panne. La file, limitée à huit places pour cet essai, en refuse quatre. Après reconnexion, le compteur des publications terminées passe de 5 à 13.

![Enregistrement du terminal. Pendant la panne, la file atteint huit trames. Elle se vide après reconnexion et le compteur de pertes reste à quatre.](docs/assets/recovery.gif)

[Enregistrement brut](docs/assets/recovery.cast) · [Script de démonstration](scripts/demo-recovery.py)

Pour reproduire l’essai, lancez ces commandes à la racine du dépôt. Le script crée un projet Compose isolé et le supprime à la fin.

```sh
docker compose --profile demo build
python3 scripts/demo-recovery.py
```

Par défaut, une file pleine refuse toute nouvelle trame. Avec `OVERFLOW_POLICY=priority make up`, une alarme peut évincer la plus ancienne trame de la classe la moins prioritaire. Les trames restantes gardent leur ordre.

<details>
<summary>Exemple d’admission prioritaire sur trois places</summary>

![La trame critique 04 évince 01 et rejoint la file après 02 et 03. La trame normale 05 est refusée.](docs/assets/priority-fr.gif)

Les numéros représentent les valeurs de séquence. Le [test de priorité](tests/integration/test_priority.py) vérifie que l’abonné reçoit 02, 03 et 04.

</details>

La file réside en mémoire vive. Sur arrêt normal, la passerelle dispose de cinq secondes par défaut pour terminer les publications et confirmer `offline`. En cas de rupture imprévue, le courtier publie le testament MQTT `offline`.

## Performances

| Essai sur CAN virtuel | Résultat |
| --- | --- |
| 1 000 trames/s avec abonné | 10 000 séquences distinctes reçues |
| 9 profils CPU et mémoire à 1 000 trames/s | 90 000 publications terminées, aucune perte |
| 80 000 trames/s sans abonné | 5 essais sans perte et 1 essai à 2,48 % de pertes |
| 100 000 trames/s sans abonné | 0,79 à 11,29 % de pertes sur 6 essais |

Les essais sans abonné font partie d’une campagne de 42 mesures de quatre secondes sur un hôte x86-64 partagé. Ces mesures ne permettent pas de garantir un débit soutenu sur un bus physique. Les [données et scripts](docs/paper/) permettent de reproduire les calculs.

## Supervision

```sh
make monitor-up
make simulator-run
```

[Grafana](http://localhost:13000) affiche le débit, la latence et l’occupation de la file. [Prometheus](http://localhost:19090) expose les mesures. Les deux interfaces sont locales.

[Capture pendant la panne](docs/assets/grafana-resilience-outage.png) · [Capture après reconnexion](docs/assets/grafana-overview-recovered.png)

Le simulateur tourne dix minutes par défaut. Utilisez `make simulator-stop` pour interrompre le trafic, puis `make monitor-down` pour supprimer les services et leurs volumes.

## Tests

Après la [préparation de l’environnement](docs/CONTRIBUTING.md), lancez `make test` pour la suite complète ou choisissez un scénario.

- `make resilience` — pannes et reconnexions
- `make benchmark` — 10 000 trames à 1 000 trames/s
- `make resource-profiles` — neuf combinaisons de quotas CPU et mémoire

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
