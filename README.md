# Cartomancer

Cartomancer is a command-line tool for viewing and validating tarot decks that conform to Arcana Land's [Tarot Deck spec](https://github.com/arcanaland/specifications) built on [libarcana](https://github.com/arcanaland/libarcana).

## Installing

With [uv](https://docs.astral.sh/uv/):

```console
uv tool install arcana-cartomancer
```

## Usage

`cartomancer list` shows the decks installed in `~/.local/share/tarot/decks/`.

`cartomancer validate [TARGET]` checks a deck against the spec.

```console
cartomancer validate ./my-deck
cartomancer validate --explain bad-deck-identifier
```

## Developing

Requires [uv](https://docs.astral.sh/uv/) and [just](https://just.systems/).

```console
uv sync
just test   # Run tests
just check  # Lint
```
