# Data and licences

Our own code is MIT (see `LICENSE`). The things below come from others.

## W3C ACT Rules: rules, example pages and tool reports

- From: https://www.w3.org/WAI/standards-guidelines/act/rules/ , fetched 2026-12-31 as the archive https://codeload.github.com/w3c/wcag-act-rules/tar.gz/refs/heads/main
- In this repo: six example pages in `demo/w3c/`, unchanged, and shown in the demo page. The rest is not here; `scripts/get_data.sh` fetches it.
- Licence: the example list names https://act-rules.github.io/pages/license/ , which gives the W3C Software and Document License: "Permission to copy, modify, and distribute this work, with or without modification, for any purpose and without fee or royalty is hereby granted". The archive's `LICENSE.md` says "All documents in this Repository are licensed by contributors under the W3C Document License", which also allows copies but not changed ones. So the six pages are kept exactly as W3C wrote them.
- The other tools' answers come from the reports in the same archive. This repo holds only our counts of them.

## WAI-ARIA 1.2: roles and attributes

- From: https://www.w3.org/TR/wai-aria-1.2/ , fetched 2026-12-31 with `scripts/get_data.sh`
- In this repo: `src/actcheck/aria.json`, a table of facts taken from the standard by `scripts/build_tables.py`
- Licence named by the standard: https://www.w3.org/Consortium/Legal/2015/copyright-software-and-document . It has the same permission as quoted above.
- This software includes material derived from Accessible Rich Internet Applications (WAI-ARIA) 1.2, https://www.w3.org/TR/wai-aria-1.2/ . Copyright © 2023 World Wide Web Consortium. https://www.w3.org/copyright/software-license-2023/

## IANA Language Subtag Registry

- From: https://www.iana.org/assignments/language-subtag-registry/language-subtag-registry , file date 2026-12-29, fetched 2026-12-31
- In this repo: `src/actcheck/languages.txt`, the list of language codes only
- Licence: "any applicable rights that they may have in the Protocol Registries are subject to the Creative Commons CC0 1.0 dedication", https://www.iana.org/help/licensing-terms

## Made up for this project

- `demo/bakery.html`

## Libraries used, not copied

html5lib (MIT), tinycss2 (BSD), cssselect2 (BSD)

## Full text of the W3C Software and Document License (2023)

> By obtaining and/or copying this work, you (the licensee) agree that you have read, understood, and will comply with the following terms and conditions.
>
> Permission to copy, modify, and distribute this work, with or without modification, for any purpose and without fee or royalty is hereby granted, provided that you include the following on ALL copies of the work or portions thereof, including modifications:
>
> The full text of this NOTICE in a location viewable to users of the redistributed or derivative work.
>
> Any pre-existing intellectual property disclaimers, notices, or terms and conditions. If none exist, the W3C software and document short notice should be included.
>
> Notice of any changes or modifications, through a copyright statement on the new code or document such as "This software or document includes material copied from or derived from [title and URI of the W3C document]. Copyright © [$year-of-document] World Wide Web Consortium . https://www.w3.org/copyright/software-license-2023/ "
>
> Disclaimers THIS WORK IS PROVIDED "AS IS," AND COPYRIGHT HOLDERS MAKE NO REPRESENTATIONS OR WARRANTIES, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO, WARRANTIES OF MERCHANTABILITY OR FITNESS FOR ANY PARTICULAR PURPOSE OR THAT THE USE OF THE SOFTWARE OR DOCUMENT WILL NOT INFRINGE ANY THIRD PARTY PATENTS, COPYRIGHTS, TRADEMARKS OR OTHER RIGHTS.
>
> COPYRIGHT HOLDERS WILL NOT BE LIABLE FOR ANY DIRECT, INDIRECT, SPECIAL OR CONSEQUENTIAL DAMAGES ARISING OUT OF ANY USE OF THE SOFTWARE OR DOCUMENT.
>
> The name and trademarks of copyright holders may NOT be used in advertising or publicity pertaining to the work without specific, written prior permission. Title to copyright in this work will at all times remain with copyright holders.
