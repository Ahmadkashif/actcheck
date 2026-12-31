# actcheck: what it should do

**For:** someone who builds or looks after web pages and wants to know what shuts people out, and what still needs a human look.

## Done means

1. Every check gives one of four answers: pass, fail, does not apply, or needs a person.
2. On a sample page with 16 known problems, it finds all of them, names the right line, and reports nothing else as a failure.
3. It gets hard cases right that a search for missing attributes gets wrong: names taken from hidden text, styles that hide or show, templates, disabled groups, broken HTML.
4. It is scored once on W3C examples set aside before any code was written, beside axe-core and the other tools W3C lists, and the score is tied to the exact code.
5. It works from the command line on any saved page, with line numbers, JSON, and an exit code a build can use.
6. `actcheck demo` works offline and writes one page that passes its own checks.

## Not included

- Running scripts, drawing the page, or fetching live sites
- Deciding whether a title, label or description is a good one
- Colour contrast, sound, film, and every rule outside the 43
- Saying that a page meets a law or a standard
