# Shrine communities

A five-set diagram of the people who connect Brooklyn's jazz shrines. The shrines fall into five communities (worked out for the atlas, in `../linked-jazz-lljs-map/data/shrine_communities.json`); a person belongs to a community when a source places them at one of its shrines, and the diagram counts the people in each combination of communities.

Open `index.html` in a browser; nothing needs building to view it.

## Data

`collection.js` holds the communities, the 73 shrines, the people and the shapes of the diagram's regions. It was built on 8 December 2026 and holds 432 people.

Two sources place a person at a shrine:

- **Oral histories.** The people the atlas lists for each shrine, with the role the interviews give them there ("played there with small groups", "listener"). 260 people.
- **Newspapers.** A newspaper item on the Semantic Lab wikibase reports the person performing at the shrine ("reported performing there, 1954"). Someone the oral histories already name gains the shrine. Someone known only from the newspapers is added when they have a Wikidata id or are reported at two or more of the 73 shrines, so that the list is not filled with names that appear once in one advertisement. 172 people come from the newspapers alone.

The switch above the diagram counts all sources, the oral histories only, or the newspapers only. Where the oral histories give a person a role at a shrine, that role is kept and the newspapers add nothing to it. Each shrine in a person's record links to its page on the [shrine timelines](https://semlab.io/lljs-shrines/), where the newspaper items can be read.

## Rebuilding

With the atlas checked out as a sibling folder, and refreshed first (`scripts/refresh-wikibase.py` there):

```sh
uv run --no-project python scripts/build_collection.py
```

Use `--atlas PATH` for another location. The script reads the atlas files and the wikibase, rewrites `collection.js`, and copies the portraits the atlas holds into `portraits/`; other portraits are looked up on Wikidata by the page. The communities, the shrines in each and the shapes of the regions are kept as they are. Nothing is written to the wikibase.
