# Contributing

Thank you for helping. Corrections from people who hit a problem are the most valuable contribution this project gets.

## Report a problem

Open an issue with the matching template:

- **Lesson error:** a step that does not work, a wrong number, a confusing explanation. Quote the page and the step.
- **Tool version break:** a lab that fails on the pinned versions, or on a newer release you tried. Include the full error text.

## Fix it yourself

1. Fork the repository and create a branch.
2. Make the change. Follow [STYLE.md](STYLE.md) for voice, front matter and lab layout.
3. Run the checks that apply:

   ```bash
   make catalog          # always
   make labs             # if you touched a lab
   make site             # if you touched a lesson or the site
   ```

4. Open a pull request. Say what you changed and how you checked it.

## Write a new lesson or course

- Courses are listed in `catalog.yaml`. Open an issue before starting a new course so work is not duplicated.
- Start from `courses/_template/`.
- A lab is done when `make test` passes in the sim container (or the licensed runner for `ci: vivado`) and you have seen its test fail on a deliberately broken design.

## Licensing of contributions

By contributing you agree that your contribution is licensed under the license the file already carries: CC BY-SA 4.0 for lesson text and figures, MIT for code. Add an SPDX header to new source files. Do not paste text or figures from books, vendor documentation or courses unless their license allows it; link to them instead.

## Conduct

Be precise, be kind, assume good intent. See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
