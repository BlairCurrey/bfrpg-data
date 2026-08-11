# bestiary-cli

A ~80-line, zero-dependency Node CLI that consumes the **published** dataset
from the jsDelivr CDN — deliberately not the local files, so running it
exercises the whole publish path (npm → CDN → consumer).

```sh
node bestiary.js goblin
node bestiary.js --book core --hd 4     # every 4 HD monster in the core rules
node bestiary.js dragon                 # list all dragons
```

Before the first npm publish (or to test a local build):

```sh
python3 -m http.server -d ../../dist &
BESTIARY_URL=http://localhost:8000/bestiary.json node bestiary.js goblin
```
