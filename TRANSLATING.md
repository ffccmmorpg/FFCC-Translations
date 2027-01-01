# Translating

You need Python 3.9 or newer and the game installed from a European disc. `<game folder>` is the folder `game` next to the installed game.

1. `python tools/translate.py sheet <language> "<game folder>"` makes `work/<language>.csv`: every text with the English and the
   disc's Spanish (or whichever language yours stands in for) beside it, made from your own disc.
   **Never upload the `work` folder:** it holds the game's own text. Git leaves it out by itself.
2. Write in the column `text`, in any spreadsheet program. Leave a text empty to show it in English; `{}` alone makes it really empty.
   Save as CSV, UTF-8, with commas.
3. `python tools/translate.py take <language>` puts your texts into `<language>/game.csv`.
4. Our own menus are in `<language>/menus.csv`. `{}` stands for a name or a number and must stay.
5. `python tools/translate.py check <language> "<game folder>"` finds wrong codes and lines that may be too long.
6. Open a pull request. A new version reaches the players when a maintainer runs `python tools/translate.py publish <language>`.

## How a text is written

- `|` is a new line and `||` an empty one. Keep lines about as long as on the disc, and no more of them on a page.
- `{..}` are codes. Keep all of them, unchanged, in an order that makes sense in your language:

| Code | Meaning |
|---|---|
| `{A1}` `{A2}` `{C8}` `{C9}` `{A3 ..}` | end of the text, or a pause |
| `{C4}` | new page |
| `{A7 ..}` | the lines after it are answers to choose from: same number, same order |
| `{AC}` to `{B8}`, `{D2}` | colours |
| `{A8 ..}` `{CB ..}` | name of a player, of a villager |
| `{CC ..}` `{CD ..}` `{CF}` | name of a place, of your village |
| `{D0 ..}` | a number |
| `{D7 ..}` `{D9 ..}` `{DB ..}` `{DD ..}` `{DF ..}` | a thing: "sword", "swords", "a sword", "a sword" or "3 swords", "3 swords" |
| `{D8 ..}` `{DA ..}` `{DC ..}` `{DE ..}` `{E0 ..}` | the same for monsters |
| `{E4}A{E6}B{E7}` | A for a male player, B for a female one; `{E5 ..}` the same for somebody else |
| `{E3}A{E6}B{E7}` | A with one player, B with several. You may add or leave out E3 and E4 as your language needs |

- In `c_system`, parts 0 (things) and 1 (monsters) come in fives: article, name, article of the plural, plural, short name for menus.
- A text that the game cannot use, because a code is wrong for instance, is shown in English. The log of the game names it.

## Letters

The game makes missing accented letters from its own: the letter from one place, the accent from another. Letters or accents that its
fonts do not have at all come from a `font.ttf` in the language's folder. It must be free to pass on (SIL Open Font License, for
instance); put its licence next to it. There is room for about 50 such letters. Languages with other alphabets are not tested yet.

## A new language

Make the folder, named by its code (`pl`, `cs`, `pt-PT`), and add a line to `languages.txt`:

    pl | Polski | en | 1 | 0 | 0% | 0

The third part is the language of the disc it stands in for. Take the one whose articles and plurals work most like yours. Then
start with step 1. `publish` fills in the rest; `--done 40%` says how much is translated.
