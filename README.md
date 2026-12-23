# Passerelle CAN → MQTT

**Français** · [English](README.en.md)

![Une mesure de vitesse passe de vcan0 à la file FIFO, puis à Mosquitto. L’abonné décode une vitesse de 50 km/h.](docs/assets/route-fr.gif)

Cette passerelle Linux écrite en C transforme les **trames du bus CAN classique en messages MQTT**. Si le courtier se déconnecte, elle continue à lire le bus, stocke les trames dans une file de taille fixe et compte celles qu’elle doit écarter.

[Démonstration](#rejouer-cinq-trames) · [Architecture](#architecture-de-la-passerelle) · [Mesures](#saturation-de-la-file) · [Article scientifique (10 pages)](docs/paper/router.pdf) · [Intégration continue](https://github.com/moadabdou/CAN_MQTT_ROUTER/actions/workflows/ci.yml)

## Rejouer cinq trames

La démonstration utilise un bus CAN virtuel. Aucun adaptateur physique n’est nécessaire. Il faut Linux avec SocketCAN, le module noyau `vcan`, Git, Make, Python 3, iproute2, kmod et Docker Engine avec Compose. Le [guide d’installation](docs/OPERATIONS.md) couvre la compilation native et le dépannage des modules.

**Terminal 1 — Démarrer la passerelle et écouter les messages**

La commande `make check` utilise `sudo` pour créer une interface temporaire, y tester la transmission de trames, puis la supprimer.

```sh
git clone https://github.com/moadabdou/CAN_MQTT_ROUTER.git
cd CAN_MQTT_ROUTER
make check
make up
docker compose exec broker \
  mosquitto_sub -h localhost \
  -t 'can/#' -q 2 -v
```

Attendez le message `can/gateway/status online` avant d’émettre. L’abonné s’exécute dans le conteneur du courtier. La démonstration autorise les connexions anonymes sur son réseau privé et n’expose pas le port 1883 sur l’hôte.

**Terminal 2 — Rejouer la trace**

Depuis le même répertoire, lancez la [trace de cinq trames](simulator/traces/demo.jsonl).

```sh
docker compose --profile demo \
  run --rm simulator replay \
  --trace simulator/traces/demo.jsonl
```

Parmi les cinq messages du premier terminal, vous retrouverez ces deux lignes.

```text
can/100/data {"id":"100","extended":false,"dlc":2,"data":"1388"}
can/001ABCDE/data {"id":"001ABCDE","extended":true,"dlc":8,"data":"00010203040506FF"}
```

**D’où viennent les 50 km/h ?** La première trame contient les octets `13 88`. D’après le [fichier DBC du véhicule](simulator/dbc/vehicle.dbc), le [consommateur](simulator/consumer.py) lit l’octet de poids fort en premier, obtient l’entier 5 000, puis le multiplie par 0,01. La passerelle conserve les octets bruts. Pour changer de véhicule, on peut donc adapter le décodeur sans toucher au code C.

Pour générer une minute de trafic, lancez `make demo`. Pour terminer, appuyez sur Ctrl+C dans le terminal de l’abonné, puis exécutez `make down` pour supprimer les conteneurs de démonstration et leurs volumes.

## Architecture de la passerelle

![Le fil de réception alimente la file circulaire. Le fil principal publie vers Mosquitto. Le fil réseau met à jour les compteurs que consultent le journal et l’exportateur HTTP.](docs/assets/architecture-fr.svg)

1. **Réception.** Le [récepteur SocketCAN](gateway/src/can_receiver.c) horodate les trames valides avec une horloge monotone. Les identifiants standard et étendus occupent respectivement trois et huit chiffres hexadécimaux en majuscules. Le CAN classique transporte de 0 à 8 octets. Les requêtes distantes (RTR), les erreurs et les trames invalides ont des compteurs distincts.
2. **Mise en file.** La [file circulaire](gateway/src/buffer.c) contient 1 024 places par défaut. La réception continue pendant les échanges MQTT. Quand la file est pleine, elle refuse les nouvelles trames, sauf si la politique de priorité autorise un remplacement.
3. **Publication.** La [boucle principale](gateway/src/main.c) libère le verrou de la file avant d’appeler libmosquitto. Elle suit jusqu’à 32 publications simultanées, messages de statut compris. Le fil réseau traite les rappels et espace les tentatives de reconnexion de 1 à 30 secondes.
4. **Supervision.** Le [journal asynchrone](gateway/src/logger.c) écrit un relevé JSON par seconde. L’[exportateur HTTP](gateway/src/metrics_http.c) fournit les mêmes compteurs à Prometheus.

### Quand une publication est-elle terminée ?

La passerelle publie les données sur le sujet `can/{id}/data` sans activer la rétention. Par défaut, l’identifiant CAN détermine la qualité de service (QoS). La mesure de latence commence à la réception et s’arrête à l’événement indiqué ci-dessous.

| Classe et ID CAN | QoS | Fin de la mesure |
| --- | ---: | --- |
| Critique · `000–0FF` | 2 | Réception de PUBCOMP |
| Importante · `100–3FF` | 1 | Réception de PUBACK |
| Normale · au-delà de `3FF` | 0 | Fin de l’envoi local |

Un acquittement du courtier ne précise pas quand l’abonné a traité la mesure. Le niveau QoS 1 peut produire des doublons. Les différents échanges d’acquittements peuvent aussi modifier l’ordre de réception chez l’abonné.

Seul le sujet `can/gateway/status` conserve le dernier statut pour les nouveaux abonnés. Si la connexion est rompue brutalement, le courtier publie le testament MQTT `offline`. Lors d’un arrêt normal, la passerelle dispose par défaut de cinq secondes au total pour vider la file et confirmer le statut `offline`. La file réside en mémoire vive.

## Que reste-t-il après une panne ?

Dans le [test de suspension du courtier](tests/integration/test_gateway.py), 200 trames arrivent alors que le courtier ne peut plus envoyer d’acquittements. Pour observer la saturation, le test réduit la file à huit places.

| Pendant la suspension | Après la reprise |
| --- | --- |
| 32 publications en cours et 8 trames en file | 40 publications terminées |
| 160 trames refusées | 160 trames perdues |
| 0 publication terminée | 0 trame en attente |

À la reprise, l’abonné reçoit les 40 premiers numéros de séquence. Augmenter la QoS ne permet pas de récupérer les 160 trames refusées. L’[égalité de conservation](docs/adr/001-concurrency-and-accounting.md) permet de repérer ces pertes dès la suspension.

```text
received = completed + dropped
         + queue + local_pending
         + inflight
```

Ces noms correspondent aux champs du journal JSON. Une trame perdue dans le noyau n’entre jamais dans `received`. Comparez ce compteur au nombre de trames injectées et consultez `kernel_dropped`. Si `log_dropped` augmente, c’est le journal qui a écarté des enregistrements.

### Comment protéger une alarme lorsque la file est pleine ?

![La trame critique 04 évince la trame normale 01. Les trames 02 et 03 gardent leur ordre. La nouvelle trame normale 05 est refusée.](docs/assets/priority-fr.gif)

Lancez `OVERFLOW_POLICY=priority make up` pour activer l’[admission prioritaire](tests/integration/test_priority.py). Les numéros de l’animation représentent les valeurs de séquence contenues dans les trames.

La passerelle cherche la classe la moins prioritaire présente dans la file. Si la nouvelle trame est strictement plus prioritaire, elle évince la plus ancienne de cette classe et prend place en fin de file. Sinon, la passerelle refuse la nouvelle arrivée.

Cette politique détermine **quelles trames sont conservées**. Les autres gardent leur ordre d’arrivée (FIFO). Plus la file pleine est grande, plus la recherche et le décalage des trames peuvent prendre de temps. Le compteur `priority_evicted` distingue les évictions des autres pertes en file.

## Saturation de la file

Lors du test de livraison, l’abonné a reçu **10 000 numéros de séquence distincts à 1 000 trames/s**. Dans une campagne séparée couvrant [neuf combinaisons de quotas CPU et mémoire](docs/validation/2026-12-10-v2.md), la passerelle a terminé les 90 000 publications. La file a occupé au maximum 14 places.

Pour trouver la limite du banc, nous avons ensuite réalisé 27 essais courts **sans abonné applicatif**. Le graphique présente les quatre débits les plus élevés.

![Aucune perte à 80 000 trames par seconde. La file se remplit à 100 000. Aux débits supérieurs, le nombre médian de publications terminées se stabilise autour de 97 000 par seconde.](docs/assets/load-fr.svg)

Dans cette première campagne, les trois essais à 80 000 trames/s se sont déroulés sans perte. À 100 000 trames/s, la file a atteint ses 1 024 places et rejeté entre 0,79 et 2,05 % des arrivées. À 200 000 trames/s, elle en a rejeté plus de la moitié. Le calcul inclut les publications terminées après la fin de l’injection, ce qui peut surestimer le débit soutenu.

**Le résultat est-il reproductible ?** Nous avons réalisé [15 essais supplémentaires](docs/paper/boundary.jsonl) entre 80 000 et 100 000 trames/s. Sur les deux campagnes, cinq des six essais à 80 000 trames/s se sont déroulés sans perte. Le sixième a perdu 2,48 % des trames. À 100 000 trames/s, les six essais ont perdu entre 0,79 et 11,29 % des trames. La [figure 3 de l’article](docs/paper/router.pdf) présente les résultats par essai.

Ces résultats décrivent un bus CAN virtuel sous Linux sur un hôte x86-64. L’arbitrage sur bus physique, les défauts électriques et le respect d’échéances strictes restent à vérifier. [Consulter les données et reproduire les mesures](docs/paper/README.md).

## Observer la reprise dans Grafana

```sh
make monitor-up
make simulator-run \
  SIMULATOR_COUNT=30000 \
  SIMULATOR_RATE=1000
```

Ouvrez les tableaux de bord **Overview** et **Resilience** dans [Grafana](http://localhost:13000), ou consultez les métriques dans [Prometheus](http://localhost:19090). Les deux services sont accessibles uniquement depuis la machine locale.

[![Grafana après la reconnexion. La passerelle est en ligne, la file s’est vidée et les pertes de la panne restent visibles.](docs/assets/grafana-overview-recovered.png)](docs/assets/grafana-overview-recovered.png)

[Voir la capture pendant la panne](docs/assets/grafana-resilience-outage.png) · [Consulter le test de supervision](scripts/test-monitoring.sh)

**Pourquoi une passerelle en ligne affiche-t-elle 52,2 % de pertes ?** Cette capture provient d’un test isolé au cours duquel le courtier a été arrêté. La file s’est vidée après la reconnexion, mais le calcul du taux de perte inclut toujours les trames écartées pendant la panne.

Sans paramètres, `make simulator-run` génère dix minutes de trafic. Utilisez `make simulator-stop` pour interrompre la simulation proprement ou `make simulator-kill` pour envoyer SIGKILL au seul simulateur. La commande `make monitor-down` supprime les services et leurs volumes.

## Tester et faire évoluer le projet

| Objectif | Commandes et documentation |
| --- | --- |
| Régler la capacité, la QoS ou l’identifiant MQTT | [Configuration et dépannage](docs/OPERATIONS.md#runtime-configuration) |
| Tester le code natif, Compose et la supervision | [Préparation de l’environnement](docs/CONTRIBUTING.md) · `make test` |
| Vérifier la reprise et la charge nominale | `make resilience` · `make benchmark` · [Mesures natives](docs/validation/2026-12-10-native.md) |
| Limiter les ressources du conteneur | `make container-test` · `make resource-profiles` |
| Relier chaque exigence à ses tests | [Cahier des charges](docs/CAN_MQTT_Exigences_et_Conception_v2.pdf) · [Validation](docs/VALIDATION.md) · [Bilan](docs/ACCEPTANCE.md) |
| Comprendre les choix d’architecture | [Concurrence](docs/adr/001-concurrency-and-accounting.md) · [Isolation](docs/adr/002-container-network-and-dependencies.md) · [Livraison MQTT](docs/adr/003-mqtt-delivery-and-shutdown.md) |
| Suivre le développement | [Plan](docs/DEVELOPMENT_PLAN.md) · [Journal](docs/DEVELOPMENT_LOG.md) · [État du projet](docs/progress/STATE.md) |

---

<img src="docs/assets/institutions.png" width="260" alt="Université Abdelmalek Essaâdi et ENSA Al Hoceïma">

**Équipe 06 · ENSA Al Hoceïma · Université Abdelmalek Essaâdi**

**Ayoub EL HILALI** · **Ibrahim El Bouabdellaoui** · **Moad El Abdellaoui**

Systèmes embarqués et temps réel, GI-GL S5, 2026–2027. Sous la direction du **Pr Nabil Kannouf**.

[Article scientifique](docs/paper/router.pdf) · [Source LaTeX](docs/paper/router.tex) · [Données expérimentales](docs/paper/)
