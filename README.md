# opengwasdb-website

Objectives of this website

- This is a landing page for the opengwas project
- It replaces https://opengwas.io/
- It should be a static website that linkes to:
  - about page
  - platform page (previously known as 'api', but to be replaced)
  - datasets page - interface to sqlite analysis catalogue generated in opengwasdb-stores
  - blog - currently https://blog.opengwas.io/, but will likely migrate to opengwas.io/blog and be part of this static website
- the purpose of opengwas is to harmonise gwas summary statistics and reduce the friction to analytical tools that use them. as such there are a suite of tools that link to opengwas and should be referenced on the website
- we have a cost recovery mechanism for the platform which means that it is open access for non-commercial use and there is a commercial license for cost recovery
- there are terms of use that need to be copied across but will be updated in due course
- a new publication will be forthcoming to describe the opengwasdb and stores update
- data will be continually added and this should be logged on the front page in a 'news' section
- there should be headline numbers in terms of how many associations, how many stores, how many analyses etc on the front page, which can be obtained from the sqlite db (we can update the db to store directly any such values that are used routinely)

The design should be minimal, clean, and well integrated.

The logo can be kept as is along with colour schemes.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Contributions from outside the University of Bristol need a signed [Contributor License Agreement](CLA.md).

## Licence

The website's own code and text are GPL-3.0-only. See [LICENSE](LICENSE). Copyright © University of Bristol.

That licence does not cover the third-party code in `static/vendor/`, the fonts in `static/fonts/` (SIL Open Font License) or the Analysis Catalog's data, which keep their own terms.
