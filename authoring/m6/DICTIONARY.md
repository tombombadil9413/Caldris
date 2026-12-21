# Field dictionary for caldris.m6.1

The collection keys below are singular. Each holds an array of objects. Each ID link resolves within the same full edition. An asterisk permits any record type. Empty strings in the starter files are blanks for the author to fill.

## Edition

| Field | Required | Value |
|---|---|---|
| format | yes | caldris.m6.1 |
| world | yes | stable ID |
| revision | yes | integer 1 … 9007199254740991 |
| stage | yes | draft / reviewed |
| synthetic | yes | boolean |
| review | no | object |
| review.authorship | yes | object |
| review.authorship.by | yes | nonblank text |
| review.authorship.notes | yes | nonblank text |
| review.critical | yes | object |
| review.critical.by | yes | nonblank text |
| review.critical.notes | yes | nonblank text |
| concept | yes | nonblank text |
| tone | yes | nonblank text |
| technology | yes | nonblank text |
| magic | yes | nonblank text |
| contemporary | yes | nonblank text |
| overview | yes | nonblank text |
| clock | yes | ID linked to calendar |

## calendar

| Field | Required | Value |
|---|---|---|
| id | yes | stable ID |
| version | yes | integer 1 … 9007199254740991 |
| name | yes | nonblank text |
| anchor | no | civil instant at elapsed second zero |
| anchor.year | if anchored | integer year |
| anchor.month / day | if anchored | one-based month and day |
| anchor.second | if anchored | integer 0 … 86399 |
| weekdays | no | 1 … 100 distinct names |
| anchor.weekday | with weekdays | one-based index into weekdays |
| epoch_year | yes | integer -10000000 … 10000000 |
| day_seconds | yes | integer 86400 … 86400 |
| months | yes | list [1 … 10000] of object |
| months[].name | yes | nonblank text |
| months[].days | yes | integer 1 … 10000 |
| months[].season | yes | nonblank text |
| festivals | yes | list [0 … 10000] of object |
| festivals[].name | yes | nonblank text |
| festivals[].month | yes | integer 1 … 9007199254740991 |
| festivals[].day | yes | integer 1 … 9007199254740991 |

## layer

| Field | Required | Value |
|---|---|---|
| id | yes | stable ID |
| version | yes | integer 1 … 9007199254740991 |
| name | yes | nonblank text |
| unit | yes | m / km |
| origin | yes | nonblank text |
| axes | yes | east-north / east-south |
| anchor | no | ID linked to place |

## region

| Field | Required | Value |
|---|---|---|
| id | yes | stable ID |
| version | yes | integer 1 … 9007199254740991 |
| name | yes | nonblank text |
| layer | yes | ID linked to layer |
| parent | no | ID linked to region |
| geography | yes | nonblank text |
| climate | yes | nonblank text |
| resources | yes | list [0 … 10000] of nonblank text |
| boundary | yes | list [3 … 10000] of list [2 … 2] of integer -1000000000 … 1000000000 |
| danger | yes | secure / ordinary / dangerous / hostile / extreme / legendary |

## place

| Field | Required | Value |
|---|---|---|
| id | yes | stable ID |
| version | yes | integer 1 … 9007199254740991 |
| name | yes | nonblank text |
| category | no | settlement / district / building / room / site / wilderness / landmark / other |
| parent | no | place on same layer, no cycles or implicit traversal |
| public_description | no | text released through an explicit description fact |
| region | yes | ID linked to region |
| layer | yes | ID linked to layer |
| point | yes | list [2 … 2] of integer -1000000000 … 1000000000 |
| terrain | yes | nonblank text |
| description | yes | nonblank text |
| features | yes | list [0 … 10000] of nonblank text |
| resources | yes | list [0 … 10000] of nonblank text |

## route

| Field | Required | Value |
|---|---|---|
| id | yes | stable ID |
| version | yes | integer 1 … 9007199254740991 |
| name | yes | nonblank text |
| origin | yes | ID linked to place |
| destination | yes | ID linked to place |
| direction | yes | forward / both |
| distance_m | yes | integer 1 … 9007199254740991 |
| terrain | yes | road / open / forest / hills / swamp / mountains |
| modes | yes | list [1 … 10000] of walk / forced / horse / remount / wagon / river / sail |
| geometry | no | list [2 … 10000] of list [2 … 2] of integer -1000000000 … 1000000000 |
| conditions | yes | nonblank text |

## culture

| Field | Required | Value |
|---|---|---|
| id | yes | stable ID |
| version | yes | integer 1 … 9007199254740991 |
| name | yes | nonblank text |
| regions | yes | list [1 … 10000] of ID linked to region |
| customs | yes | nonblank text |
| languages | yes | list [1 … 10000] of nonblank text |
| ancestries | yes | list [0 … 10000] of stable ID |
| social_order | yes | nonblank text |
| tensions | yes | nonblank text |

## religion

| Field | Required | Value |
|---|---|---|
| id | yes | stable ID |
| version | yes | integer 1 … 9007199254740991 |
| name | yes | nonblank text |
| cultures | yes | list [1 … 10000] of ID linked to culture |
| beliefs | yes | nonblank text |
| institutions | yes | nonblank text |
| practices | yes | nonblank text |

## state

| Field | Required | Value |
|---|---|---|
| id | yes | stable ID |
| version | yes | integer 1 … 9007199254740991 |
| name | yes | nonblank text |
| seat | yes | ID linked to place |
| territory | yes | list [1 … 10000] of ID linked to region |
| cultures | yes | list [1 … 10000] of ID linked to culture |
| government | yes | nonblank text |
| law | yes | nonblank text |
| politics | yes | nonblank text |
| economy | yes | nonblank text |
| diplomacy | yes | nonblank text |

## era

| Field | Required | Value |
|---|---|---|
| id | yes | stable ID |
| version | yes | integer 1 … 9007199254740991 |
| name | yes | nonblank text |
| start | yes | integer -10000000 … 10000000 |
| end | yes | integer -10000000 … 10000000 |
| history | yes | nonblank text |

## history

| Field | Required | Value |
|---|---|---|
| id | yes | stable ID |
| version | yes | integer 1 … 9007199254740991 |
| name | yes | nonblank text |
| year | yes | integer -10000000 … 10000000 |
| era | yes | ID linked to era |
| participants | yes | list [0 … 10000] of ID linked to * |
| causes | yes | nonblank text |
| event | yes | nonblank text |
| consequences | yes | nonblank text |
| known_accounts | yes | list [0 … 10000] of nonblank text |

## trade

| Field | Required | Value |
|---|---|---|
| id | yes | stable ID |
| version | yes | integer 1 … 9007199254740991 |
| name | yes | nonblank text |
| routes | yes | list [1 … 10000] of ID linked to route |
| goods | yes | list [1 … 10000] of nonblank text |
| constraints | yes | nonblank text |

## faction

| Field | Required | Value |
|---|---|---|
| id | yes | stable ID |
| version | yes | integer 1 … 9007199254740991 |
| name | yes | nonblank text |
| seat | yes | ID linked to place |
| leadership | yes | nonblank text |
| territory | yes | list [0 … 10000] of ID linked to region |
| resources | yes | nonblank text |
| entry | yes | nonblank text |
| objectives | yes | nonblank text |
| divisions | yes | nonblank text |
| values | yes | nonblank text |
| policies | yes | nonblank text |
| allies | yes | list [0 … 10000] of ID linked to faction |
| rivals | yes | list [0 … 10000] of ID linked to faction |

## npc

| Field | Required | Value |
|---|---|---|
| id | yes | stable ID |
| version | yes | integer 1 … 9007199254740991 |
| name | yes | nonblank text |
| home | yes | ID linked to place |
| ancestry | yes | stable ID |
| age | yes | integer 0 … 9007199254740991 |
| occupation | yes | nonblank text |
| background | yes | nonblank text |
| personality | yes | nonblank text |
| voice | yes | nonblank text |
| motivations | yes | nonblank text |
| values | yes | nonblank text |
| capabilities | yes | nonblank text |
| routine | yes | nonblank text |
| secrets | yes | list [0 … 10000] of nonblank text |
| boundaries | yes | nonblank text |
| preferences | yes | nonblank text |
| commitments | yes | nonblank text |
| factions | yes | list [0 … 10000] of ID linked to faction |
| relationships | yes | list [0 … 10000] of object |
| relationships[].subject | yes | ID linked to npc |
| relationships[].basis | yes | nonblank text |
| knowledge | yes | list [0 … 10000] of object |
| knowledge[].fact | yes | nonblank text |
| knowledge[].source | yes | nonblank text |
| knowledge[].certainty | yes | firsthand / reported / rumored / inferred / unknown |

## quest

| Field | Required | Value |
|---|---|---|
| id | yes | stable ID |
| version | yes | integer 1 … 9007199254740991 |
| name | yes | nonblank text |
| tier | yes | integer 1 … 5 |
| tranche | yes | world / character / adaptive |
| driver | yes | world / character / emergent |
| category | yes | nonblank text |
| premise | yes | nonblank text |
| history | yes | nonblank text |
| truth | yes | nonblank text |
| themes | yes | list [1 … 10000] of nonblank text |
| stakes | yes | nonblank text |
| cast | yes | list [0 … 10000] of object |
| cast[].npc | yes | ID linked to npc |
| cast[].motive | yes | nonblank text |
| cast[].limits | yes | nonblank text |
| secrets | yes | list [0 … 10000] of nonblank text |
| clues | yes | list [0 … 10000] of object |
| clues[].id | yes | stable ID |
| clues[].revelation | yes | nonblank text |
| clues[].condition | yes | nonblank text |
| clues[].source | yes | ID linked to * |
| developments | yes | list [1 … 10000] of object |
| developments[].id | yes | stable ID |
| developments[].condition | yes | nonblank text |
| developments[].event | yes | nonblank text |
| developments[].consequences | yes | nonblank text |
| activation | yes | nonblank text |
| alternatives | yes | list [2 … 10000] of nonblank text |
| rewards | yes | list [0 … 10000] of nonblank text |
| endings | yes | list [2 … 10000] of object |
| endings[].id | yes | stable ID |
| endings[].outcome | yes | completed / partial / alternative / failed / abandoned / expired / superseded |
| endings[].condition | yes | nonblank text |
| endings[].consequences | yes | nonblank text |
| deadline | yes | object |
| deadline.kind | yes | none / fixed / flexible / conditional / immediate / relative |
| deadline.trigger | for launch unless none | absolute / acceptance / conditional |
| deadline.duration | relative only | positive seconds after acceptance |
| deadline.past | fixed only | reject / historical / adjudicate |
| deadline.at | no | integer 0 … 9007199254740991 |
| deadline.condition | no | nonblank text |
| deadline.ending | no | stable ID |
| dependencies | yes | list [0 … 10000] of object |
| dependencies[].quest | yes | ID linked to quest |
| dependencies[].ending | yes | stable ID |
| links | yes | list [0 … 10000] of ID linked to quest |
| locations | yes | list [0 … 10000] of ID linked to place |
| checkpoint | no | nonblank text |
| review | no | object |
| review.authorship | yes | object |
| review.authorship.by | yes | nonblank text |
| review.authorship.notes | yes | nonblank text |
| review.critical | yes | object |
| review.critical.by | yes | nonblank text |
| review.critical.notes | yes | nonblank text |

## milestone

| Field | Required | Value |
|---|---|---|
| id | yes | stable ID |
| version | yes | integer 1 … 9007199254740991 |
| name | yes | nonblank text |
| subject | yes | ID linked to * |
| at | yes | integer 0 … 9007199254740991 |
| condition | yes | nonblank text |
| development | yes | nonblank text |
| consequences | yes | nonblank text |
| scope | yes | ID linked to place |
| trigger | for launch | absolute / conditional |
| effect.kind | with trigger | feature / private / record |
| effect.feature | feature only | stable feature ID, excluding weather |
| effect.value | feature only | text up to 2,000 characters |
| after | no | up to 64 earlier or simultaneous absolute milestone IDs |
| past | no | reject / historical / adjudicate |

## Launch

| Field | Required | Value |
|---|---|---|
| edition | yes | installed revision |
| manifest | yes | SHA-256 returned by dm-manifest |
| origins | yes | nonempty list of pinned catalogue id and version pairs |
| review | yes | same authorship and critical pass structure as edition |
