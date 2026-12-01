# python-tabulate usage

- Repository: https://github.com/astanin/python-tabulate @ `268615a5c27dc40e5c22454c07b44d5c50410da0`
- Verdict: **verified** — install passed, 5 of 5 demo steps passed
- Environment: podman 6.0.1, runtime default, network install `allowlist:pypi` / run `none`

## install

```sh
$ pip install --no-cache-dir --no-warn-script-location .
```


## Help

```sh
$ tabulate --help
Usage: tabulate [options] [FILE ...]

Pretty-print tabular data. Use Python module for more features.

FILE                      a filename of the file with tabular data;
                          if "-" or missing, read data from stdin.

Options:

-h, --help                show this message

INPUT:
-r, --read FILEFORMAT     parse input FILEs as:
                          rsv (REGEXP-separated values, default),
                          csv (comma-separated valued, Excel dialect),
                          jsonl (one JSON object per line)
-s REGEXP, --sep REGEXP   column separator for rsv data (default: whitespace)

FORMAT:
--headers HEADERS         HEADERS can be one of:
…
```

![help](shots/01-help.raw.png)

## Whitespace-separated text to a grid

```sh
$ printf 'item qty\nspam 42\neggs 451\n' | tabulate -1 -f rounded_grid
╭────────┬───────╮
│ item   │   qty │
├────────┼───────┤
│ spam   │    42 │
├────────┼───────┤
│ eggs   │   451 │
╰────────┴───────╯
```

![grid](shots/02-grid.raw.png)

## CSV to a Markdown table

```sh
$ printf 'lang,stars\nPython,3\nRust,2\n' | tabulate -r csv -1 -f github
| lang   |   stars |
|:-------|--------:|
| Python |       3 |
| Rust   |       2 |
```

![csv-markdown](shots/03-csv-markdown.raw.png)

## Fix decimal places with -F

```sh
$ printf 'pi 3.14159265\ne 2.71828182\n' | tabulate -F .2f
--  ----
pi  3.14
e   2.72
--  ----
```

![float](shots/04-float.raw.png)

## Save an HTML file with -o

```sh
$ printf 'a b\n1 2\n' | tabulate -1 -f html -o table.html && cat table.html
<table>
<thead>
<tr><th style="text-align: right;">  a</th><th style="text-align: right;">  b</th></tr>
</thead>
<tbody>
<tr><td style="text-align: right;">  1</td><td style="text-align: right;">  2</td></tr>
</tbody>
</table>
```

![html-file](shots/05-html-file.raw.png)
