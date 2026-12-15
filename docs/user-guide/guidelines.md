# Style Guidelines

When contributing, please do your best to observe the following guidelines when
it comes to coding style. Reasoning for certain guidelines is detailed below.

## Guidelines

- Follow [PEP8](https://peps.python.org/pep-0008/) as much as possible.
- In particular, please follow PEP8 guidelines on blank lines and
  organizing imports:

> ### Blank lines
> ---
> Surround top-level function and class definitions with two blank lines.
> 
> Method definitions inside a class are surrounded by a single blank line.
>
> Extra blank lines may be used (sparingly) to separate groups of related functions.
> Blank lines may be omitted between bunch of related one-liners (e.g. a set of dummy
> implementations).
>
> Use blank lines in functions, sparingly, to indicate logical sections.
>
>
> ### Import Organization
> ---
> Imports should be grouped in the following order:
> 
>   1. standard library imports
>   2. related third party imports
>   3. local application/library specific imports

- Place `from X import Y` statements before `import Z` statements in each block.
- Sort imports alphabetically in each block as much as possible.
- Single line break in between 1st party, 3rd party, and local imports at top of module
  (as per PEP8).
- Keep local imports under the `aid2e` namespace.
- One empty line between imports and module-level constants.
- Always sort exports alphabetically.
- On big `__all__ = [...]` lists, group exports by module and indicate them with a
  leading ` # module_name` comment. Then sort modules alphabetically, and sort
  exports within each module alphabetically. See [Exports](#exports) below for
  reasoning.
- Always use 4 spaces for indentation, even in `__init__.py` files.
- No empty lines after function docstrings, and for classes:
  - No empty line between class docstring and attribuates (e.g. in a dataclass);
  - Always place at least 1 empty line between a docstring and a method definition.
    See [Docstrings](#docstrings) for more reasoning.
- No headers in source code and unit tests, just SPDX identifier and shebangs (where
  needed).
- No module-level docstrings in source code or unit tests. See
  [Headers](#headers) for reasoning.
- Never hardcode a version number outside the top-level `__init__.py`. See
  [Versioning](#versioning) for reasoning.
- Use `snake_case` for all module, sub-module, and directory names.

## Exports

Sorting exports alphabetically and by module helps make it easier to (1) find a
particular module/export, and (2) insert new exports.  Smaller `__all__ = [...]` lists
(< 4 modules or < 10 or so exports) are typically easier to read, and so aren't divided
into modules.

## Docstrings

The rationale for guidance on blank lines after class docstrings is an attempt to
strike a balance between class definitions not having excessive whitespace while
keeping definitions uncluttered.

## Headers

Module-level docstrings are discouraged in the source code and unit tests as they
tend to be neglected when it comes to maintenance. Instead, we encourage docstrings
on all classes, functions, etc. The API reference and agents pull directly from
these, and their physial proximity to the code means it's easier to update them
while making changes.

We encourage more conceptual documentation to be placed in pages under
[docs](../../docs/).

## Versioning

AID2E-framework uses [Semantic Versioning](https://semver.org) for its versioning
scheme. The version number should _not_ be hard-coded anywhere in the code except
in the top-level `__init__.py` or where metadata needs to be passed. This makes
it easy to update on a release.
